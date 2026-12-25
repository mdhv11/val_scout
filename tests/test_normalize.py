from __future__ import annotations

import json
from pathlib import Path

from valscout.ingest.normalize import normalize_series


FIXTURES = Path(__file__).parent / "fixtures"


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_normalize_rebuilds_round_context_and_joins_supplement() -> None:
    tables = normalize_series(
        _read_jsonl(FIXTURES / "events.jsonl"),
        _read_jsonl(FIXTURES / "supplement.jsonl"),
        series_id="42",
    )

    cast = tables["ability_casts"][0]
    assert cast["event_id"] == "cast-1"
    assert cast["round_no"] == 1
    assert cast["t_round_s"] == 5.5
    assert (cast["x"], cast["y"], cast["z"]) == (125.0, 225.0, 5.0)
    assert (cast["aim_x"], cast["aim_y"]) == (0.6, 0.8)
    assert (cast["player_id"], cast["team_id"], cast["agent"]) == ("p1", "t1", "Cypher")
    assert cast["category"] == "placeable"
    assert cast["callout"] == "Attacker Spawn"

    assert len(tables["rounds"]) == 2
    by_team = {row["team_id"]: row for row in tables["rounds"]}
    assert by_team["t1"]["side"] == "def"
    assert by_team["t1"]["map"] == "Ascent"
    assert by_team["t1"]["comp_key"] is None
    assert by_team["t1"]["won"] is True
    assert by_team["t2"]["won"] is False
    assert tables["kills"][0]["kx"] == 100.0
    assert tables["kills"][0]["vy"] == 400.0


def test_normalize_ignores_supplement_rows_not_in_grid() -> None:
    supplement = _read_jsonl(FIXTURES / "supplement.jsonl")
    supplement[0]["in_grid"] = False
    tables = normalize_series(_read_jsonl(FIXTURES / "events.jsonl"), supplement, series_id="42")

    assert tables["ability_casts"][0]["x"] is None
    assert tables["ability_casts"][0]["aim_x"] is None


def test_normalize_extracts_weapon_purchases() -> None:
    envelopes = [{
        "occurredAt": "2025-01-01T10:00:15.500Z",
        "seriesId": "42",
        "events": [{
            "id": "buy-1",
            "type": "player-purchased-item",
            "actor": {"type": "player", "id": "p1", "state": {"teamId": "t1"}},
            "action": "purchased",
            "target": {"type": "item", "id": "operator", "state": {"name": "Operator"}},
        }],
    }]
    tables = normalize_series(envelopes, series_id="42")

    assert tables["purchases"][0]["item"] == "Operator"
    assert tables["weapon_holdings"][0]["weapon"] == "Operator"
    assert tables["weapon_holdings"][0]["acquired_via"] == "purchase"


def test_normalize_uses_metadata_labels() -> None:
    metadata = {
        "players": {"p1": {"id": "p1", "name": "GRID Player"}},
        "teams": {"t1": {"id": "t1", "name": "GRID Team"}},
        "characters": {"cypher": {"id": "cypher", "name": "Cypher Agent"}},
    }
    tables = normalize_series(
        _read_jsonl(FIXTURES / "events.jsonl"),
        _read_jsonl(FIXTURES / "supplement.jsonl"),
        series_id="42",
        metadata=metadata,
    )

    cast = tables["ability_casts"][0]
    assert (cast["player_name"], cast["team_name"], cast["agent"]) == (
        "GRID Player", "GRID Team", "Cypher Agent"
    )
    assert {row["team_name"] for row in tables["rounds"]} == {"GRID Team", None}


def test_normalize_reverses_prior_event_with_bang_action() -> None:
    envelopes = _read_jsonl(FIXTURES / "events.jsonl")
    envelopes.append({
        "occurredAt": "2025-01-01T10:01:00.000Z",
        "seriesId": "42",
        "events": [{
            "id": "undo-cast-1",
            "type": "player-!used-ability",
            "actor": {"type": "player", "id": "p1"},
            "action": "!used",
            "target": {"type": "ability", "id": "trapwire"},
        }],
    })

    tables = normalize_series(
        envelopes,
        _read_jsonl(FIXTURES / "supplement.jsonl"),
        series_id="42",
    )

    assert tables["ability_casts"] == []


def test_normalize_builds_composition_only_from_five_agents() -> None:
    envelopes = _read_jsonl(FIXTURES / "events.jsonl")
    envelopes.append({
        "occurredAt": "2025-01-01T10:00:16.000Z",
        "seriesId": "42",
        "events": [{
            "id": f"cast-{agent.lower()}",
            "type": "player-used-ability",
            "actor": {
                "type": "player", "id": f"p-{agent.lower()}",
                "state": {"team": {"id": "t1"}, "character": {"name": agent}, "side": "defense"},
            },
            "action": "used",
            "target": {"type": "ability", "id": "utility"},
        } for agent in ("Jett", "Omen", "Sova", "Sage")]
    })

    tables = normalize_series(envelopes, series_id="42")
    by_team = {row["team_id"]: row for row in tables["rounds"]}

    assert by_team["t1"]["comp_key"] == "Cypher,Jett,Omen,Sage,Sova"


def _series_state_envelope(game_id: str) -> dict:
    return {
        "occurredAt": "2025-01-01T10:00:00.000Z",
        "seriesId": "42",
        "events": [{
            "id": f"start-{game_id}",
            "type": "game-started-round",
            "actor": {"type": "game", "id": game_id, "state": {"id": game_id}},
            "action": "started",
            "target": {"type": "round", "id": "round-1"},
            "seriesState": {"id": "42", "games": [
                {"id": "g-one", "map": {"name": "ascent"}},
                {"id": "g-two", "map": {"name": "icebox"}},
            ]},
        }],
    }


def test_normalize_maps_each_game_to_its_own_map() -> None:
    envelopes = [_series_state_envelope("g-one"), _series_state_envelope("g-two")]

    tables = normalize_series(envelopes, series_id="42")

    assert {row["game_id"]: row["map"] for row in tables["rounds"]} == {
        "g-one": "Ascent", "g-two": "Icebox",
    }


def test_normalize_drops_positions_outside_the_map() -> None:
    supplement = _read_jsonl(FIXTURES / "supplement.jsonl")
    supplement[0]["interpolated"]["position"] = {"x": 900000.0, "y": 900000.0, "z": 0.0}

    tables = normalize_series(_read_jsonl(FIXTURES / "events.jsonl"), supplement, series_id="42")

    assert tables["ability_casts"][0]["callout"] is None


def test_normalize_uses_scoped_kill_data_without_overwriting_game_id() -> None:
    envelopes = _read_jsonl(FIXTURES / "events.jsonl")
    event = next(
        event for envelope in envelopes for event in envelope["events"]
        if event["type"] == "player-killed-player"
    )
    for entity in (event["actor"], event["target"]):
        state = entity["state"]
        state["game"] = {"id": entity["id"], "position": state.pop("position")}
    event["actor"]["stateDelta"] = {"round": {"weaponKills": {"operator": 1}}}
    tables = normalize_series(envelopes, series_id="42")
    kill, = tables["kills"]
    holding, = tables["weapon_holdings"]

    assert kill["game_id"] == tables["rounds"][0]["game_id"]
    assert kill["weapon"] == "operator"
    assert (kill["kx"], kill["vy"]) == (100.0, 400.0)
    assert holding["game_id"] == kill["game_id"]
    assert holding["acquired_via"] == "kill"
