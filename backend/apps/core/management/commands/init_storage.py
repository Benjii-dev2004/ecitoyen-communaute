import json
from typing import Any

import boto3
from botocore.exceptions import ClientError
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Prépare les deux espaces MinIO locaux, sans rendre les originaux publics."

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("Commande réservée au développement local.")
        client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
        )
        for bucket in (settings.S3_PRIVATE_BUCKET, settings.S3_PUBLIC_BUCKET):
            try:
                client.head_bucket(Bucket=bucket)
            except ClientError as exc:
                if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 404:
                    raise CommandError(
                        "Stockage inaccessible ; vérifier la configuration locale."
                    ) from None
                client.create_bucket(Bucket=bucket)
        client.delete_bucket_policy(Bucket=settings.S3_PRIVATE_BUCKET)
        client.put_bucket_policy(
            Bucket=settings.S3_PUBLIC_BUCKET,
            Policy=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {"AWS": ["*"]},
                            "Action": ["s3:GetObject"],
                            "Resource": [f"arn:aws:s3:::{settings.S3_PUBLIC_BUCKET}/*"],
                        }
                    ],
                }
            ),
        )
        client.close()
        self.stdout.write(self.style.SUCCESS("Espaces privé et public prêts."))
