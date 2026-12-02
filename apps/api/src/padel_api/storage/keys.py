"""Układ kluczy w buckecie i limity. Zmiana kluczy = migracja istniejących obiektów, więc ostrożnie."""

import math
import uuid

MAX_VIDEO_BYTES = 10 * 1024**3  # 10 GB
PART_SIZE_BYTES = 64 * 1024**2  # 64 MB
MAX_PARTS = 10_000  # limit S3/R2


def raw_video_key(user_id: uuid.UUID, video_id: uuid.UUID) -> str:
    return f"raw/{user_id}/{video_id}/source"


def clip_key(user_id: uuid.UUID, video_id: uuid.UUID, highlight_id: uuid.UUID) -> str:
    return f"clips/{user_id}/{video_id}/{highlight_id}.mp4"


def thumbnail_key(video_id: uuid.UUID, name: str = "cover.jpg") -> str:
    return f"thumbs/{video_id}/{name}"


def part_count(size_bytes: int, part_size: int = PART_SIZE_BYTES) -> int:
    if size_bytes <= 0:
        raise ValueError("size_bytes must be > 0")
    if size_bytes > MAX_VIDEO_BYTES:
        raise ValueError("file exceeds MAX_VIDEO_BYTES")
    parts = math.ceil(size_bytes / part_size)
    if parts > MAX_PARTS:
        raise ValueError("too many parts; increase part size")
    return parts
