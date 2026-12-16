"""Workspace zips in S3-compatible storage (Neon Object Storage, or AWS S3 / any S3 by env vars)."""
import os
from functools import lru_cache

import boto3
from botocore.config import Config

# S3_BUCKET is what `neon env pull` writes; FORGE_BUCKET overrides it
BUCKET = os.getenv("FORGE_BUCKET") or os.getenv("S3_BUCKET") or "workspaces"


@lru_cache(maxsize=1)
def _s3():
    # Neon injects AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_ENDPOINT_URL_S3, AWS_REGION.
    # Neon requires path-style addressing.
    return boto3.client(
        "s3",
        endpoint_url=os.getenv("AWS_ENDPOINT_URL_S3") or None,
        region_name=os.getenv("AWS_REGION") or None,
        config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
    )


def upload_zip(project_id, data):
    key = f"projects/{project_id}.zip"
    _s3().put_object(Bucket=BUCKET, Key=key, Body=data, ContentType="application/zip")
    return key


def signed_url(key, expires=3600):
    return _s3().generate_presigned_url(
        "get_object", Params={"Bucket": BUCKET, "Key": key}, ExpiresIn=expires
    )
