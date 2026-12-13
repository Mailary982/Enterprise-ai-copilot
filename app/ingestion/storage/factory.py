from __future__ import annotations

from app.config.settings import get_settings
from app.ingestion.storage.base import ObjectStorage
from app.ingestion.storage.local import LocalObjectStorage
from app.ingestion.storage.s3 import S3ObjectStorage


def get_object_storage() -> ObjectStorage:
    """Instantiate the configured object storage backend."""
    settings = get_settings()
    backend = settings.storage_backend.strip().lower()

    if backend == "s3":
        if not settings.s3_bucket:
            raise ValueError("S3_BUCKET must be set when STORAGE_BACKEND=s3.")
        return S3ObjectStorage(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url,
            prefix=settings.s3_prefix,
        )

    return LocalObjectStorage(base_path=settings.local_storage_path)
