import logging
import os
import tempfile
import time

import psycopg2
from barcode import Code128
from barcode.writer import ImageWriter
from minio import Minio

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "saas_db")
DB_USER = os.getenv("DB_USER", "saas_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "saas_pass")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "minio:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "saas-objects")


def main() -> None:
    minio = Minio(MINIO_ENDPOINT, access_key=MINIO_ACCESS_KEY, secret_key=MINIO_SECRET_KEY,
                  secure=MINIO_ENDPOINT.startswith("https://"))
    while True:
        conn = None
        try:
            conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                                    user=DB_USER, password=DB_PASSWORD)
            with conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        UPDATE jobs SET status = 'PROCESSING'
                        WHERE id = (SELECT id FROM jobs WHERE status = 'QUEUED'
                          AND job_type = 'BARCODE_GENERATOR' ORDER BY created_at, id
                          LIMIT 1 FOR UPDATE SKIP LOCKED)
                        RETURNING job_id, input_location
                    """)
                    job = cur.fetchone()
                if not job:
                    conn.close()
                    conn = None
                    time.sleep(1)
                    continue
                job_id, input_key = job
                try:
                    source = minio.get_object(MINIO_BUCKET, input_key)
                    value = source.read().decode("utf-8").strip() or "EMPTY"
                    source.close()
                    source.release_conn()
                    with tempfile.TemporaryDirectory() as temp_dir:
                        base = os.path.join(temp_dir, job_id)
                        generated_path = Code128(value, writer=ImageWriter()).save(base)
                        output_key = f"outputs/{job_id}/{job_id}.png"
                        minio.fput_object(MINIO_BUCKET, output_key, generated_path, content_type="image/png")
                    with conn.cursor() as cur:
                        cur.execute("UPDATE jobs SET status='COMPLETED', output_location=%s, output_content_type='image/png', error_message=NULL WHERE job_id=%s",
                                    (f"minio://{MINIO_BUCKET}/{output_key}", job_id))
                    logger.info("Completed barcode job %s", job_id)
                except Exception as exc:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE jobs SET status='FAILED', error_message=%s WHERE job_id=%s", (str(exc), job_id))
                    logger.exception("Failed barcode job %s", job_id)
            conn.close()
            conn = None
        except Exception:
            if conn is not None:
                conn.close()
            logger.exception("Worker database loop failed")
            time.sleep(3)


if __name__ == "__main__":
    main()
