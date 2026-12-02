"""Nagrania: upload do R2 (multipart przez presigned URL), lista, szczegóły z analizą, notatki.

Bajty wideo nigdy nie przechodzą przez API: tylko podpisujemy linki i zapisujemy metadane.
Każde zapytanie filtruje po user_id zalogowanego użytkownika.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from padel_api.analysis import AnalysisProvider, get_analysis_provider
from padel_api.auth import CurrentUser
from padel_api.config import Settings, get_settings
from padel_api.db import get_session, get_session_factory
from padel_api.jobs.analysis import submit_analysis
from padel_api.models import (
    AnalysisJob,
    Highlight,
    MatchStats,
    User,
    Video,
    VideoNote,
    VideoStatus,
)
from padel_api.schemas.videos import (
    AnalysisOut,
    HighlightOut,
    NoteCreate,
    NoteOut,
    NoteUpdate,
    QuotaOut,
    UploadComplete,
    UploadCreate,
    UploadOut,
    VideoDetail,
    VideoOut,
    VideoUpdate,
)
from padel_api.storage import (
    PART_SIZE_BYTES,
    CompletedPart,
    R2Storage,
    StorageError,
    build_storage,
    part_count,
    raw_video_key,
)

router = APIRouter(prefix="/videos", tags=["videos"])

UPLOAD_URL_TTL = 6 * 3600
PLAYBACK_URL_TTL = 3600
# Nagrania, które zajmują miejsce w limicie (także niedokończone uploady).
_COUNTED = (VideoStatus.UPLOADING, VideoStatus.UPLOADED)


def get_storage(settings: Annotated[Settings, Depends(get_settings)]) -> R2Storage:
    return build_storage(settings)


def get_provider(settings: Annotated[Settings, Depends(get_settings)]) -> AnalysisProvider:
    return get_analysis_provider(settings.analysis_provider, webhook_secret=settings.analysis_webhook_secret)


SessionDep = Annotated[Session, Depends(get_session)]
StorageDep = Annotated[R2Storage, Depends(get_storage)]


def _used_bytes(session: Session, user_id: uuid.UUID) -> int:
    used = session.scalar(
        select(func.coalesce(func.sum(Video.size_bytes), 0)).where(
            Video.user_id == user_id, Video.status.in_(_COUNTED)
        )
    )
    return int(used or 0)


def _get_video(session: Session, user: User, video_id: uuid.UUID) -> Video:
    video = session.scalar(select(Video).where(Video.id == video_id, Video.user_id == user.id))
    if video is None or video.status == VideoStatus.DELETED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="video_not_found")
    return video


def _latest_jobs(
    session: Session, user_id: uuid.UUID, video_ids: list[uuid.UUID]
) -> dict[uuid.UUID, AnalysisJob]:
    if not video_ids:
        return {}
    jobs = session.scalars(
        select(AnalysisJob)
        .join(Video, Video.id == AnalysisJob.video_id)
        .where(Video.user_id == user_id, AnalysisJob.video_id.in_(video_ids))
        .order_by(AnalysisJob.created_at)
    )
    return {j.video_id: j for j in jobs}  # późniejszy nadpisuje wcześniejszy


def _notes_counts(session: Session, user_id: uuid.UUID, video_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not video_ids:
        return {}
    rows = session.execute(
        select(VideoNote.video_id, func.count())
        .where(VideoNote.user_id == user_id, VideoNote.video_id.in_(video_ids))
        .group_by(VideoNote.video_id)
    )
    return {vid: int(n) for vid, n in rows}


def _video_out(video: Video, notes_count: int, job: AnalysisJob | None) -> VideoOut:
    return VideoOut(
        id=video.id,
        title=video.title,
        original_name=video.original_name,
        content_type=video.content_type,
        size_bytes=video.size_bytes,
        duration_ms=video.duration_ms,
        status=video.status,
        created_at=video.created_at,
        notes_count=notes_count,
        analysis_status=job.status if job else None,
    )


@router.get("/quota")
def get_quota(user: CurrentUser, session: SessionDep) -> QuotaOut:
    return QuotaOut(used_bytes=_used_bytes(session, user.id), quota_bytes=user.storage_quota_bytes)


@router.get("")
def list_videos(user: CurrentUser, session: SessionDep) -> list[VideoOut]:
    videos = list(
        session.scalars(
            select(Video)
            .where(Video.user_id == user.id, Video.status != VideoStatus.DELETED)
            .order_by(Video.created_at.desc())
        )
    )
    ids = [v.id for v in videos]
    jobs = _latest_jobs(session, user.id, ids)
    counts = _notes_counts(session, user.id, ids)
    return [_video_out(v, counts.get(v.id, 0), jobs.get(v.id)) for v in videos]


@router.post("/uploads", status_code=status.HTTP_201_CREATED)
def create_upload(
    body: UploadCreate, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> UploadOut:
    # Blokada wiersza użytkownika: dwa równoległe uploady nie przekroczą razem limitu (Postgres).
    session.scalar(select(User.id).where(User.id == user.id).with_for_update())
    if _used_bytes(session, user.id) + body.size_bytes > user.storage_quota_bytes:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="storage_quota_exceeded")

    video_id = uuid.uuid4()
    key = raw_video_key(user.id, video_id)
    upload = storage.start_multipart_upload(
        key=key, content_type=body.content_type, size_bytes=body.size_bytes, expires_in=UPLOAD_URL_TTL
    )
    session.add(
        Video(
            id=video_id,
            user_id=user.id,
            title=body.title,
            storage_key=key,
            upload_id=upload.upload_id,
            original_name=body.filename,
            content_type=body.content_type,
            size_bytes=body.size_bytes,
            status=VideoStatus.UPLOADING,
        )
    )
    session.commit()
    return UploadOut(
        video_id=video_id,
        part_size_bytes=PART_SIZE_BYTES,
        part_urls=upload.part_urls,
        expires_in=UPLOAD_URL_TTL,
    )


@router.post("/{video_id}/complete")
def complete_upload(
    video_id: uuid.UUID,
    body: UploadComplete,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
    provider: Annotated[AnalysisProvider, Depends(get_provider)],
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
    settings: Annotated[Settings, Depends(get_settings)],
    background: BackgroundTasks,
) -> VideoOut:
    video = _get_video(session, user, video_id)
    if video.status == VideoStatus.UPLOADED:  # powtórzone wywołanie: idempotentnie zwracamy stan
        job = _latest_jobs(session, user.id, [video.id]).get(video.id)
        return _video_out(video, _notes_counts(session, user.id, [video.id]).get(video.id, 0), job)
    if video.status != VideoStatus.UPLOADING or video.upload_id is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="upload_not_in_progress")
    if len(body.parts) != part_count(video.size_bytes):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="parts_count_mismatch")

    try:
        storage.complete_multipart_upload(
            key=video.storage_key,
            upload_id=video.upload_id,
            parts=[CompletedPart(part_number=p.part_number, etag=p.etag) for p in body.parts],
        )
    except StorageError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="upload_incomplete") from None

    # Limit liczymy z rzeczywistego rozmiaru, nie z deklaracji klienta.
    actual = storage.object_size(video.storage_key)
    if actual != video.size_bytes:
        storage.delete_object(video.storage_key)
        video.status = VideoStatus.FAILED
        video.upload_id = None
        session.commit()
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="size_mismatch")

    video.status = VideoStatus.UPLOADED
    video.upload_id = None
    job = AnalysisJob(video_id=video.id, provider=provider.name, provider_version=provider.version)
    session.add(job)
    session.commit()
    background.add_task(submit_analysis, session_factory, provider, storage, settings.api_url, job.id)
    return _video_out(video, 0, job)


@router.get("/{video_id}")
def get_video(
    video_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> VideoDetail:
    video = _get_video(session, user, video_id)
    notes = list(
        session.scalars(
            select(VideoNote)
            .where(VideoNote.video_id == video.id, VideoNote.user_id == user.id)
            .order_by(VideoNote.position_ms.is_(None), VideoNote.position_ms, VideoNote.created_at)
        )
    )
    job = _latest_jobs(session, user.id, [video.id]).get(video.id)
    analysis = None
    if job is not None:
        highlights = session.scalars(
            select(Highlight).where(Highlight.analysis_job_id == job.id).order_by(Highlight.start_ms)
        )
        stats = session.get(MatchStats, job.id)
        analysis = AnalysisOut(
            status=job.status,
            provider=job.provider,
            error=job.error,
            completed_at=job.completed_at,
            highlights=[HighlightOut.model_validate(h) for h in highlights],
            stats=stats.data if stats else None,
        )
    playable = video.status == VideoStatus.UPLOADED
    base = _video_out(video, len(notes), job)
    return VideoDetail(
        **base.model_dump(),
        playback_url=storage.presign_get(video.storage_key, expires_in=PLAYBACK_URL_TTL)
        if playable
        else None,
        playback_expires_in=PLAYBACK_URL_TTL if playable else None,
        analysis=analysis,
        notes=[NoteOut.model_validate(n) for n in notes],
    )


@router.patch("/{video_id}")
def update_video(video_id: uuid.UUID, body: VideoUpdate, user: CurrentUser, session: SessionDep) -> VideoOut:
    video = _get_video(session, user, video_id)
    if "title" in body.model_fields_set:
        video.title = body.title
    session.commit()
    job = _latest_jobs(session, user.id, [video.id]).get(video.id)
    return _video_out(video, _notes_counts(session, user.id, [video.id]).get(video.id, 0), job)


@router.delete("/{video_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_video(
    video_id: uuid.UUID, user: CurrentUser, session: SessionDep, storage: StorageDep
) -> Response:
    """Usuwa nagranie z R2 i z bazy (razem z notatkami i wynikiem analizy). Zwalnia miejsce w limicie."""
    video = _get_video(session, user, video_id)
    # Najpierw R2, potem baza: przy błędzie R2 rekord zostaje i można ponowić (delete jest idempotentny).
    if video.upload_id:
        storage.abort_multipart_upload(key=video.storage_key, upload_id=video.upload_id)
    keys = [video.storage_key, video.thumbnail_key]
    keys += session.scalars(select(Highlight.clip_key).where(Highlight.video_id == video.id)).all()
    for key in keys:
        if key:
            storage.delete_object(key)
    session.delete(video)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Notatki ---------------------------------------------------------------------------------------


def _get_note(session: Session, user: User, video_id: uuid.UUID, note_id: uuid.UUID) -> VideoNote:
    note = session.scalar(
        select(VideoNote).where(
            VideoNote.id == note_id, VideoNote.video_id == video_id, VideoNote.user_id == user.id
        )
    )
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="note_not_found")
    return note


@router.post("/{video_id}/notes", status_code=status.HTTP_201_CREATED)
def create_note(video_id: uuid.UUID, body: NoteCreate, user: CurrentUser, session: SessionDep) -> NoteOut:
    video = _get_video(session, user, video_id)
    note = VideoNote(video_id=video.id, user_id=user.id, body=body.body, position_ms=body.position_ms)
    session.add(note)
    session.commit()
    session.refresh(note)
    return NoteOut.model_validate(note)


@router.patch("/{video_id}/notes/{note_id}")
def update_note(
    video_id: uuid.UUID, note_id: uuid.UUID, body: NoteUpdate, user: CurrentUser, session: SessionDep
) -> NoteOut:
    note = _get_note(session, user, video_id, note_id)
    if body.body is not None:
        note.body = body.body
    if "position_ms" in body.model_fields_set:
        note.position_ms = body.position_ms
    session.commit()
    session.refresh(note)
    return NoteOut.model_validate(note)


@router.delete("/{video_id}/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(video_id: uuid.UUID, note_id: uuid.UUID, user: CurrentUser, session: SessionDep) -> Response:
    session.delete(_get_note(session, user, video_id, note_id))
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
