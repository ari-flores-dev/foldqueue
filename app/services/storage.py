"""Structure files live in MinIO (S3-compatible); PostgreSQL stores only their keys."""

import boto3

from app.config import settings

s3 = boto3.client(
    "s3",
    endpoint_url=settings.s3_endpoint_url,
    aws_access_key_id=settings.s3_access_key,
    aws_secret_access_key=settings.s3_secret_key,
)


def put(key: str, data: bytes) -> None:
    """Upload a file, creating the bucket the first time. Same key overwrites."""
    buckets = {bucket["Name"] for bucket in s3.list_buckets()["Buckets"]}
    if settings.s3_bucket not in buckets:
        s3.create_bucket(Bucket=settings.s3_bucket)
    s3.put_object(Bucket=settings.s3_bucket, Key=key, Body=data)
