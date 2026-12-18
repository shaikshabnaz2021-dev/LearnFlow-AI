# LearnFlow AI - S3 Client
# Presigned URLs and file operations

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from typing import Optional, BinaryIO
from uuid import UUID

from src.shared import settings, get_logger
from src.shared.exceptions import InternalError, NotFoundError

logger = get_logger("s3")


class S3Client:
    """S3 client for file operations with presigned URLs."""

    def __init__(self):
        self.client = boto3.client(
            "s3",
            region_name=settings.S3_REGION,
            config=Config(
                retries={"max_attempts": 3, "mode": "adaptive"},
                signature_version="s3v4",
            ),
        )

    def generate_presigned_upload_url(
        self,
        bucket: str,
        key: str,
        content_type: str = "application/octet-stream",
        expiration: int = 3600,
    ) -> str:
        """Generate presigned URL for file upload."""
        try:
            url = self.client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": bucket,
                    "Key": key,
                    "ContentType": content_type,
                },
                ExpiresIn=expiration,
            )
            logger.debug("Generated presigned upload URL", bucket=bucket, key=key)
            return url
        except ClientError as e:
            logger.error("Failed to generate presigned upload URL", error=str(e))
            raise InternalError("Failed to generate upload URL")

    def generate_presigned_download_url(
        self,
        bucket: str,
        key: str,
        expiration: int = 3600,
    ) -> str:
        """Generate presigned URL for file download."""
        try:
            url = self.client.generate_presigned_url(
                "get_object",
                Params={"Bucket": bucket, "Key": key},
                ExpiresIn=expiration,
            )
            logger.debug("Generated presigned download URL", bucket=bucket, key=key)
            return url
        except ClientError as e:
            logger.error("Failed to generate presigned download URL", error=str(e))
            raise InternalError("Failed to generate download URL")

    async def upload_file(
        self,
        bucket: str,
        key: str,
        content: bytes,
        content_type: str = "application/octet-stream",
    ) -> None:
        """Upload file to S3."""
        try:
            self.client.put_object(
                Bucket=bucket,
                Key=key,
                Body=content,
                ContentType=content_type,
            )
            logger.debug("File uploaded to S3", bucket=bucket, key=key, size=len(content))
        except ClientError as e:
            logger.error("Failed to upload file to S3", error=str(e))
            raise InternalError("Failed to upload file")

    async def upload_fileobj(
        self,
        bucket: str,
        key: str,
        fileobj: BinaryIO,
        content_type: str = "application/octet-stream",
    ) -> None:
        """Upload file object to S3."""
        try:
            self.client.upload_fileobj(
                fileobj,
                Bucket=bucket,
                Key=key,
                ExtraArgs={"ContentType": content_type},
            )
            logger.debug("File object uploaded to S3", bucket=bucket, key=key)
        except ClientError as e:
            logger.error("Failed to upload file object to S3", error=str(e))
            raise InternalError("Failed to upload file object")

    async def download_file(
        self,
        bucket: str,
        key: str,
    ) -> bytes:
        """Download file from S3."""
        try:
            response = self.client.get_object(Bucket=bucket, Key=key)
            content = response["Body"].read()
            logger.debug("File downloaded from S3", bucket=bucket, key=key)
            return content
        except ClientError as e:
            if e.response["Error"]["Code"] == "NoSuchKey":
                raise NotFoundError("File", key)
            logger.error("Failed to download file from S3", error=str(e))
            raise InternalError("Failed to download file")

    async def delete_file(self, bucket: str, key: str) -> bool:
        """Delete file from S3."""
        try:
            self.client.delete_object(Bucket=bucket, Key=key)
            logger.debug("File deleted from S3", bucket=bucket, key=key)
            return True
        except ClientError as e:
            logger.error("Failed to delete file from S3", error=str(e))
            raise InternalError("Failed to delete file")

    async def file_exists(self, bucket: str, key: str) -> bool:
        """Check if file exists in S3."""
        try:
            self.client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                return False
            raise InternalError("Failed to check file existence")

    async def get_file_metadata(self, bucket: str, key: str) -> dict:
        """Get file metadata."""
        try:
            response = self.client.head_object(Bucket=bucket, Key=key)
            return {
                "content_length": response.get("ContentLength"),
                "content_type": response.get("ContentType"),
                "last_modified": response.get("LastModified"),
                "etag": response.get("ETag"),
                "metadata": response.get("Metadata", {}),
            }
        except ClientError as e:
            if e.response["Error"]["Code"] == "404":
                raise NotFoundError("File", key)
            raise InternalError("Failed to get file metadata")


# Global instance
_s3_client = None


def get_s3_client() -> S3Client:
    """Get or create S3Client singleton."""
    global _s3_client
    if _s3_client is None:
        _s3_client = S3Client()
    return _s3_client