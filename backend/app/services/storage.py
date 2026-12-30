from __future__ import annotations

import os
import re
from typing import Any, Protocol

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings

_UNSAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


class StorageError(RuntimeError):
    """Raised when object storage operations fail."""


def sanitize_filename(filename: str) -> str:
    """Sanitize an uploaded filename to prevent path traversal and invalid keys."""
    # Strip both POSIX and Windows directory separators.
    normalized = filename.replace("\\", "/")
    base = os.path.basename(normalized).strip()
    base = base.lstrip(".")
    sanitized = _UNSAFE_FILENAME_CHARS.sub("_", base).strip("_")
    return sanitized or "proposal.bin"


def build_proposal_storage_key(tenant_id: str, proposal_id: str, filename: str) -> str:
    """Build a tenant-scoped object storage key for an uploaded proposal."""
    safe_tenant = _UNSAFE_FILENAME_CHARS.sub("_", tenant_id.strip())
    if not safe_tenant:
        raise ValueError("tenant_id must not be empty")
    safe_proposal_id = _UNSAFE_FILENAME_CHARS.sub("_", proposal_id.strip())
    if not safe_proposal_id:
        raise ValueError("proposal_id must not be empty")
    safe_filename = sanitize_filename(filename)
    return f"tenants/{safe_tenant}/proposals/{safe_proposal_id}/{safe_filename}"


class ObjectStorageService(Protocol):
    """Protocol for tenant-scoped object storage backends."""

    def ensure_bucket_exists(self) -> None: ...

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> str: ...

    def download_bytes(self, key: str) -> bytes: ...

    def object_exists(self, key: str) -> bool: ...

    def delete_object(self, key: str) -> bool: ...


class S3ObjectStorageService:
    """S3-compatible object storage service targeting MinIO or AWS S3."""

    def __init__(
        self,
        bucket: str,
        endpoint_url: str | None = None,
        access_key: str | None = None,
        secret_key: str | None = None,
        region_name: str = "us-east-1",
        use_ssl: bool = False,
        client: Any | None = None,
    ) -> None:
        self.bucket = bucket
        self._client = client or boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
            use_ssl=use_ssl,
            config=BotoConfig(signature_version="s3v4"),
        )

    @classmethod
    def from_settings(cls, settings: Settings) -> S3ObjectStorageService:
        return cls(
            bucket=settings.MINIO_BUCKET,
            endpoint_url=settings.MINIO_ENDPOINT,
            access_key=settings.MINIO_ACCESS_KEY,
            secret_key=settings.MINIO_SECRET_KEY,
            region_name=settings.MINIO_REGION,
            use_ssl=settings.MINIO_SECURE,
        )

    def ensure_bucket_exists(self) -> None:
        try:
            self._client.head_bucket(Bucket=self.bucket)
        except ClientError as exc:
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            if error_code in {"404", "NoSuchBucket", "NotFound"}:
                try:
                    self._client.create_bucket(Bucket=self.bucket)
                except (ClientError, BotoCoreError) as create_exc:
                    raise StorageError(
                        f"Failed to create bucket '{self.bucket}': {create_exc}"
                    ) from create_exc
            else:
                raise StorageError(
                    f"Failed to verify bucket '{self.bucket}': {exc}"
                ) from exc
        except BotoCoreError as exc:
            raise StorageError(f"Object storage connection failed: {exc}") from exc

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> str:
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
            return key
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Failed to upload object '{key}': {exc}") from exc

    def download_bytes(self, key: str) -> bytes:
        try:
            response = self._client.get_object(Bucket=self.bucket, Key=key)
            return response["Body"].read()
        except (ClientError, BotoCoreError) as exc:
            raise StorageError(f"Failed to download object '{key}': {exc}") from exc

    def object_exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as exc:
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            if error_code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise StorageError(f"Failed to check object '{key}': {exc}") from exc
        except BotoCoreError as exc:
            raise StorageError(f"Object storage connection failed: {exc}") from exc

    def delete_object(self, key: str) -> bool:
        """Delete an object by key; returns False non-fatally if missing or unreachable."""
        try:
            self._client.delete_object(Bucket=self.bucket, Key=key)
            return True
        except ClientError as exc:
            error_code = str(exc.response.get("Error", {}).get("Code", ""))
            if error_code in {"404", "NoSuchKey", "NotFound", "NoSuchBucket"}:
                return False
            return False
        except BotoCoreError:
            return False


class InMemoryStorageService:
    """In-memory object storage fake for offline/deterministic tests."""

    def __init__(self, bucket: str = "test-bucket") -> None:
        self.bucket = bucket
        self.bucket_initialized = False
        self._objects: dict[str, tuple[bytes, str]] = {}

    def ensure_bucket_exists(self) -> None:
        self.bucket_initialized = True

    def upload_bytes(self, key: str, data: bytes, content_type: str) -> str:
        self._objects[key] = (data, content_type)
        return key

    def download_bytes(self, key: str) -> bytes:
        if key not in self._objects:
            raise StorageError(f"Object not found: '{key}'")
        return self._objects[key][0]

    def object_exists(self, key: str) -> bool:
        return key in self._objects

    def delete_object(self, key: str) -> bool:
        return self._objects.pop(key, None) is not None
