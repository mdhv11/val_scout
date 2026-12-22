from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha1
from math import sqrt
from statistics import median
from typing import Any

from valscout.analytics.evidence import evidence_for
from valscout.analytics.filters import cast_conditions, fetch_dicts, round_conditions, table_exists
from valscout.api.schemas import ScoutFilter
from valscout.spatial.callouts import nearest_callout
from valscout.spatial.maps import game_to_uv

HEX_SIZE = 0.035
LANDING_PROJECTION_CM = 500.0


def _round_key(row: dict[str, Any]) -> tuple[str | None, str | None, int | None]:
    return row.get("series_id"), row.get("game_id"), row.get("round_no")


def _hex_bin(u: float, v: float) -> tuple[int, int, float, float]:
    qf = (sqrt(3.0) / 3.0 * u - 1.0 / 3.0 * v) / HEX_SIZE
    rf = (2.0 / 3.0 * v) / HEX_SIZE
    xf, zf, yf = qf, rf, -qf - rf
    rx, ry, rz = round(xf), round(yf), round(zf)
    x_diff, y_diff, z_diff = abs(rx - xf), abs(ry - yf), abs(rz - zf)
    if x_diff > y_diff and x_diff > z_diff:
        rx = -ry - rz
    elif y_diff > z_diff:
        ry = -rx - rz
    else:
        rz = -rx - ry
    q, r = rx, rz
    center_u = HEX_SIZE * sqrt(3.0) * (q + r / 2.0)
    center_v = HEX_SIZE * 1.5 * r
    return q, r, center_u, center_v


def _empty_result(rounds: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    analysed = rounds or []
    return {"bins": [], "tendencies": [], "evidence": evidence_for(analysed, set())}


def utility_heatmap(connection: Any, filters: ScoutFilter) -> dict[str, Any]:
    if not table_exists(connection, "rounds") or not table_exists(connection, "ability_casts"):
        return _empty_result()
    if filters.weapon and not table_exists(connection, "weapon_holdings"):
        return _empty_result()

    round_where, round_parameters = round_conditions(filters)
    rounds = fetch_dicts(
        connection,
        "SELECT DISTINCT r.series_id, r.game_id, r.round_no, r.start_ts, r.patch, r.map, r.team_name "
        f"FROM rounds r WHERE {round_where}",
        round_parameters,
    )
    if not rounds:
        return _empty_result()

    cast_where, cast_parameters = cast_conditions(filters)
    casts = fetch_dicts(
        connection,
        "SELECT a.event_id, a.series_id, a.game_id, a.round_no, a.t_round_s, a.player_id, "
        "a.player_name, a.team_id, a.team_name, a.agent, a.ability, a.category, a.side, "
        "a.x, a.y, a.aim_x, a.aim_y, a.callout, r.map "
        "FROM ability_casts a INNER JOIN rounds r "
        "ON a.series_id = r.series_id AND a.game_id = r.game_id AND a.round_no = r.round_no AND a.team_id = r.team_id "
        f"WHERE {round_where} AND {cast_where}",
        round_parameters + cast_parameters,
    )

    rounds_by_map: defaultdict[str | None, dict[tuple[str | None, str | None, int | None], dict[str, Any]]] = defaultdict(dict)
    for row in rounds:
        rounds_by_map[row.get("map")][_round_key(row)] = row

    bins: dict[tuple[str | None, int, int], dict[str, Any]] = {}
    groups: dict[tuple[str | None, str, str | None, str | None], dict[str, Any]] = {}
    observed_rounds: set[tuple[str | None, str | None, int | None]] = set()
    for cast in casts:
        map_name = cast.get("map")
        x = cast.get("x")
        y = cast.get("y")
        if (
            filters.estimate_landing and cast.get("category") == "placeable"
            and x is not None and y is not None
            and cast.get("aim_x") is not None and cast.get("aim_y") is not None
        ):
            x = float(x) + float(cast["aim_x"]) * LANDING_PROJECTION_CM
            y = float(y) + float(cast["aim_y"]) * LANDING_PROJECTION_CM
        uv = game_to_uv(map_name, x, y)
        if uv is None:
            continue
        callout = nearest_callout(map_name, x, y) if filters.estimate_landing or not cast.get("callout") else None
        callout_name = callout.name if callout else cast.get("callout")
        if not callout_name:
            continue
        observed_rounds.add(_round_key(cast))

        q, r, center_u, center_v = _hex_bin(*uv)
        bin_key = (map_name, q, r)
        bin_value = bins.setdefault(bin_key, {
            "map": map_name, "u": center_u, "v": center_v, "points": [], "round_keys": set(),
            "abilities": Counter(),
        })
        ability = str(cast.get("ability") or "Unknown ability")
        bin_value["abilities"][ability, cast.get("agent")] += 1
        bin_value["points"].append(uv)
        bin_value["round_keys"].add(_round_key(cast))

        group_key = (map_name, ability, cast.get("agent"), str(callout_name))
        group = groups.setdefault(group_key, {
            "map": map_name, "ability": ability,
            "agent": cast.get("agent"), "callout": str(callout_name),
            "round_keys": set(), "u_values": [], "v_values": [], "times": [],
            "category": cast.get("category"),
        })
        group["round_keys"].add(_round_key(cast))
        if cast["t_round_s"] is not None:
            group["times"].append(cast["t_round_s"])
        group["u_values"].append(uv[0])
        group["v_values"].append(uv[1])

    result_bins = [
        {
            "map": value["map"], "u": value["u"], "v": value["v"], "radius": HEX_SIZE,
            "abilities": [
                {"ability": ability, "agent": agent, "casts": count}
                for (ability, agent), count in sorted(
                    value["abilities"].items(),
                    key=lambda item: (-item[1], item[0][0], item[0][1] or ""),
                )
            ],
            "points": value["points"], "count": len(value["points"]), "rounds": len(value["round_keys"]),
        }
        for _, value in sorted(bins.items(), key=lambda item: (str(item[0][0]), item[0][1], item[0][2]))
    ]
    tendencies = []
    team_label = next((row.get("team_name") for row in rounds if row.get("team_name")), filters.team)
    for group_key, group in groups.items():
        denominator = list(rounds_by_map[group["map"]].values())
        evidence = evidence_for(denominator, group["round_keys"])
        u = sum(group["u_values"]) / len(group["u_values"])
        v = sum(group["v_values"]) / len(group["v_values"])
        identifier = sha1("|".join(str(item) for item in group_key).encode()).hexdigest()[:12]
        location = f" at {group['callout']}" if group["callout"] else ""
        map_text = f" on {group['map']}" if group["map"] else ""
        agent_text = f" {group['agent']}" if group["agent"] else ""
        text = (
            f"{team_label}{agent_text} uses {group['ability']}{location}{map_text} "
            f"in {evidence['pct']:.0f}% ({evidence['rounds']}/{evidence['total_rounds']} rounds)"
        )
        tendencies.append({
            "id": identifier, "text": text, "callout": group["callout"], "map": group["map"],
            "u": u, "v": v, "ability": group["ability"], "agent": group["agent"],
            "category": group["category"], "evidence": evidence,
            "casts": len(group["u_values"]),
            "median_time_s": median(group["times"]) if group["times"] else None,
            "estimated": filters.estimate_landing and group["category"] == "placeable",
        })
    tendencies.sort(key=lambda item: (-item["evidence"]["pct"], -item["evidence"]["rounds"], item["callout"], item["ability"]))
    return {"bins": result_bins, "tendencies": tendencies, "evidence": evidence_for(rounds, observed_rounds)}