from minio import Minio
from minio.error import S3Error
import logging

logger = logging.getLogger(__name__)

minio_client = Minio(
    "localhost:9000",
    access_key="admin",
    secret_key="supersecretpassword",
    secure=False  
)

BUCKET_NAME = "chat-attachments"

def ensure_bucket_exists():
    """Runs on startup to make sure our private storage bucket exists!"""
    try:
        if not minio_client.bucket_exists(BUCKET_NAME):
            minio_client.make_bucket(BUCKET_NAME)
            logger.info(f"Created PRIVATE MinIO bucket: {BUCKET_NAME}")

    except S3Error as e:
        logger.error(f"MinIO Error: {e}")

