"""Neon Object Storage (S3-compatible) presigned upload/download helper."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import boto3
from botocore.config import Config

from app.core.config import get_settings

ALLOWED_MIME_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


@dataclass(frozen=True)
class PresignedUpload:
    object_key: str
    upload_url: str
    expires_in: int


class EvidenceStorageClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    def _s3_client(self):
        return boto3.client(
            "s3",
            endpoint_url=self.settings.s3_endpoint_url,
            region_name=self.settings.s3_region,
            aws_access_key_id=self.settings.s3_access_key_id,
            aws_secret_access_key=self.settings.s3_secret_access_key,
            config=Config(signature_version="s3v4"),
        )

    def create_presigned_upload(
        self,
        *,
        site_id: str,
        category: str,
        content_type: str,
        content_length: int,
    ) -> PresignedUpload:
        if content_type not in ALLOWED_MIME_TYPES:
            raise ValueError(f"Unsupported MIME type: {content_type}")
        if content_length <= 0 or content_length > MAX_UPLOAD_BYTES:
            raise ValueError(f"File size must be between 1 and {MAX_UPLOAD_BYTES} bytes")

        ext = ALLOWED_MIME_TYPES[content_type]
        key = f"sites/{site_id}/{category}/{uuid.uuid4().hex}{ext}"
        ttl = self.settings.presign_ttl_seconds

        if not self.settings.s3_endpoint_url or not self.settings.s3_access_key_id:
            # Local/test fallback URL when S3 credentials are not configured
            return PresignedUpload(
                object_key=key,
                upload_url=f"https://storage.local.example/{self.settings.s3_bucket_evidence}/{key}",
                expires_in=ttl,
            )

        client = self._s3_client()
        url = client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.settings.s3_bucket_evidence,
                "Key": key,
                "ContentType": content_type,
                "ContentLength": content_length,
            },
            ExpiresIn=ttl,
        )
        return PresignedUpload(object_key=key, upload_url=url, expires_in=ttl)

    def create_presigned_download(self, object_key: str) -> str:
        ttl = self.settings.presign_ttl_seconds
        if not self.settings.s3_endpoint_url or not self.settings.s3_access_key_id:
            return f"https://storage.local.example/{self.settings.s3_bucket_evidence}/{object_key}"
        client = self._s3_client()
        return client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.settings.s3_bucket_evidence,
                "Key": object_key,
            },
            ExpiresIn=ttl,
        )
