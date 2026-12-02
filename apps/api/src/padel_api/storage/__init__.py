from padel_api.config import Settings
from padel_api.storage.keys import (
    MAX_PARTS,
    MAX_VIDEO_BYTES,
    PART_SIZE_BYTES,
    clip_key,
    part_count,
    raw_video_key,
    thumbnail_key,
)
from padel_api.storage.r2 import CompletedPart, MultipartUpload, R2Storage, StorageError


def build_storage(settings: Settings) -> R2Storage:
    return R2Storage(
        account_id=settings.r2_account_id,
        access_key_id=settings.r2_access_key_id,
        secret_access_key=settings.r2_secret_access_key,
        bucket=settings.r2_bucket,
    )


__all__ = [
    "MAX_PARTS",
    "MAX_VIDEO_BYTES",
    "PART_SIZE_BYTES",
    "CompletedPart",
    "MultipartUpload",
    "R2Storage",
    "StorageError",
    "build_storage",
    "clip_key",
    "part_count",
    "raw_video_key",
    "thumbnail_key",
]
