from __future__ import annotations

from collections import defaultdict
from hashlib import sha1
from statistics import median
from typing import Any

from valscout.analytics.bins import HEX_SIZE, hex_bin
from valscout.analytics.evidence import evidence_for
from valscout.analytics.filters import fetch_dicts, round_conditions, table_exists
from valscout.api.schemas import ScoutFilter
from valscout.config import ROUND_TIME_BUCKETS
from valscout.spatial.maps import game_to_uv

RoundKey = tuple[Any, Any, Any]


def _round_key(row: dict[str, Any]) -> RoundKey:
    return row.get("series_id"), row.get("game_id"), row.get("round_no")


def _identifier(*parts: Any) -> str:
    return sha1("|".join(str(part) for part in parts).encode()).hexdigest()[:12]


def _time_bucket(elapsed: float | None) -> str | None:
    if elapsed is None:
        return None
    for start, end, label in ROUND_TIME_BUCKETS:
        if elapsed >= start and (end is None or elapsed < end):
            return label
    return None


def plant_profile(connection: Any, filters: ScoutFilter) -> dict[str, Any]:
    """Summarize where, when and how often a team plants the spike."""
    where, parameters = round_conditions(filters)
    rounds: list[dict[str, Any]] = []
    plants: list[dict[str, Any]] = []
    defuses: list[dict[str, Any]] = []
    if table_exists(connection, "rounds"):
        rounds = fetch_dicts(connection, f"SELECT DISTINCT r.* FROM rounds r WHERE {where}", parameters)
    if rounds and table_exists(connection, "bomb_events"):
        events = fetch_dicts(
            connection,
            "SELECT b.*, r.map AS round_map FROM bomb_events b JOIN rounds r "
            "USING (series_id, game_id, round_no) "
            f"WHERE {where} AND b.team_id = r.team_id "
            "AND (b.t_round_s IS NULL OR b.t_round_s BETWEEN ? AND ?)",
            parameters + [filters.t_from, filters.t_to],
        )
        for row in events:
            if filters.players and row.get("player_id") not in filters.players:
                continue
            if filters.agents and row.get("agent") not in filters.agents:
                continue
            if row.get("action") == "plant":
                plants.append(row)
            elif row.get("action") == "defuse":
                defuses.append(row)

    attack_rounds = [row for row in rounds if row.get("side") == "atk"] or rounds
    plant_rounds = {_round_key(row) for row in plants}
    team_label = next((row.get("team_name") for row in rounds if row.get("team_name")), filters.team)

    sites: list[dict[str, Any]] = []
    by_site: dict[tuple[Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for row in plants:
        by_site[row.get("round_map"), row.get("site")].append(row)
    for (map_name, site), entries in by_site.items():
        keys = {_round_key(row) for row in entries}
        planted_on_map = {
            _round_key(row) for row in plants if row.get("round_map") == map_name
        }
        times = [row["t_round_s"] for row in entries if row.get("t_round_s") is not None]
        sites.append({
            "map": map_name,
            "site": site,
            "plants": len(entries),
            "rounds": len(keys),
            "share_pct": round(100.0 * len(keys) / len(planted_on_map), 1) if planted_on_map else 0.0,
            "median_time_s": median(times) if times else None,
            "evidence": evidence_for(
                [row for row in attack_rounds if row.get("map") == map_name], keys
            ),
        })
    sites.sort(key=lambda item: (-item["rounds"], str(item["map"]), str(item["site"])))

    bins: dict[tuple[Any, int, int], dict[str, Any]] = {}
    for row in plants:
        uv = game_to_uv(row.get("round_map"), row.get("x"), row.get("y"))
        if uv is None:
            continue
        q, r, center_u, center_v = hex_bin(*uv)
        value = bins.setdefault((row.get("round_map"), q, r), {
            "map": row.get("round_map"), "u": center_u, "v": center_v, "radius": HEX_SIZE,
            "points": [], "round_keys": set(), "callouts": defaultdict(int),
        })
        value["points"].append(uv)
        value["round_keys"].add(_round_key(row))
        if row.get("callout"):
            value["callouts"][row["callout"]] += 1

    timing: list[dict[str, Any]] = []
    by_bucket: dict[tuple[Any, str], list[dict[str, Any]]] = defaultdict(list)
    for row in plants:
        bucket = _time_bucket(row.get("t_round_s"))
        if bucket:
            by_bucket[row.get("site"), bucket].append(row)
    for (site, bucket), entries in by_bucket.items():
        share = round(100.0 * len(entries) / len(plants), 1) if plants else 0.0
        timing.append({
            "id": _identifier("plant-timing", site, bucket),
            "site": site, "bucket": bucket, "plants": len(entries), "share_pct": share,
            "text": f"{share:.0f}% of plants land {bucket} at site {site or 'unknown'}",
        })
    timing.sort(key=lambda item: (-item["share_pct"], str(item["site"]), item["bucket"]))

    tendencies: list[dict[str, Any]] = []
    by_callout: dict[tuple[Any, Any, Any], list[dict[str, Any]]] = defaultdict(list)
    for row in plants:
        if row.get("callout"):
            by_callout[row.get("round_map"), row.get("site"), row["callout"]].append(row)
    for (map_name, site, callout), entries in by_callout.items():
        keys = {_round_key(row) for row in entries}
        evidence = evidence_for(
            [row for row in attack_rounds if row.get("map") == map_name], keys
        )
        coordinates = [
            game_to_uv(map_name, row.get("x"), row.get("y")) for row in entries
        ]
        coordinates = [point for point in coordinates if point is not None]
        if not coordinates:
            continue
        times = [row["t_round_s"] for row in entries if row.get("t_round_s") is not None]
        tendencies.append({
            "id": _identifier("plant", map_name, site, callout),
            "text": (
                f"{team_label} plants at {callout}"
                + (f" on {map_name}" if map_name else "")
                + f" in {evidence['pct']:.0f}% ({evidence['rounds']}/{evidence['total_rounds']}) "
                "of attack rounds"
            ),
            "callout": callout, "map": map_name, "site": site,
            "u": sum(point[0] for point in coordinates) / len(coordinates),
            "v": sum(point[1] for point in coordinates) / len(coordinates),
            "plants": len(entries), "median_time_s": median(times) if times else None,
            "evidence": evidence,
        })
    tendencies.sort(key=lambda item: (-item["evidence"]["pct"], -item["plants"], str(item["callout"])))

    return {
        "plant_rate": evidence_for(attack_rounds, plant_rounds),
        "defuses": len({_round_key(row) for row in defuses}),
        "sites": sites,
        "bins": [
            {
                "map": value["map"], "u": value["u"], "v": value["v"], "radius": value["radius"],
                "points": value["points"], "count": len(value["points"]),
                "rounds": len(value["round_keys"]),
                "callouts": dict(sorted(value["callouts"].items(), key=lambda item: -item[1])),
            }
            for _, value in sorted(bins.items(), key=lambda item: (str(item[0][0]), item[0][1], item[0][2]))
        ],
        "timing": timing,
        "tendencies": tendencies,
        "evidence": evidence_for(attack_rounds, plant_rounds),
    }
