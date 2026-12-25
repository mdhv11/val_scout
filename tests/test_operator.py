import pytest
from fastapi.testclient import TestClient

from valscout.analytics.coverage import weapon_coverage
from valscout.analytics.operator import operator_profile
from valscout.api.app import app
from valscout.api.dependencies import get_db
from valscout.api.schemas import OperatorFilter
from valscout.spatial.maps import choke_point, site_anchor


@pytest.mark.parametrize("weapon", ["Operator", "Odin"])
def test_operator_profile_counts_observed_rounds(scout_connection, weapon) -> None:
    scout_connection.execute("""
        CREATE OR REPLACE TABLE weapon_holdings AS SELECT
            'kill-operator' AS event_id, series_id, game_id, round_no, team_id,
            'p1' AS player_id, 'Player One' AS player_name, 'Jett' AS agent,
            ? AS weapon, 'kill' AS acquired_via, 20.0 AS setup_t_s,
            100.0 AS setup_x, 200.0 AS setup_y, 'A Main' AS callout
        FROM rounds WHERE team_id = 't1' AND map = 'Ascent' LIMIT 1
    """, [weapon.lower()])
    app.dependency_overrides[get_db] = lambda: scout_connection
    try:
        with TestClient(app) as client:
            response = client.post("/api/operator/profile", json={"team": "t1", "map": "Ascent", "weapon": weapon})
            assert response.status_code == 200
            profile = response.json()
            assert profile["observed_possession"]["rounds"] == 1
            assert profile["recorded_purchases"]["rounds"] == 0
            assert profile["kill_timings"]["20–40s"]["rounds"] == 1
            assert profile["holders"][0]["share_pct"] == 100
            position = profile["positions"][0]
            assert position["source"] == "kill"
            assert position["player_name"] == "Player One"
            assert position["agent"] == "Jett"
            assert position["elapsed_s"] == 20
    finally:
        app.dependency_overrides.pop(get_db)


def _record_kill_holdings(connection) -> None:
    anchor = site_anchor("Ascent", "A")
    choke = choke_point("Ascent", "A")
    connection.execute("DELETE FROM weapon_holdings")
    connection.executemany(
        "INSERT INTO weapon_holdings VALUES (?, 's1', 'g1', ?, ?, ?, 't1', 'Cloud9', 'Jett', "
        "'Operator', 'kill', 'def', ?, ?, ?, NULL, NULL)",
        [
            ("kill-1", 1, "p1", "Player One", anchor[0], anchor[1], 10.0),
            ("kill-2", 2, "p2", "Player Two", choke[0], choke[1], 30.0),
        ],
    )


def test_profile_labels_defensive_setups_and_keeps_coverage_honest(scout_connection) -> None:
    _record_kill_holdings(scout_connection)

    profile = operator_profile(scout_connection, OperatorFilter(team="t1", map="Ascent"))

    labels = {(row["callout"], row["aggression"]) for row in profile["setup_tendencies"]}
    assert ("A Site", "passive") in labels
    assert ("A Main", "aggressive") in labels
    assert [row["evidence"]["total_rounds"] for row in profile["setup_tendencies"]] == [2, 2]
    assert len(profile["setups"]) == 2
    assert {row["source"] for row in profile["positions"]} == {"kill"}
    assert {row["provenance"] for row in profile["positions"]} == {"fallback"}
    assert profile["coverage"]["direct_rounds"] == 0
    assert profile["coverage"]["by_source"] == {"kill": 2}
    assert "kills and deaths only" in profile["coverage"]["note"]


def test_profile_timeline_reports_observed_holder_changes_only(scout_connection) -> None:
    _record_kill_holdings(scout_connection)

    timeline = operator_profile(scout_connection, OperatorFilter(team="t1", map="Ascent"))["possession"]

    assert [row["round_no"] for row in timeline] == [1, 2]
    assert [row["change"] for row in timeline] == ["first_observation", "holder_changed"]
    assert all(row["confirmed_transfer"] is False for row in timeline)
    assert timeline[1]["unobserved_rounds_before"] == 0


def test_timeline_marks_gaps_instead_of_inferring_transfers(scout_connection) -> None:
    _record_kill_holdings(scout_connection)
    scout_connection.execute("UPDATE weapon_holdings SET round_no = 2 WHERE player_id = 'p1'")
    scout_connection.execute("UPDATE weapon_holdings SET round_no = 7 WHERE player_id = 'p2'")
    scout_connection.execute(
        "INSERT INTO rounds VALUES ('s1', 'g1', 7, '2025-01-01T10:08:00Z', '10.00', 'Ascent', "
        "'t1', 'Cloud9', 'def', 'c1', TRUE)"
    )

    timeline = operator_profile(scout_connection, OperatorFilter(team="t1", map="Ascent"))["possession"]

    assert [row["change"] for row in timeline] == ["first_observation", "after_unobserved_rounds"]
    assert timeline[1]["unobserved_rounds_before"] == 4


def test_profile_falls_back_to_holder_death_positions(scout_connection) -> None:
    _record_kill_holdings(scout_connection)
    scout_connection.execute(
        "CREATE TABLE kills (event_id VARCHAR, series_id VARCHAR, game_id VARCHAR, round_no INTEGER, "
        "t_round_s DOUBLE, killer_id VARCHAR, killer_name VARCHAR, victim_id VARCHAR, "
        "victim_name VARCHAR, weapon VARCHAR, kx DOUBLE, ky DOUBLE, vx DOUBLE, vy DOUBLE)"
    )
    scout_connection.execute(
        "INSERT INTO kills VALUES ('k1', 's1', 'g1', 1, 18.0, 'e1', 'Enemy', 'p1', 'Player One', "
        "'vandal', 0, 0, 3980.9062, -5938.758)"
    )

    profile = operator_profile(scout_connection, OperatorFilter(team="t1", map="Ascent"))

    deaths = [row for row in profile["positions"] if row["source"] == "death"]
    assert len(deaths) == 1
    assert deaths[0]["player_name"] == "Player One"
    assert profile["coverage"]["by_source"]["death"] == 1
    assert profile["observed_possession"]["rounds"] == 2


def test_weapon_coverage_reports_sources_per_series(scout_connection) -> None:
    _record_kill_holdings(scout_connection)

    report = weapon_coverage(scout_connection)

    assert len(report) == 1
    assert report[0]["series_id"] == "s1"
    assert report[0]["sources"]["Operator/kill"] == {"observations": 2, "rounds": 2}
    assert report[0]["direct_inventory_events"] == 0
