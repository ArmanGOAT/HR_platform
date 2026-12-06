"""Gateway settings, read once from environment variables (set in docker-compose.yml)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    postgres_dsn: str
    redis_url: str
    s3_endpoint: str
    s3_access_key: str
    s3_secret_key: str
    search_url: str
    raw_bucket: str = "raw-pii"            # originals with personal data (docs/ARCHITECTURE.md, 7.1)
    ingest_queue: str = "ingest"           # Redis list the ingest worker reads from
    max_file_bytes: int = 10 * 1024 * 1024  # 10 MB per file
    max_files_per_request: int = 20


def load_settings() -> Settings:
    return Settings(
        postgres_dsn=os.environ["POSTGRES_DSN"],
        redis_url=os.environ["REDIS_URL"],
        s3_endpoint=os.environ["S3_ENDPOINT"],
        s3_access_key=os.environ["S3_ACCESS_KEY"],
        s3_secret_key=os.environ["S3_SECRET_KEY"],
        search_url=os.environ["SEARCH_URL"],
    )


settings = load_settings()
