"""Klient Cloudflare R2 (API S3). Backend tylko podpisuje URL-e; bajty wideo idą przeglądarka <-> R2."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from padel_api.storage.keys import part_count

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


@dataclass(frozen=True)
class MultipartUpload:
    upload_id: str
    part_urls: list[str]


@dataclass(frozen=True)
class CompletedPart:
    part_number: int
    etag: str


class StorageError(Exception):
    """Błąd po stronie R2 (np. niekompletny multipart). Nie wycieka szczegółów boto3 poza moduł."""


class R2Storage:
    def __init__(self, *, account_id: str, access_key_id: str, secret_access_key: str, bucket: str) -> None:
        self.bucket = bucket
        self._s3: S3Client = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )

    def start_multipart_upload(
        self, *, key: str, content_type: str, size_bytes: int, expires_in: int = 6 * 3600
    ) -> MultipartUpload:
        """Start multipart uploadu + presigned PUT dla każdej części."""
        parts = part_count(size_bytes)
        res = self._s3.create_multipart_upload(Bucket=self.bucket, Key=key, ContentType=content_type)
        upload_id = res["UploadId"]
        urls = [
            self._s3.generate_presigned_url(
                "upload_part",
                Params={"Bucket": self.bucket, "Key": key, "UploadId": upload_id, "PartNumber": n},
                ExpiresIn=expires_in,
            )
            for n in range(1, parts + 1)
        ]
        return MultipartUpload(upload_id=upload_id, part_urls=urls)

    def complete_multipart_upload(self, *, key: str, upload_id: str, parts: list[CompletedPart]) -> None:
        ordered = sorted(parts, key=lambda p: p.part_number)
        try:
            self._s3.complete_multipart_upload(
                Bucket=self.bucket,
                Key=key,
                UploadId=upload_id,
                MultipartUpload={"Parts": [{"PartNumber": p.part_number, "ETag": p.etag} for p in ordered]},
            )
        except ClientError as e:
            raise StorageError(str(e)) from e

    def abort_multipart_upload(self, *, key: str, upload_id: str) -> None:
        try:
            self._s3.abort_multipart_upload(Bucket=self.bucket, Key=key, UploadId=upload_id)
        except ClientError as e:
            # Upload już zakończony lub przerwany: nie ma czego sprzątać.
            if e.response.get("Error", {}).get("Code") != "NoSuchUpload":
                raise StorageError(str(e)) from e

    def presign_get(self, key: str, expires_in: int = 3600) -> str:
        """Krótko żyjący link do odtwarzania lub dla usługi analizy."""
        return self._s3.generate_presigned_url(
            "get_object", Params={"Bucket": self.bucket, "Key": key}, ExpiresIn=expires_in
        )

    def object_size(self, key: str) -> int:
        """Rzeczywisty rozmiar obiektu (HEAD), żeby limit miejsca nie opierał się na deklaracji klienta."""
        return self._s3.head_object(Bucket=self.bucket, Key=key)["ContentLength"]

    def delete_object(self, key: str) -> None:
        self._s3.delete_object(Bucket=self.bucket, Key=key)
