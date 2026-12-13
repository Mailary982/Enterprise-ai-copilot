from __future__ import annotations

import asyncio
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.ingestion.storage.base import ObjectStorage


class S3ObjectStorage(ObjectStorage):
    """S3-compatible object storage adapter with tenant-scoped keys."""

    def __init__(
        self,
        bucket: str,
        region: str = "us-east-1",
        endpoint_url: str | None = None,
        prefix: str = "tenants",
        client: Any | None = None,
    ) -> None:
        if not bucket.strip():
            raise ValueError("S3 bucket name must not be empty.")
        self.bucket = bucket.strip()
        self.prefix = prefix.strip("/")
        self._client = client or boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
        )

    def _build_key(self, key: str) -> str:
        cleaned = key.lstrip("/")
        if ".." in cleaned.split("/"):
            raise ValueError("Storage key must not contain path traversal.")
        if self.prefix:
            return f"{self.prefix}/{cleaned}"
        return cleaned

    def _parse_uri(self, uri: str) -> tuple[str, str]:
        expected_prefix = f"s3://{self.bucket}/"
        if not uri.startswith(expected_prefix):
            raise ValueError("Storage URI escapes configured S3 bucket.")
        object_key = uri[len(expected_prefix) :]
        if not object_key or ".." in object_key.split("/"):
            raise ValueError("Invalid S3 object key.")
        return self.bucket, object_key

    async def save(self, key: str, data: bytes) -> str:
        object_key = self._build_key(key)
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self.bucket,
            Key=object_key,
            Body=data,
        )
        return f"s3://{self.bucket}/{object_key}"

    async def read(self, uri: str) -> bytes:
        bucket, object_key = self._parse_uri(uri)

        def _get() -> bytes:
            response = self._client.get_object(Bucket=bucket, Key=object_key)
            body = response["Body"].read()
            return bytes(body)

        try:
            return await asyncio.to_thread(_get)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in {"NoSuchKey", "404"}:
                raise FileNotFoundError(f"Stored object not found: {uri}") from exc
            raise

    async def delete(self, uri: str) -> None:
        bucket, object_key = self._parse_uri(uri)
        await asyncio.to_thread(
            self._client.delete_object,
            Bucket=bucket,
            Key=object_key,
        )

    async def exists(self, uri: str) -> bool:
        bucket, object_key = self._parse_uri(uri)

        def _head() -> bool:
            try:
                self._client.head_object(Bucket=bucket, Key=object_key)
                return True
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code in {"NoSuchKey", "404", "NotFound"}:
                    return False
                raise

        return await asyncio.to_thread(_head)
