from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from valscout.analytics.filters import fetch_dicts, table_exists
from valscout.api.dependencies import get_db

router = APIRouter(prefix="/meta", tags=["meta"])


def _round_filter(team: str | None, map_name: str | None) -> tuple[str, list[str]]:
    conditions = []
    parameters = []
    if team:
        conditions.append("r.team_id = ?")
        parameters.append(team)
    if map_name:
        conditions.append("lower(r.map) = lower(?)")
        parameters.append(map_name)
    return (" AND ".join(conditions) if conditions else "TRUE"), parameters


def _round_values(connection: Any, column: str, team: str | None, map_name: str | None) -> list[str]:
    if not table_exists(connection, "rounds"):
        return []
    where, parameters = _round_filter(team, map_name)
    rows = fetch_dicts(connection, f"SELECT DISTINCT r.{column} AS value FROM rounds r WHERE {where} AND r.{column} IS NOT NULL ORDER BY value", parameters)
    return [str(row["value"]) for row in rows]


@router.get("/options")
def options(
    team: str | None = None,
    map: str | None = None,
    connection: Any = Depends(get_db),
) -> dict[str, Any]:
    teams = []
    if table_exists(connection, "rounds"):
        rows = fetch_dicts(
            connection,
            "SELECT DISTINCT r.team_id AS id, r.team_name AS name FROM rounds r WHERE r.team_id IS NOT NULL ORDER BY name, id",
        )
        teams = [{"id": row["id"], "name": row.get("name") or row["id"]} for row in rows]

    maps = _round_values(connection, "map", team, None)
    rounds = _round_filter(team, map)[0]
    round_parameters = [value for value in (team, map) if value]
    patches = _round_values(connection, "patch", team, map)
    sides = _round_values(connection, "side", team, map)
    compositions = _round_values(connection, "comp_key", team, map)

    players: list[dict[str, Any]] = []
    agents: list[str] = []
    abilities: list[str] = []
    categories: list[str] = []
    if table_exists(connection, "ability_casts") and table_exists(connection, "rounds"):
        query = (
            "SELECT DISTINCT a.player_id AS id, a.player_name AS name FROM ability_casts a "
            "JOIN rounds r ON a.series_id = r.series_id AND a.game_id = r.game_id "
            "AND a.round_no = r.round_no AND a.team_id = r.team_id "
            f"WHERE {rounds} AND a.player_id IS NOT NULL ORDER BY name, id"
        )
        players = fetch_dicts(connection, query, round_parameters)
        for column, target in (("agent", agents), ("ability", abilities), ("category", categories)):
            values = fetch_dicts(
                connection,
                "SELECT DISTINCT a." + column + " AS value FROM ability_casts a "
                "JOIN rounds r ON a.series_id = r.series_id AND a.game_id = r.game_id "
                "AND a.round_no = r.round_no AND a.team_id = r.team_id "
                f"WHERE {rounds} AND a.{column} IS NOT NULL ORDER BY value",
                round_parameters,
            )
            target.extend(str(row["value"]) for row in values)

    weapons = []
    if table_exists(connection, "weapon_holdings") and table_exists(connection, "rounds"):
        where, parameters = _round_filter(team, map)
        rows = fetch_dicts(
            connection,
            "SELECT DISTINCT lower(wh.weapon) AS value FROM weapon_holdings wh "
            "JOIN rounds r ON wh.series_id = r.series_id AND wh.game_id = r.game_id "
            "AND wh.round_no = r.round_no AND wh.team_id = r.team_id "
            f"WHERE {where} AND wh.weapon IS NOT NULL ORDER BY value",
            parameters,
        )
        # Sources spell the same weapon differently, so the picker offers one label per weapon.
        weapons = [str(row["value"]).title() for row in rows]

    return {
        "teams": teams,
        "maps": maps,
        "players": players,
        "agents": agents,
        "compositions": compositions,
        "patches": patches,
        "sides": sides,
        "weapons": weapons,
        "abilities": abilities,
        "categories": categories,
    }