from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, sessionmaker

from padel_api.analysis import sign_payload
from padel_api.models import AnalysisJob, AnalysisJobStatus, Highlight, User, VideoNote
from padel_api.storage import PART_SIZE_BYTES
from tests.conftest import WEBHOOK_SECRET, FakeStorage

GB = 1024**3


def _start(client: TestClient, size: int = PART_SIZE_BYTES * 2 + 1, **extra: Any) -> dict[str, Any]:
    body = {"filename": "mecz.mp4", "content_type": "video/mp4", "size_bytes": size, **extra}
    res = client.post("/videos/uploads", json=body)
    assert res.status_code == 201, res.text
    data: dict[str, Any] = res.json()
    return data


def _parts(n: int) -> list[dict[str, Any]]:
    return [{"part_number": i, "etag": f'"etag{i}"'} for i in range(1, n + 1)]


def _upload(client: TestClient, **extra: Any) -> str:
    up = _start(client, **extra)
    res = client.post(f"/videos/{up['video_id']}/complete", json={"parts": _parts(len(up["part_urls"]))})
    assert res.status_code == 200, res.text
    return str(up["video_id"])


def test_requires_login(client: TestClient, login_as: Callable[[str | None], None]) -> None:
    login_as(None)
    assert client.get("/videos").status_code == 401


def test_upload_flow_runs_mock_analysis(client: TestClient) -> None:
    up = _start(client, title="Finał ligi")
    assert len(up["part_urls"]) == 3
    assert up["part_size_bytes"] == PART_SIZE_BYTES

    video_id = _upload(client, title="Finał ligi")
    detail = client.get(f"/videos/{video_id}").json()
    assert detail["status"] == "uploaded"
    assert detail["title"] == "Finał ligi"
    assert detail["playback_url"].startswith("https://r2.test/raw/")
    assert detail["analysis"]["status"] == "completed"
    assert len(detail["analysis"]["highlights"]) == 3
    assert detail["analysis"]["stats"] == {"rallies": 84, "longest_rally_shots": 23}

    listed = client.get("/videos").json()
    assert {v["id"] for v in listed} == {up["video_id"], video_id}
    in_progress = next(v for v in listed if v["id"] == up["video_id"])
    assert in_progress["status"] == "uploading" and in_progress["analysis_status"] is None


def test_complete_is_idempotent(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    up = _start(client)
    payload = {"parts": _parts(3)}
    first = client.post(f"/videos/{up['video_id']}/complete", json=payload)
    second = client.post(f"/videos/{up['video_id']}/complete", json=payload)
    assert first.status_code == second.status_code == 200
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(AnalysisJob)) == 1
        assert s.scalar(select(func.count()).select_from(Highlight)) == 3


def test_complete_validates_parts(client: TestClient) -> None:
    up = _start(client)
    url = f"/videos/{up['video_id']}/complete"
    assert client.post(url, json={"parts": _parts(2)}).status_code == 422
    dup = [{"part_number": 1, "etag": "a"}] * 3
    assert client.post(url, json={"parts": dup}).status_code == 422
    bad = [{"part_number": i, "etag": "bad"} for i in (1, 2, 3)]
    assert client.post(url, json={"parts": bad}).json()["detail"] == "upload_incomplete"


def test_size_mismatch_fails_upload(client: TestClient, storage: FakeStorage) -> None:
    storage.size_override = 1
    up = _start(client)
    res = client.post(f"/videos/{up['video_id']}/complete", json={"parts": _parts(3)})
    assert res.status_code == 422 and res.json()["detail"] == "size_mismatch"
    assert client.get(f"/videos/{up['video_id']}").json()["status"] == "failed"
    assert client.get("/videos/quota").json()["used_bytes"] == 0


def test_rejects_non_video_and_too_large(client: TestClient) -> None:
    base = {"filename": "x", "size_bytes": 10}
    assert client.post("/videos/uploads", json={**base, "content_type": "image/png"}).status_code == 422
    too_big = {"filename": "x", "content_type": "video/mp4", "size_bytes": 11 * GB}
    assert client.post("/videos/uploads", json=too_big).status_code == 422


def test_default_quota_is_5_gb(client: TestClient) -> None:
    assert client.get("/videos/quota").json()["quota_bytes"] == 5 * GB


def test_quota(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    client.get("/videos")  # tworzy użytkownika dev
    with session_factory() as s:
        s.execute(update(User).values(storage_quota_bytes=3 * GB))
        s.commit()
    _start(client, size=2 * GB)  # niedokończony upload też zajmuje miejsce
    res = client.post(
        "/videos/uploads", json={"filename": "b", "content_type": "video/mp4", "size_bytes": 2 * GB}
    )
    assert res.status_code == 409 and res.json()["detail"] == "storage_quota_exceeded"
    assert client.get("/videos/quota").json() == {
        "used_bytes": 2 * GB,
        "quota_bytes": 3 * GB,
        "max_file_bytes": 10 * GB,
    }


def test_notes_crud(client: TestClient) -> None:
    video_id = _upload(client)
    url = f"/videos/{video_id}/notes"
    general = client.post(url, json={"body": "  Za mało lobów  "}).json()
    timed = client.post(url, json={"body": "Spóźniony powrót do siatki", "position_ms": 312_000}).json()
    assert general["body"] == "Za mało lobów" and general["position_ms"] is None
    assert client.post(url, json={"body": "   "}).status_code == 422

    notes = client.get(f"/videos/{video_id}").json()["notes"]
    assert [n["id"] for n in notes] == [timed["id"], general["id"]]  # najpierw te z czasem

    res = client.patch(f"{url}/{timed['id']}", json={"position_ms": None})
    assert res.json()["position_ms"] is None and res.json()["body"] == "Spóźniony powrót do siatki"
    res = client.patch(f"{url}/{timed['id']}", json={"body": "Poprawione"})
    assert res.json()["body"] == "Poprawione"

    assert client.delete(f"{url}/{general['id']}").status_code == 204
    assert client.get("/videos").json()[0]["notes_count"] == 1


def test_rename_video(client: TestClient) -> None:
    video_id = _upload(client)
    assert client.patch(f"/videos/{video_id}", json={"title": "Sparing"}).json()["title"] == "Sparing"
    assert client.patch(f"/videos/{video_id}", json={"title": None}).json()["title"] is None


def test_other_user_cannot_see_or_touch(client: TestClient, login_as: Callable[[str | None], None]) -> None:
    video_id = _upload(client)
    note = client.post(f"/videos/{video_id}/notes", json={"body": "moja"}).json()

    login_as("intruz@example.com")
    assert client.get("/videos").json() == []
    assert client.get(f"/videos/{video_id}").status_code == 404
    assert client.post(f"/videos/{video_id}/notes", json={"body": "x"}).status_code == 404
    assert client.patch(f"/videos/{video_id}/notes/{note['id']}", json={"body": "x"}).status_code == 404
    assert client.delete(f"/videos/{video_id}").status_code == 404
    assert client.post(f"/videos/{video_id}/complete", json={"parts": _parts(3)}).status_code == 404


def test_delete_removes_object_notes_and_frees_quota(
    client: TestClient, storage: FakeStorage, session_factory: sessionmaker[Session]
) -> None:
    video_id = _upload(client)
    client.post(f"/videos/{video_id}/notes", json={"body": "x"})
    pending = _start(client)

    assert client.delete(f"/videos/{video_id}").status_code == 204
    assert client.delete(f"/videos/{pending['video_id']}").status_code == 204
    assert any(k.endswith(f"{video_id}/source") for k in storage.deleted)
    assert storage.aborted and not storage.uploads
    assert client.get("/videos").json() == []
    assert client.get("/videos/quota").json()["used_bytes"] == 0
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(VideoNote)) == 0


def test_webhook_marks_job_failed(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    video_id = _upload(client)
    with session_factory() as s:
        job = s.scalars(select(AnalysisJob)).one()
        # symulujemy usługę asynchroniczną: wynik jeszcze nie przyszedł
        job.status = AnalysisJobStatus.SUBMITTED
        s.execute(Highlight.__table__.delete())
        s.commit()
        external_id = job.external_id

    body = f'{{"event_id":"e-fail","external_id":"{external_id}","status":"failed","error":"bad video"}}'
    raw = body.encode()
    res = client.post(
        "/webhooks/analysis/mock", content=raw, headers={"x-signature": sign_payload(WEBHOOK_SECRET, raw)}
    )
    assert res.status_code == 200
    analysis = client.get(f"/videos/{video_id}").json()["analysis"]
    assert analysis["status"] == "failed" and analysis["error"] == "bad video"


def test_webhook_completed_imports_result(client: TestClient, session_factory: sessionmaker[Session]) -> None:
    video_id = _upload(client)
    with session_factory() as s:
        job = s.scalars(select(AnalysisJob)).one()
        job.status = AnalysisJobStatus.SUBMITTED
        s.execute(Highlight.__table__.delete())
        s.commit()
        external_id = job.external_id

    raw = f'{{"event_id":"e-ok","external_id":"{external_id}","status":"completed"}}'.encode()
    sig = sign_payload(WEBHOOK_SECRET, raw)
    for _ in range(2):  # powtórzony webhook nie dubluje highlightów
        client.post("/webhooks/analysis/mock", content=raw, headers={"x-signature": sig})
    analysis = client.get(f"/videos/{video_id}").json()["analysis"]
    assert analysis["status"] == "completed" and len(analysis["highlights"]) == 3
