"""Move legacy PostgreSQL text inputs and MinIO outputs to the shared bucket."""

import io
import os
from urllib.parse import urlparse

import psycopg2
from minio import Minio
from minio.commonconfig import CopySource

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "saas_db")
DB_USER = os.getenv("DB_USER", "saas_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "saas_pass")
MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "localhost:9000")
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
TARGET_BUCKET = os.getenv("MINIO_BUCKET", "saas-objects")


def main() -> None:
    client = Minio(MINIO_ENDPOINT, access_key=MINIO_ACCESS_KEY, secret_key=MINIO_SECRET_KEY,
                   secure=MINIO_ENDPOINT.startswith("https://"))
    if not client.bucket_exists(TARGET_BUCKET):
        client.make_bucket(TARGET_BUCKET)

    with psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                          user=DB_USER, password=DB_PASSWORD) as conn:
        with conn.cursor() as cur:
            cur.execute("""SELECT job_id, input_text, output_location FROM jobs
                          WHERE input_location IS NULL OR output_location LIKE 'minio://%'""")
            jobs = cur.fetchall()

        for job_id, input_text, old_output in jobs:
            input_key = None
            if input_text is not None:
                input_key = f"input/{job_id}/input.txt"
                input_bytes = input_text.encode("utf-8")
                client.put_object(TARGET_BUCKET, input_key, io.BytesIO(input_bytes),
                                  len(input_bytes), content_type="text/plain")

            output_key = old_output
            output_content_type = None
            if old_output and old_output.startswith("minio://"):
                parsed = urlparse(old_output)
                source_bucket = parsed.netloc
                source_key = parsed.path.lstrip("/")
                if source_bucket != TARGET_BUCKET:
                    filename = source_key.rsplit("/", 1)[-1]
                    output_key = f"outputs/{job_id}/{filename}"
                    client.copy_object(TARGET_BUCKET, output_key, CopySource(source_bucket, source_key))
                else:
                    output_key = source_key
                output_content_type = "image/png" if output_key.endswith(".png") else "application/pdf"
                output_key = f"minio://{TARGET_BUCKET}/{output_key}"

            with conn.cursor() as cur:
                cur.execute("""UPDATE jobs SET
                    input_location = COALESCE(%s, input_location),
                    input_file_name = COALESCE(%s, input_file_name),
                    input_content_type = COALESCE(%s, input_content_type),
                    input_text = NULL,
                    output_location = %s,
                    output_content_type = COALESCE(%s, output_content_type)
                    WHERE job_id = %s""",
                    (input_key, "input.txt" if input_key else None,
                     "text/plain" if input_key else None, output_key, output_content_type, job_id))
            print(f"Migrated job {job_id}")


if __name__ == "__main__":
    main()
