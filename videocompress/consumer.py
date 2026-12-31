import logging
import os
import subprocess
import tempfile
import time
from pathlib import Path

import psycopg2
from minio import Minio

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "saas_db")
DB_USER = os.getenv("DB_USER", "saas_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "saas_pass")
S3_ENDPOINT = os.getenv("MINIO_ENDPOINT", "seaweedfs:8333")
S3_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
S3_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "minioadmin")
S3_BUCKET = os.getenv("MINIO_BUCKET", "saas-objects")


def ffmpeg_args(option: str, source: Path, output: Path) -> list[str]:
    common = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source),
              "-map", "0:v:0", "-map", "0:a?"]
    if option == "lossless":
        return common + ["-c:v", "libx264", "-qp", "0", "-preset", "veryslow", "-c:a", "copy", str(output)]
    if option.startswith("height_"):
        height = int(option.removeprefix("height_"))
        return common + ["-vf", f"scale=-2:min({height}\\,ih)", "-c:v", "libx264",
                         "-preset", "medium", "-crf", "24", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output)]
    crf, preset = {"balanced": (30, "fast"), "quality": (20, "slow"), "lossy": (26, "medium")}[option]
    return common + ["-c:v", "libx264", "-preset", preset, "-crf", str(crf),
                     "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output)]


def main() -> None:
    s3 = Minio(S3_ENDPOINT.removeprefix("http://").removeprefix("https://"),
               access_key=S3_ACCESS_KEY, secret_key=S3_SECRET_KEY,
               secure=S3_ENDPOINT.startswith("https://"))
    while True:
        conn = None
        try:
            conn = psycopg2.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                                    user=DB_USER, password=DB_PASSWORD)
            with conn:
                with conn.cursor() as cur:
                    cur.execute("""UPDATE jobs SET status='PROCESSING'
                        WHERE id=(SELECT id FROM jobs WHERE status='QUEUED'
                          AND job_type='VIDEO_COMPRESS' ORDER BY created_at, id
                          LIMIT 1 FOR UPDATE SKIP LOCKED)
                        RETURNING job_id, input_location, input_file_name, processing_option""")
                    job = cur.fetchone()
                if not job:
                    time.sleep(1)
                    continue
                job_id, input_key, input_name, option = job
                try:
                    if option not in {"balanced", "quality", "lossless", "lossy"} and not (
                            option and option.startswith("height_") and option.removeprefix("height_").isdigit()):
                        raise ValueError(f"Unsupported compression option: {option}")
                    with tempfile.TemporaryDirectory() as temp_dir:
                        source = Path(temp_dir) / (input_name or "input-video")
                        extension = ".mkv" if option == "lossless" else ".mp4"
                        output = Path(temp_dir) / f"{job_id}{extension}"
                        s3.fget_object(S3_BUCKET, input_key, str(source))
                        probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                                "-show_entries", "stream=height", "-of", "csv=p=0",
                                                str(source)], check=True, capture_output=True, text=True)
                        source_height = int(probe.stdout.strip().splitlines()[0])
                        if option.startswith("height_") and int(option.removeprefix("height_")) >= source_height:
                            raise ValueError("Requested output height must be lower than the source video height")
                        subprocess.run(ffmpeg_args(option, source, output), check=True, timeout=24 * 60 * 60)
                        output_key = f"outputs/{job_id}/{output.name}"
                        content_type = "video/x-matroska" if extension == ".mkv" else "video/mp4"
                        s3.fput_object(S3_BUCKET, output_key, str(output), content_type=content_type)
                    with conn.cursor() as cur:
                        cur.execute("""UPDATE jobs SET status='COMPLETED', output_location=%s,
                            output_content_type=%s, error_message=NULL WHERE job_id=%s""",
                            (f"minio://{S3_BUCKET}/{output_key}", content_type, job_id))
                    logger.info("Compressed %s using %s", input_name, option)
                except Exception as exc:
                    with conn.cursor() as cur:
                        cur.execute("UPDATE jobs SET status='FAILED', error_message=%s WHERE job_id=%s",
                                    (str(exc)[:4000], job_id))
                    logger.exception("Video compression failed for job %s", job_id)
            conn.close()
            conn = None
        except Exception:
            if conn is not None and not conn.closed:
                conn.close()
            logger.exception("Video worker database loop failed")
            time.sleep(3)


if __name__ == "__main__":
    main()
