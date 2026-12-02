import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from padel_api.auth import get_current_user
from padel_api.models import Player, User


@pytest.fixture
def users(session_factory: sessionmaker[Session]) -> tuple[User, User]:
    with session_factory() as s:
        a, b = User(email="a@example.com", name="Piotr"), User(email="b@example.com")
        s.add_all([a, b])
        s.commit()
        return a, b


@pytest.fixture
def as_user(client: TestClient, users: tuple[User, User]) -> Iterator[dict[str, User]]:
    """Przełącznik zalogowanego użytkownika: as_user['current'] = users[1]."""
    state = {"current": users[0]}
    client.app.dependency_overrides[get_current_user] = lambda: state["current"]  # type: ignore[attr-defined]
    yield state


def add_players(client: TestClient, *names: str) -> list[str]:
    return [client.post("/players", json={"name": n}).json()["id"] for n in names]


def self_id(client: TestClient) -> str:
    return next(p["id"] for p in client.get("/players").json() if p["is_self"])


def sets_match(a: list[str], b: list[str], sets: list[tuple[int, int]], **extra: Any) -> dict[str, Any]:
    return {
        "played_at": "2026-11-20T18:00:00Z",
        "scoring": "sets",
        "sets": [{"a": x, "b": y} for x, y in sets],
        "players": [
            {"player_id": a[0], "team": "a", "side": "left"},
            {"player_id": a[1], "team": "a", "side": "right"},
            {"player_id": b[0], "team": "b"},
            {"player_id": b[1], "team": "b"},
        ],
        **extra,
    }


def test_requires_login_without_dev_user(client: TestClient, login_as: Callable[[str | None], None]) -> None:
    login_as(None)
    assert client.get("/players").status_code == 401


def test_self_player_created_and_duplicate_name_rejected(
    client: TestClient, as_user: dict[str, User]
) -> None:
    players = client.get("/players").json()
    assert [p["name"] for p in players] == ["Piotr"] and players[0]["is_self"] is True
    assert client.post("/players", json={"name": "Kasia"}).status_code == 201
    assert client.post("/players", json={"name": "Kasia"}).status_code == 409
    assert client.post("/players", json={"name": "  "}).status_code == 422


def test_match_roundtrip_winner_and_idempotent_create(client: TestClient, as_user: dict[str, User]) -> None:
    me = self_id(client)
    kasia, x, y = add_players(client, "Kasia", "X", "Y")
    body = sets_match([me, kasia], [x, y], [(6, 4), (3, 6), (7, 5)], id=str(uuid.uuid4()))
    first = client.post("/matches", json=body)
    again = client.post("/matches", json=body)
    assert first.status_code == 201 and again.status_code == 200
    assert first.json()["winner"] == "a"
    assert len(client.get("/matches").json()) == 1

    body["sets"] = [{"a": 2, "b": 6}, {"a": 2, "b": 6}]
    put = client.put(f"/matches/{body['id']}", json=body)
    assert put.status_code == 200 and put.json()["winner"] == "b"


def test_partner_side_is_derived_from_known_side(client: TestClient, as_user: dict[str, User]) -> None:
    me = self_id(client)
    kasia, x, y = add_players(client, "Kasia", "X", "Y")
    body = sets_match([me, kasia], [x, y], [(6, 0)])
    body["players"][1]["side"] = None
    sides = {p["player_id"]: p["side"] for p in client.post("/matches", json=body).json()["players"]}
    assert sides[me] == "left" and sides[kasia] == "right" and sides[x] is None


@pytest.mark.parametrize(
    "mutate",
    [
        lambda b: b["players"].__setitem__(3, {**b["players"][3], "player_id": b["players"][0]["player_id"]}),
        lambda b: b["players"][1].__setitem__("side", "left"),
        lambda b: b.__setitem__("sets", [{"a": 6, "b": 6}]),
        lambda b: b.update(points_a=10, points_b=5),
        lambda b: b["players"][2].__setitem__("team", "a"),
    ],
)
def test_invalid_match_rejected(client: TestClient, as_user: dict[str, User], mutate: Any) -> None:
    me = self_id(client)
    kasia, x, y = add_players(client, "Kasia", "X", "Y")
    body = sets_match([me, kasia], [x, y], [(6, 4)])
    mutate(body)
    assert client.post("/matches", json=body).status_code == 422


def test_data_is_isolated_per_user(
    client: TestClient, as_user: dict[str, User], users: tuple[User, User]
) -> None:
    me = self_id(client)
    kasia, x, y = add_players(client, "Kasia", "X", "Y")
    match_id = client.post("/matches", json=sets_match([me, kasia], [x, y], [(6, 4)])).json()["id"]

    as_user["current"] = users[1]
    assert client.get(f"/matches/{match_id}").status_code == 404
    assert client.get("/matches").json() == []
    assert client.get("/stats/player", params={"player_id": kasia}).status_code == 404
    other_me = self_id(client)
    other_a, other_b = add_players(client, "A", "B")
    # Cudzego gracza nie da się użyć w swoim meczu.
    resp = client.post("/matches", json=sets_match([other_me, kasia], [other_a, other_b], [(6, 1)]))
    assert resp.status_code == 422 and resp.json()["detail"] == "unknown_player"


def test_player_stats_and_pairs(client: TestClient, as_user: dict[str, User]) -> None:
    me = self_id(client)
    kasia, x, y = add_players(client, "Kasia", "X", "Y")
    client.post("/matches", json=sets_match([me, kasia], [x, y], [(6, 4), (6, 4)]))
    client.post("/matches", json=sets_match([kasia, me], [x, y], [(4, 6), (4, 6)]))

    st = client.get("/stats/player").json()
    assert st["player"]["player_id"] == me
    assert st["overall"]["matches"] == 2 and st["overall"]["wins"] == 1
    assert st["overall"]["low_sample"] is True and st["min_sample"] == 10
    by_side = {r["side"]: r["record"]["wins"] for r in st["by_side"]}
    assert by_side == {"left": 1, "right": 0}
    assert st["by_partner"][0]["partner"]["name"] == "Kasia"

    pairs = client.get("/stats/pairs").json()["pairs"]
    ours = next(p for p in pairs if {q["player_id"] for q in p["players"]} == {me, kasia})
    assert ours["record"]["matches"] == 2 and len(ours["arrangements"]) == 2

    board = {
        r["player"]["name"]: r["record"]["wins"] for r in client.get("/stats/leaderboard").json()["rows"]
    }
    assert board == {"Piotr": 1, "Kasia": 1, "X": 1, "Y": 1}


def test_americano_tournament_standings(client: TestClient, as_user: dict[str, User]) -> None:
    me = self_id(client)
    a, b, c = add_players(client, "A", "B", "C")
    t = client.post(
        "/tournaments",
        json={"name": "Czwartkowe americano", "format": "americano", "played_at": "2026-11-27T19:00:00Z"},
    ).json()

    def rnd(n: int, ta: list[str], tb: list[str], pa: int, pb: int) -> None:
        resp = client.post(
            "/matches",
            json={
                "tournament_id": t["id"],
                "round_no": n,
                "played_at": "2026-11-27T19:00:00Z",
                "scoring": "points",
                "points_a": pa,
                "points_b": pb,
                "players": [{"player_id": p, "team": "a"} for p in ta]
                + [{"player_id": p, "team": "b"} for p in tb],
            },
        )
        assert resp.status_code == 201, resp.text

    rnd(1, [me, a], [b, c], 14, 10)
    rnd(2, [me, b], [a, c], 9, 15)
    rnd(3, [me, c], [a, b], 12, 12)

    detail = client.get(f"/tournaments/{t['id']}").json()
    assert [m["round_no"] for m in detail["matches"]] == [1, 2, 3]
    standings = [(r["player"]["name"], r["record"]["points_for"]) for r in detail["standings"]]
    # A: 14+15+12=41, Piotr: 14+9+12=35, C: 10+15+12=37, B: 10+9+12=31
    assert standings == [("A", 41), ("C", 37), ("Piotr", 35), ("B", 31)]

    assert client.delete(f"/players/{a}").status_code == 409  # gracz ma mecze
    assert client.delete(f"/tournaments/{t['id']}").status_code == 204
    assert client.get("/matches").json() == []
    assert client.delete(f"/players/{a}").status_code == 204


def test_self_player_name_avoids_existing_player(
    client: TestClient,
    as_user: dict[str, User],
    session_factory: sessionmaker[Session],
    users: tuple[User, User],
) -> None:

    with session_factory() as s:
        s.add(Player(user_id=users[0].id, name="Piotr"))
        s.commit()
    players = client.get("/players").json()
    assert next(p["name"] for p in players if p["is_self"]) == "Piotr (2)"
