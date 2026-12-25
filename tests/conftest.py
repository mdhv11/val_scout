from __future__ import annotations

from collections.abc import Iterator

import duckdb
import pytest


@pytest.fixture
def scout_connection() -> Iterator[duckdb.DuckDBPyConnection]:
    connection = duckdb.connect(":memory:")
    connection.execute(
        "CREATE TABLE rounds (series_id VARCHAR, game_id VARCHAR, round_no INTEGER, "
        "start_ts VARCHAR, patch VARCHAR, map VARCHAR, team_id VARCHAR, team_name VARCHAR, "
        "side VARCHAR, comp_key VARCHAR, won BOOLEAN)"
    )
    connection.executemany(
        "INSERT INTO rounds VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("s1", "g1", 1, "2025-01-01T10:00:00Z", "10.00", "Ascent", "t1", "Cloud9", "def", "c1", True),
            ("s1", "g1", 2, "2025-01-01T10:02:00Z", "10.00", "Ascent", "t1", "Cloud9", "def", "c1", False),
            ("s1", "g2", 1, "2025-01-01T10:05:00Z", "10.00", "Bind", "t1", "Cloud9", "atk", "c1", True),
        ],
    )
    connection.execute(
        "CREATE TABLE ability_casts (event_id VARCHAR, series_id VARCHAR, game_id VARCHAR, "
        "round_no INTEGER, t_round_s DOUBLE, player_id VARCHAR, player_name VARCHAR, "
        "team_id VARCHAR, team_name VARCHAR, agent VARCHAR, ability VARCHAR, category VARCHAR, "
        "side VARCHAR, x DOUBLE, y DOUBLE, aim_x DOUBLE, aim_y DOUBLE, callout VARCHAR)"
    )
    connection.executemany(
        "INSERT INTO ability_casts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("c1", "s1", "g1", 1, 5.0, "p1", "Player One", "t1", "Cloud9", "Cypher", "trapwire", "placeable", "def", 5321.6206, -4710.1274, 0.6, 0.8, "A Main"),
            ("c2", "s1", "g1", 1, 8.0, "p1", "Player One", "t1", "Cloud9", "Cypher", "trapwire", "placeable", "def", 5321.6206, -4710.1274, 0.6, 0.8, "A Main"),
            ("c3", "s1", "g1", 2, 25.0, "p1", "Player One", "t1", "Cloud9", "Omen", "dark-cover", "smoke", "def", -1983.6713, -5840.8125, 0.0, 0.0, "B Main"),
            ("c4", "s1", "g2", 1, 5.0, "p1", "Player One", "t1", "Cloud9", "Cypher", "trapwire", "placeable", "atk", 100.0, 200.0, 0.6, 0.8, "Attacker Spawn"),
        ],
    )
    connection.execute(
        "CREATE TABLE weapon_holdings (event_id VARCHAR, series_id VARCHAR, game_id VARCHAR, round_no INTEGER, "
        "player_id VARCHAR, player_name VARCHAR, team_id VARCHAR, team_name VARCHAR, agent VARCHAR, "
        "weapon VARCHAR, acquired_via VARCHAR, side VARCHAR, setup_x DOUBLE, setup_y DOUBLE, "
        "setup_t_s DOUBLE, callout VARCHAR, aggression VARCHAR)"
    )
    connection.execute(
        "INSERT INTO weapon_holdings VALUES ('buy-1', 's1', 'g1', 1, 'p1', 'Player One', 't1', 'Cloud9', "
        "'Jett', 'Operator', 'purchase', 'def', 1, 2, 3, 'A Main', NULL)"
    )
    connection.execute(
        "CREATE TABLE bomb_events (event_id VARCHAR, series_id VARCHAR, game_id VARCHAR, "
        "round_no INTEGER, t_round_s DOUBLE, action VARCHAR, player_id VARCHAR, "
        "player_name VARCHAR, team_id VARCHAR, team_name VARCHAR, agent VARCHAR, side VARCHAR, "
        "x DOUBLE, y DOUBLE, callout VARCHAR, site VARCHAR)"
    )
    connection.executemany(
        "INSERT INTO bomb_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("b1", "s1", "g1", 1, 35.0, "plant", "p1", "Player One", "t1", "Cloud9", "Jett", "atk", 5321.6206, -4710.1274, "A Main", "A"),
            ("b2", "s1", "g1", 2, 15.0, "plant", "p2", "Player Two", "t1", "Cloud9", "Omen", "atk", 5321.6206, -4710.1274, "A Main", "A"),
            ("b3", "s1", "g1", 2, 45.0, "defuse", "p3", "Player Three", "t1", "Cloud9", "Sage", "def", 5321.6206, -4710.1274, "A Main", "A"),
        ],
    )
    yield connection
    connection.close()