"""
Tests unitaires pour app.services.storage_service.

Tous les appels boto3/S3 sont mockés — pas besoin de MinIO.
"""

from unittest.mock import patch, MagicMock

import pytest
from botocore.exceptions import ClientError

from app.services.storage_service import StorageService


@pytest.fixture()
def mock_s3():
    """Mock le client boto3 S3 pour éviter les appels réseau."""
    with patch("app.services.storage_service.boto3") as mock_boto:
        mock_client = MagicMock()
        mock_boto.client.return_value = mock_client
        # head_bucket réussit → le bucket existe déjà
        mock_client.head_bucket.return_value = {}
        yield mock_client


class TestStorageService:
    def test_init_creates_s3_client(self, mock_s3):
        service = StorageService()
        assert service.s3 is mock_s3

    def test_ensure_bucket_exists(self, mock_s3):
        """Si le bucket existe, on ne le crée pas."""
        StorageService()
        mock_s3.head_bucket.assert_called_once()
        mock_s3.create_bucket.assert_not_called()

    def test_ensure_bucket_creates_if_missing(self, mock_s3):
        """Si le bucket n'existe pas, on le crée."""
        mock_s3.head_bucket.side_effect = ClientError(
            {"Error": {"Code": "404", "Message": "Not Found"}}, "HeadBucket"
        )
        StorageService()
        mock_s3.create_bucket.assert_called_once()

    def test_upload(self, mock_s3):
        service = StorageService()
        service.upload("docs/test.pdf", b"pdf-content")
        mock_s3.put_object.assert_called_once_with(
            Bucket=service.bucket,
            Key="docs/test.pdf",
            Body=b"pdf-content",
            ContentType="application/pdf",
        )

    def test_upload_custom_content_type(self, mock_s3):
        service = StorageService()
        service.upload("img/test.png", b"png-data", content_type="image/png")
        mock_s3.put_object.assert_called_once_with(
            Bucket=service.bucket,
            Key="img/test.png",
            Body=b"png-data",
            ContentType="image/png",
        )

    def test_download(self, mock_s3):
        mock_body = MagicMock()
        mock_body.read.return_value = b"file-content"
        mock_s3.get_object.return_value = {"Body": mock_body}

        service = StorageService()
        result = service.download("docs/test.pdf")

        assert result == b"file-content"
        mock_s3.get_object.assert_called_once_with(
            Bucket=service.bucket, Key="docs/test.pdf"
        )

    def test_presigned_url(self, mock_s3):
        mock_s3.generate_presigned_url.return_value = "https://s3.local/signed-url"

        service = StorageService()
        url = service.presigned_url("docs/test.pdf", expires=7200)

        assert url == "https://s3.local/signed-url"
        mock_s3.generate_presigned_url.assert_called_once_with(
            "get_object",
            Params={"Bucket": service.bucket, "Key": "docs/test.pdf"},
            ExpiresIn=7200,
        )

    def test_delete(self, mock_s3):
        service = StorageService()
        service.delete("docs/old.pdf")
        mock_s3.delete_object.assert_called_once_with(
            Bucket=service.bucket, Key="docs/old.pdf"
        )
