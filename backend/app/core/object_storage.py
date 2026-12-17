"""Durable object storage for serverless deployments.

Local deployments use the filesystem. Lambda deployments set SMS2_S3_BUCKET;
objects are stored under SMS2_S3_PREFIX and cached under /tmp for processing.
"""
from __future__ import annotations

import os
from functools import lru_cache


def enabled() -> bool:
    return bool((os.environ.get("SMS2_S3_BUCKET") or "").strip())


def _client():
    import boto3
    return boto3.client("s3")


def _key(key: str) -> str:
    prefix = (os.environ.get("SMS2_S3_PREFIX") or "sms2idos/").strip("/")
    return f"{prefix}/{key.lstrip('/')}" if prefix else key.lstrip("/")


def upload_file(path: str, key: str) -> None:
    if enabled():
        _client().upload_file(path, os.environ["SMS2_S3_BUCKET"], _key(key))


def download_file(key: str, path: str) -> bool:
    if not enabled():
        return os.path.isfile(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        _client().download_file(os.environ["SMS2_S3_BUCKET"], _key(key), path)
        return True
    except Exception as exc:
        # Missing object is a normal first-read condition; surface other errors.
        from botocore.exceptions import ClientError
        if isinstance(exc, ClientError) and exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
            return False
        raise


def delete_file(key: str) -> None:
    if enabled():
        _client().delete_object(Bucket=os.environ["SMS2_S3_BUCKET"], Key=_key(key))


def persist_local(path: str, key: str) -> None:
    """Upload an already-written local file when S3 storage is configured."""
    if enabled():
        upload_file(path, key)


def local_copy(key: str, path: str) -> bool:
    """Ensure an object is present in the local cache; return whether it exists."""
    if os.path.isfile(path):
        return True
    return download_file(key, path)
