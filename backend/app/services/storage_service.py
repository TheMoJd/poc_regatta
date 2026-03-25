"""
Service de stockage S3-compatible (MinIO en dev, Cloudflare R2 en prod).
Gère l'upload/download des PDFs et la génération de presigned URLs.
"""

import logging

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)


class StorageService:
    def __init__(self):
        self.s3 = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
        self.bucket = settings.S3_BUCKET
        self._ensure_bucket()

    def _ensure_bucket(self):
        """Crée le bucket s'il n'existe pas (utile en dev avec MinIO)."""
        try:
            self.s3.head_bucket(Bucket=self.bucket)
        except ClientError:
            try:
                self.s3.create_bucket(Bucket=self.bucket)
                logger.info("Bucket '%s' créé", self.bucket)
            except ClientError as e:
                logger.warning("Impossible de créer le bucket: %s", e)

    def upload(self, key: str, data: bytes, content_type: str = "application/pdf"):
        """Upload un fichier dans S3."""
        self.s3.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    def download(self, key: str) -> bytes:
        """Télécharge un fichier depuis S3."""
        response = self.s3.get_object(Bucket=self.bucket, Key=key)
        return response["Body"].read()

    def presigned_url(self, key: str, expires: int = 3600) -> str:
        """Génère une URL signée pour télécharger un fichier."""
        return self.s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires,
        )

    def delete(self, key: str):
        """Supprime un fichier de S3."""
        self.s3.delete_object(Bucket=self.bucket, Key=key)
