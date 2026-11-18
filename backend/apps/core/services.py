from collections.abc import Callable

import boto3
from botocore.config import Config
from django.conf import settings
from django.db import connection
from redis import Redis

from config.celery import app


def check_database() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()


def check_redis() -> None:
    with Redis.from_url(settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2) as client:
        client.ping()


def check_storage() -> None:
    client = boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        config=Config(connect_timeout=2, read_timeout=2, retries={"max_attempts": 0}),
    )
    for bucket in (settings.S3_PRIVATE_BUCKET, settings.S3_PUBLIC_BUCKET):
        client.head_bucket(Bucket=bucket)
    client.close()


def check_worker() -> None:
    if not app.control.ping(timeout=1.0):
        raise RuntimeError("worker unavailable")


def is_ready() -> bool:
    checks: tuple[Callable[[], None], ...] = (
        check_database,
        check_redis,
        check_storage,
        check_worker,
    )
    for check in checks:
        try:
            check()
        except Exception:
            return False
    return True
