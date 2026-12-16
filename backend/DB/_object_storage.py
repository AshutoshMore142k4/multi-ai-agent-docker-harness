"""Workspace zips in S3-compatible storage (Neon Object Storage, or AWS S3 / any S3 by env vars)."""
from functools import lru_cache

import boto3
from botocore.config import Config

from config import get_settings


@lru_cache(maxsize=2)
def _s3(endpoint):
    # boto3 reads AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY itself. Neon requires path-style addressing.
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=get_settings().aws_region,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def upload_zip(project_id, data):
    key = f"projects/{project_id}.zip"
    settings = get_settings()
    _s3(settings.aws_endpoint_url_s3).put_object(
        Bucket=settings.bucket, Key=key, Body=data, ContentType="application/zip"
    )
    return key


def signed_url(key, expires=3600):
    settings = get_settings()
    # signing is local, so the public host name never has to be reachable from here
    client = _s3(settings.forge_s3_public_endpoint or settings.aws_endpoint_url_s3)
    return client.generate_presigned_url(
        "get_object", Params={"Bucket": get_settings().bucket, "Key": key}, ExpiresIn=expires
    )
