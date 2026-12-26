import logging
import os
import tempfile
import time

import psycopg2
from minio import Minio
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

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
WORKER_NAME = os.getenv("WORKER_NAME", "txttopdf")


def create_pdf(text: str, destination: str) -> None:
    page_width, page_height = LETTER
    left, top, line_height = 54, page_height - 54, 14
    max_width = page_width - (left * 2)
    pdf = canvas.Canvas(destination, pagesize=LETTER)
    pdf.setFont("Helvetica", 11)
    y = top
    for source_line in text.splitlines() or [""]:
        line = ""
        for word in source_line.split(" ") or [""]:
            candidate = word if not line else f"{line} {word}"
            if stringWidth(candidate, "Helvetica", 11) <= max_width:
                line = candidate
                continue
            pdf.drawString(left, y, line)
            y -= line_height
            if y < 54:
                pdf.showPage()
                pdf.setFont("Helvetica", 11)
                y = top
            line = word
        pdf.drawString(left, y, line)
        y -= line_height
        if y < 54:
            pdf.showPage()
            pdf.setFont("Helvetica", 11)
            y = top
    pdf.save()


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
                          AND job_type = 'TXT_TO_PDF' ORDER BY created_at, id
                          LIMIT 1 FOR UPDATE SKIP LOCKED)
                        RETURNING job_id, input_location, input_file_name
                    """)
                    job = cur.fetchone()
                if not job:
                    conn.close()
                    conn = None
                    time.sleep(1)
                    continue
                job_id, input_key, input_name = job
                try:
                    source = minio.get_object(MINIO_BUCKET, input_key)
                    text = source.read().decode("utf-8")
                    source.close()
                    source.release_conn()
                    with tempfile.NamedTemporaryFile(suffix=".pdf") as output:
                        create_pdf(text, output.name)
                        output_key = f"outputs/{job_id}/{job_id}.pdf"
                        minio.fput_object(MINIO_BUCKET, output_key, output.name, content_type="application/pdf")
                    with conn.cursor() as cur:
                        cur.execute("UPDATE jobs SET status='COMPLETED', output_location=%s, output_content_type='application/pdf', error_message=NULL WHERE job_id=%s",
                                    (f"minio://{MINIO_BUCKET}/{output_key}", job_id))
                    logger.info("Completed job %s from %s", job_id, input_name)
                except Exception as exc:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE jobs SET status='FAILED', error_message=%s WHERE job_id=%s", (str(exc), job_id))
                    logger.exception("Failed job %s", job_id)
            conn.close()
            conn = None
        except Exception:
            if conn is not None:
                conn.close()
            logger.exception("Worker database loop failed")
            time.sleep(3)


if __name__ == "__main__":
    main()
