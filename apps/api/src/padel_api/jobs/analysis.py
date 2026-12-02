"""Joby analizy: wysłanie nagrania do usługi i import wyniku.

Każda funkcja otwiera własną sesję i jest idempotentna (powtórka niczego nie dubluje).
ZAŁOŻENIE: do czasu kolejki na Postgresie (Procrastinate) uruchamiamy je przez FastAPI BackgroundTasks,
czyli w procesie API po wysłaniu odpowiedzi. Restart API w trakcie = job do ponowienia ręcznie;
kolejka doda ponawianie i odpytywanie zawieszonych jobów.
"""

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from padel_api.analysis import AnalysisProvider, ProviderStatus, SubmitInput
from padel_api.models import AnalysisJob, AnalysisJobStatus, Highlight, MatchStats, Video, WebhookEvent
from padel_api.storage import R2Storage

log = logging.getLogger(__name__)

VIDEO_URL_TTL = 24 * 3600  # usługa analizy pobiera oryginał z R2 przez ten link
_DONE = {AnalysisJobStatus.COMPLETED, AnalysisJobStatus.CANCELED}


def submit_analysis(
    session_factory: sessionmaker[Session],
    provider: AnalysisProvider,
    storage: R2Storage,
    api_url: str,
    job_id: uuid.UUID,
) -> None:
    with session_factory() as session:
        job = session.get(AnalysisJob, job_id)
        if job is None or job.status != AnalysisJobStatus.QUEUED:
            return  # już wysłany albo nagranie usunięte
        video = session.get(Video, job.video_id)
        if video is None:
            return

        job.attempts += 1
        try:
            external_id = provider.submit(
                SubmitInput(
                    job_id=str(job.id),
                    video_url=storage.presign_get(video.storage_key, expires_in=VIDEO_URL_TTL),
                    callback_url=f"{api_url.rstrip('/')}/webhooks/analysis/{provider.name}",
                )
            )
        except Exception as e:
            log.exception("analysis submit failed for job %s", job.id)
            job.status = AnalysisJobStatus.FAILED
            job.error = f"submit: {e}"[:2000]
            session.commit()
            return

        job.external_id = external_id
        job.status = AnalysisJobStatus.SUBMITTED
        job.submitted_at = datetime.now(UTC)
        session.commit()

        # Usługi synchroniczne (i mock) mogą mieć wynik od razu; pozostałe dadzą znać webhookiem.
        if provider.get_status(external_id) == ProviderStatus.COMPLETED:
            _import_result(session, provider, job)


def handle_webhook_event(
    session_factory: sessionmaker[Session], provider: AnalysisProvider, webhook_event_id: uuid.UUID
) -> None:
    with session_factory() as session:
        event = session.get(WebhookEvent, webhook_event_id)
        if event is None or event.processed_at is not None:
            return
        external_id = str(event.payload.get("external_id", ""))
        status = event.payload.get("status")
        job = session.scalar(
            select(AnalysisJob).where(
                AnalysisJob.provider == provider.name, AnalysisJob.external_id == external_id
            )
        )
        if job is not None and job.status not in _DONE:
            if status == ProviderStatus.COMPLETED:
                _import_result(session, provider, job)
            elif status == ProviderStatus.FAILED:
                job.status = AnalysisJobStatus.FAILED
                job.error = str(event.payload.get("error") or "provider reported failure")[:2000]
            elif status == ProviderStatus.PROCESSING:
                job.status = AnalysisJobStatus.PROCESSING
        event.processed_at = datetime.now(UTC)
        session.commit()


def _import_result(session: Session, provider: AnalysisProvider, job: AnalysisJob) -> None:
    if job.status in _DONE or job.external_id is None:
        return
    try:
        result = provider.fetch_result(job.external_id)
    except Exception as e:
        log.exception("analysis fetch_result failed for job %s", job.id)
        job.status = AnalysisJobStatus.FAILED
        job.error = f"fetch_result: {e}"[:2000]
        session.commit()
        return

    existing = {
        (s, e)
        for s, e in session.execute(
            select(Highlight.start_ms, Highlight.end_ms).where(Highlight.analysis_job_id == job.id)
        )
    }
    for h in result.highlights:
        if (h.start_ms, h.end_ms) in existing:
            continue
        existing.add((h.start_ms, h.end_ms))
        # TODO(clips): skopiować h.clip_url do R2 (clip_key); na razie highlight = fragment oryginału.
        session.add(
            Highlight(
                analysis_job_id=job.id,
                video_id=job.video_id,
                start_ms=h.start_ms,
                end_ms=h.end_ms,
                type=h.type.value,
                score=h.score,
            )
        )
    stats = session.get(MatchStats, job.id)
    if stats is None:
        session.add(
            MatchStats(
                analysis_job_id=job.id, schema_version=result.stats.schema_version, data=result.stats.data
            )
        )
    else:
        stats.schema_version = result.stats.schema_version
        stats.data = result.stats.data
    job.status = AnalysisJobStatus.COMPLETED
    job.completed_at = datetime.now(UTC)
    job.error = None
    try:
        session.commit()
    except IntegrityError:
        session.rollback()  # równoległy import już zapisał wynik
