import uuid

import pytest

from padel_api.storage import MAX_VIDEO_BYTES, PART_SIZE_BYTES, part_count, raw_video_key


def test_raw_video_key_is_user_scoped() -> None:
    u, v = uuid.uuid4(), uuid.uuid4()
    assert raw_video_key(u, v) == f"raw/{u}/{v}/source"


def test_part_count_rounds_up() -> None:
    assert part_count(PART_SIZE_BYTES) == 1
    assert part_count(PART_SIZE_BYTES + 1) == 2
    assert part_count(5 * 1024**3) == 80


@pytest.mark.parametrize("size", [0, MAX_VIDEO_BYTES + 1])
def test_part_count_rejects_invalid_sizes(size: int) -> None:
    with pytest.raises(ValueError):
        part_count(size)
