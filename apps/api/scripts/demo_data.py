"""Zmyślone dane przykładowe do oglądania UI: `uv run python scripts/demo_data.py`.

Trafiają wyłącznie do lokalnej bazy podglądu (SQLite). Gracze, turnieje i nagrania mają w nazwie
„demo”. Ponowne uruchomienie niczego nie dubluje. Usunięcie: skasuj katalog `apps/api/.preview/`.
"""

import random
import uuid
from datetime import UTC, datetime, timedelta

from preview import DEV_EMAIL, configure_env
from sqlalchemy import select
from sqlalchemy.orm import Session

from padel_api.analysis.providers.mock import MockProvider
from padel_api.db import get_engine, get_session_factory
from padel_api.models import (
    AnalysisJob,
    AnalysisJobStatus,
    Base,
    CourtSide,
    Highlight,
    MatchScoring,
    MatchStats,
    Player,
    StravaActivity,
    StravaConnection,
    Team,
    TournamentFormat,
    User,
    Video,
    VideoNote,
    VideoStatus,
)
from padel_api.results import schemas as s
from padel_api.results import service


def _id(name: str) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, f"padel-journal-demo/{name}")


def _match_players(ids: list[uuid.UUID]) -> list[s.MatchPlayerIn]:
    layout = [
        (Team.A, CourtSide.LEFT),
        (Team.A, CourtSide.RIGHT),
        (Team.B, CourtSide.LEFT),
        (Team.B, CourtSide.RIGHT),
    ]
    return [s.MatchPlayerIn(player_id=i, team=t, side=side) for i, (t, side) in zip(ids, layout, strict=True)]


def _results(session: Session, user: User, now: datetime, rng: random.Random) -> None:
    me = service.ensure_self_player(session, user)
    others = []
    for name in ("Ola", "Marek", "Kuba", "Ania", "Tomek"):
        player = Player(id=_id(name), user_id=user.id, name=f"{name} (demo)")
        session.add(player)
        others.append(player.id)
    session.commit()

    for n in range(24):
        four = [me.id, *rng.sample(others, 3)]
        if n % 3 == 0:  # czasem gram po prawej
            four[0], four[1] = four[1], four[0]
        sets = []
        # Do dwóch wygranych setów, jak w prawdziwym meczu.
        while max(sum(x.a > x.b for x in sets), sum(x.b > x.a for x in sets)) < 2:
            loser = rng.randint(1, 4)
            sets.append(s.SetScore(a=6, b=loser) if rng.random() < 0.6 else s.SetScore(a=loser, b=6))
        data = s.MatchIn(
            id=_id(f"match-{n}"),
            played_at=now - timedelta(days=7 * n + 1),
            scoring=MatchScoring.SETS,
            sets=sets,
            players=_match_players(four),
        )
        service.create_match(session, user, data)

    tournament, _ = service.create_tournament(
        session,
        user,
        s.TournamentIn(
            id=_id("americano"),
            name="Czwartkowe americano (demo)",
            format=TournamentFormat.AMERICANO,
            played_at=now - timedelta(days=6),
            points_per_match=24,
        ),
    )
    for n in range(6):
        points = rng.randint(7, 17)
        data = s.MatchIn(
            id=_id(f"americano-{n}"),
            tournament_id=tournament.id,
            round_no=n + 1,
            played_at=now - timedelta(days=6, minutes=-20 * n),
            scoring=MatchScoring.POINTS,
            points_a=points,
            points_b=24 - points,
            players=_match_players([me.id, *rng.sample(others, 3)]),
        )
        service.create_match(session, user, data)


def _strava(session: Session, user: User, now: datetime, rng: random.Random) -> None:
    if session.scalar(select(StravaConnection.id).where(StravaConnection.user_id == user.id)):
        return
    session.add(
        StravaConnection(
            user_id=user.id,
            athlete_id=-1,
            athlete_name="Dane przykładowe (demo)",
            scope="activity:read",
            access_token_enc="demo",  # noqa: S106 - atrapa, nie sekret
            refresh_token_enc="demo",  # noqa: S106 - atrapa, nie sekret
            expires_at=now,
            last_synced_at=now,
        )
    )
    for n in range(60):
        start = (now - timedelta(days=n * 6 + rng.randint(0, 3))).replace(hour=19, minute=0, second=0)
        duration = rng.choice([3600, 5400, 5400, 7200])
        session.add(
            StravaActivity(
                user_id=user.id,
                strava_id=-(n + 1),  # ujemne ID: nie wskazuje na żadną prawdziwą aktywność
                name="Padel (demo)",
                sport_type="Padel",
                start_date=start,
                start_date_local=start.replace(tzinfo=None),
                elapsed_time_s=duration,
                moving_time_s=duration,
                calories=duration / 3600 * rng.randint(420, 560),
                average_heartrate=rng.randint(128, 150),
                max_heartrate=rng.randint(165, 186),
                details_fetched=True,
            )
        )
    session.commit()


def _videos(session: Session, user: User, now: datetime) -> None:
    result = MockProvider("demo").fetch_result("demo")
    titles = ("Liga czwartkowa, półfinał", "Trening: wyjścia do siatki", "Sparing sobotni")
    for n, title in enumerate(titles):
        video = Video(
            id=_id(f"video-{n}"),
            user_id=user.id,
            title=f"{title} (demo)",
            storage_key=f"demo/video-{n}",
            content_type="video/mp4",
            size_bytes=(900 + 350 * n) * 1024**2,
            status=VideoStatus.UPLOADED,
            created_at=now - timedelta(days=5 * n + 2),
        )
        job = AnalysisJob(
            id=_id(f"job-{n}"),
            video_id=video.id,
            provider="mock",
            provider_version="1",
            external_id=f"demo-{n}",
            status=AnalysisJobStatus.COMPLETED,
            completed_at=video.created_at,
        )
        session.add(video)
        session.flush()
        session.add(job)
        session.flush()
        for h in result.highlights:
            session.add(
                Highlight(
                    analysis_job_id=job.id,
                    video_id=video.id,
                    start_ms=h.start_ms,
                    end_ms=h.end_ms,
                    type=h.type.value,
                    score=h.score,
                )
            )
        session.add(
            MatchStats(
                analysis_job_id=job.id, schema_version=result.stats.schema_version, data=result.stats.data
            )
        )
        for position, body in (
            (312_000, "Dobry smecz, ale za późno się ustawiam."),
            (None, "Więcej lobów."),
        ):
            session.add(VideoNote(video_id=video.id, user_id=user.id, position_ms=position, body=body))
    session.commit()


def main() -> None:
    configure_env()
    Base.metadata.create_all(get_engine())
    now = datetime.now(UTC).replace(microsecond=0)
    rng = random.Random(7)  # noqa: S311 - powtarzalne dane testowe, nie kryptografia
    with get_session_factory()() as session:
        user = session.scalar(select(User).where(User.email == DEV_EMAIL))
        if user is None:
            user = User(email=DEV_EMAIL, name="Dev")
            session.add(user)
            session.commit()
        if session.get(Player, _id("Ola")) is None:
            _results(session, user, now, rng)
        if session.get(Video, _id("video-0")) is None:
            _videos(session, user, now)
        _strava(session, user, now, rng)
    print("Dane przykładowe są w lokalnej bazie podglądu.")


if __name__ == "__main__":
    main()
