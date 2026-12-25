from __future__ import annotations

from typing import Any

from valscout.analytics.filters import fetch_dicts, table_exists

PROFILED_WEAPONS = ("Operator", "Odin")


def weapon_coverage(connection: Any, weapons: tuple[str, ...] = PROFILED_WEAPONS) -> list[dict[str, Any]]:
    """Report how each ingested series observes profiled weapons, per acquisition source.

    Quantities that the feeds never record, such as purchases of a rifle, stay at zero
    instead of being inferred from kills.
    """
    if not table_exists(connection, "rounds"):
        return []
    rounds = fetch_dicts(
        connection,
        "SELECT series_id, count(DISTINCT (game_id, round_no)) AS rounds, "
        "count(DISTINCT game_id) AS games, min(start_ts) AS first_seen, max(start_ts) AS last_seen "
        "FROM rounds GROUP BY series_id ORDER BY series_id",
    )
    holdings: list[dict[str, Any]] = []
    if table_exists(connection, "weapon_holdings"):
        placeholders = ", ".join("?" for _ in weapons)
        holdings = fetch_dicts(
            connection,
            "SELECT series_id, weapon, acquired_via, count(*) AS observations, "
            "count(DISTINCT (game_id, round_no)) AS rounds "
            f"FROM weapon_holdings WHERE lower(weapon) IN ({placeholders}) "
            "GROUP BY series_id, weapon, acquired_via",
            [weapon.lower() for weapon in weapons],
        )
    report = []
    for row in rounds:
        sources: dict[str, dict[str, int]] = {}
        for holding in holdings:
            if holding["series_id"] != row["series_id"]:
                continue
            key = f"{str(holding['weapon']).title()}/{holding['acquired_via']}"
            sources[key] = {"observations": holding["observations"], "rounds": holding["rounds"]}
        report.append({
            "series_id": row["series_id"], "games": row["games"], "rounds": row["rounds"],
            "first_seen": row["first_seen"], "last_seen": row["last_seen"],
            "sources": dict(sorted(sources.items())),
            "direct_inventory_events": sum(
                value["observations"] for key, value in sources.items()
                if key.endswith("/purchase") or key.endswith("/pickup")
            ),
        })
    return report
