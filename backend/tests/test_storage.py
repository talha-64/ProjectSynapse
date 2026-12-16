from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

from app.services.storage import (
    InMemoryStorageService,
    S3ObjectStorageService,
    StorageError,
    build_proposal_storage_key,
    sanitize_filename,
)


def test_sanitize_filename_blocks_path_traversal() -> None:
    assert sanitize_filename("../../etc/passwd") == "passwd"
    assert sanitize_filename(r"C:\secret\..\proposal final (v2).pdf") == "proposal_final_v2_.pdf"
    assert sanitize_filename("...") == "proposal.bin"


def test_build_proposal_storage_key_is_tenant_scoped() -> None:
    key = build_proposal_storage_key("univ-alpha", "prop-123", "../FYP Proposal.pdf")
    assert key == "tenants/univ-alpha/proposals/prop-123/FYP_Proposal.pdf"


def test_s3_storage_creates_missing_bucket_and_uploads() -> None:
    mock_client = MagicMock()
    mock_client.head_bucket.side_effect = ClientError(
        {"Error": {"Code": "404", "Message": "Not Found"}},
        "HeadBucket",
    )
    body_stream = MagicMock()
    body_stream.read.return_value = b"raw-pdf-bytes"
    mock_client.get_object.return_value = {"Body": body_stream}

    storage = S3ObjectStorageService(bucket="synapse-test", client=mock_client)
    storage.ensure_bucket_exists()
    mock_client.create_bucket.assert_called_once_with(Bucket="synapse-test")

    key = "tenants/t1/proposals/p1/doc.pdf"
    storage.upload_bytes(key, b"raw-pdf-bytes", "application/pdf")
    mock_client.put_object.assert_called_once_with(
        Bucket="synapse-test",
        Key=key,
        Body=b"raw-pdf-bytes",
        ContentType="application/pdf",
    )
    assert storage.download_bytes(key) == b"raw-pdf-bytes"


def test_in_memory_storage_roundtrip_and_missing_error() -> None:
    storage = InMemoryStorageService()
    storage.ensure_bucket_exists()
    assert storage.bucket_initialized is True

    key = "tenants/t1/proposals/p1/test.pdf"
    assert storage.object_exists(key) is False
    storage.upload_bytes(key, b"abc", "application/pdf")
    assert storage.object_exists(key) is True
    assert storage.download_bytes(key) == b"abc"

    with pytest.raises(StorageError):
        storage.download_bytes("tenants/t1/proposals/missing/doc.pdf")
