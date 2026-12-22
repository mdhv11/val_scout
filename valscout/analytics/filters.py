from __future__ import annotations

from typing import Any

from valscout.api.schemas import ScoutFilter


def _list_condition(column: str, values: list[str], alias: str) -> tuple[str | None, list[Any]]:
    if not values:
        return None, []
    placeholders = ", ".join("?" for _ in values)
    return f"{alias}.{column} IN ({placeholders})", list(values)


def round_conditions(
    filters: ScoutFilter,
    alias: str = "r",
    *,
    include_weapon: bool = True,
) -> tuple[str, list[Any]]:
    conditions: list[str] = []
    parameters: list[Any] = []
    if filters.team:
        conditions.append(f"{alias}.team_id = ?")
        parameters.append(filters.team)
    if filters.map:
        conditions.append(f"lower({alias}.map) = lower(?)")
        parameters.append(filters.map)
    if filters.comp:
        conditions.append(f"{alias}.comp_key = ?")
        parameters.append(filters.comp)
    for column, values in (("patch", filters.patch),):
        condition, values_parameters = _list_condition(column, values, alias)
        if condition:
            conditions.append(condition)
            parameters.extend(values_parameters)
    if filters.side:
        conditions.append(f"lower({alias}.side) = lower(?)")
        parameters.append(filters.side)
    if include_weapon and filters.weapon:
        conditions.append(
            "EXISTS (SELECT 1 FROM weapon_holdings wh "
            f"WHERE wh.series_id = {alias}.series_id AND wh.game_id = {alias}.game_id "
            f"AND wh.round_no = {alias}.round_no AND wh.team_id = {alias}.team_id "
            "AND lower(wh.weapon) = lower(?) AND wh.acquired_via <> 'drop')"
        )
        parameters.append(filters.weapon)
    return (" AND ".join(conditions) if conditions else "TRUE"), parameters


def cast_conditions(filters: ScoutFilter, alias: str = "a") -> tuple[str, list[Any]]:
    conditions: list[str] = []
    parameters: list[Any] = []
    for column, values in (
        ("player_id", filters.players),
        ("agent", filters.agents),
        ("ability", filters.abilities),
        ("category", filters.categories),
    ):
        condition, values_parameters = _list_condition(column, values, alias)
        if condition:
            conditions.append(condition)
            parameters.extend(values_parameters)
    conditions.append(f"({alias}.t_round_s IS NULL OR {alias}.t_round_s BETWEEN ? AND ?)")
    parameters.extend((filters.t_from, filters.t_to))
    return " AND ".join(conditions), parameters


def fetch_dicts(connection: Any, query: str, parameters: list[Any] | None = None) -> list[dict[str, Any]]:
    cursor = connection.execute(query, parameters or [])
    columns = [column[0] for column in cursor.description or []]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def table_exists(connection: Any, table_name: str) -> bool:
    row = connection.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [table_name],
    ).fetchone()
    return bool(row and row[0])