"""MinIO access (S3 protocol). The gateway only writes original files to the raw-pii bucket."""
import boto3
from botocore.config import Config

from app.config import settings

_client = None


def client():
    """Creates the S3 client once and reuses it."""
    global _client
    if _client is None:
        _client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name="us-east-1",  # MinIO ignores the region, but boto3 needs one to sign requests
            config=Config(connect_timeout=3, read_timeout=10, retries={"max_attempts": 2}),
        )
    return _client


def put_original(resume_id: str, data: bytes, content_type: str) -> None:
    """Stores the original file under its hash. The original file name is not kept: it often has a person's name."""
    client().put_object(Bucket=settings.raw_bucket, Key=resume_id, Body=data, ContentType=content_type)


def check() -> None:
    client().head_bucket(Bucket=settings.raw_bucket)


def delete_original(resume_id: str) -> None:
    client().delete_object(Bucket=settings.raw_bucket, Key=resume_id)  # S3 does not fail if the key is missing
