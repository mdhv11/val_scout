from __future__ import annotations

from collections import defaultdict
from hashlib import sha1
from statistics import median
from typing import Any

from valscout.analytics.bins import HEX_SIZE, hex_bin
from valscout.analytics.evidence import evidence_for
from valscout.analytics.filters import fetch_dicts, round_conditions, table_exists
from valscout.api.schemas import OperatorFilter
from valscout.config import ROUND_TIME_BUCKETS
from valscout.spatial.callouts import nearest_callout
from valscout.spatial.maps import game_to_uv
from valscout.spatial.setups import setup_aggression

DIRECT_SOURCES = ("purchase", "pickup")
FALLBACK_SOURCES = ("kill", "death")

RoundKey = tuple[Any, Any, Any]


def _round_key(row: dict[str, Any]) -> RoundKey:
    return row.get("series_id"), row.get("game_id"), row.get("round_no")


def _time_bucket(elapsed: float | None) -> str | None:
    if elapsed is None:
        return None
    for start, end, label in ROUND_TIME_BUCKETS:
        if elapsed >= start and (end is None or elapsed < end):
            return label
    return None


def _identifier(*parts: Any) -> str:
    return sha1("|".join(str(part) for part in parts).encode()).hexdigest()[:12]


def _death_observations(
    connection: Any,
    where: str,
    parameters: list[Any],
    filters: OperatorFilter,
    holders_by_round: dict[RoundKey, set[str | None]],
) -> list[dict[str, Any]]:
    """Return positions where a known holder died, used only as a fallback observation."""
    if not holders_by_round or not table_exists(connection, "kills"):
        return []
    deaths = fetch_dicts(
        connection,
        "SELECT k.series_id, k.game_id, k.round_no, k.victim_id, k.victim_name, k.t_round_s, "
        "k.vx, k.vy, r.map, r.side, r.team_name FROM kills k JOIN rounds r "
        "USING (series_id, game_id, round_no) "
        f"WHERE {where} AND (k.t_round_s IS NULL OR k.t_round_s BETWEEN ? AND ?)",
        parameters + [filters.t_from, filters.t_to],
    )
    observations = []
    for row in deaths:
        key = _round_key(row)
        if row["victim_id"] not in holders_by_round.get(key, set()):
            continue
        observations.append({
            "series_id": row["series_id"], "game_id": row["game_id"], "round_no": row["round_no"],
            "player_id": row["victim_id"], "player_name": row["victim_name"], "agent": None,
            "acquired_via": "death", "side": row["side"], "map": row["map"],
            "setup_x": row["vx"], "setup_y": row["vy"], "setup_t_s": row["t_round_s"],
            "callout": None, "team_name": row["team_name"],
        })
    return observations


def operator_profile(connection: Any, filters: OperatorFilter) -> dict[str, Any]:
    where, parameters = round_conditions(filters, include_weapon=False)
    rounds: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    if table_exists(connection, "rounds"):
        rounds = fetch_dicts(connection, f"SELECT DISTINCT r.* FROM rounds r WHERE {where}", parameters)
    if rounds and table_exists(connection, "weapon_holdings"):
        observations = fetch_dicts(
            connection,
            "SELECT w.*, r.map FROM weapon_holdings w JOIN rounds r "
            "USING (series_id, game_id, round_no, team_id) "
            f"WHERE {where} AND lower(w.weapon) = lower(?) AND w.acquired_via <> 'drop' "
            "AND (w.setup_t_s IS NULL OR w.setup_t_s BETWEEN ? AND ?) "
            "ORDER BY r.start_ts, w.series_id, w.game_id, w.round_no, w.setup_t_s, w.event_id",
            parameters + [filters.weapon, filters.t_from, filters.t_to],
        )

    def keep(row: dict[str, Any]) -> bool:
        if filters.players and row.get("player_id") not in filters.players:
            return False
        return not (filters.agents and row.get("agent") not in filters.agents)

    observations = [row for row in observations if keep(row)]
    holders_by_round: dict[RoundKey, set[str | None]] = defaultdict(set)
    for row in observations:
        holders_by_round[_round_key(row)].add(row.get("player_id"))
    observations += [
        row for row in _death_observations(connection, where, parameters, filters, holders_by_round)
        if keep(row)
    ]

    round_sides = {_round_key(row): row.get("side") for row in rounds}
    round_order = {
        _round_key(row): index
        for index, row in enumerate(sorted(
            rounds, key=lambda item: (str(item.get("start_ts") or ""), str(item.get("game_id") or ""), item.get("round_no") or 0)
        ))
    }
    observed_rounds: set[RoundKey] = set()
    source_rounds: dict[str, set[RoundKey]] = defaultdict(set)
    holders: dict[tuple[Any, Any, Any], set[RoundKey]] = defaultdict(set)
    positions: list[dict[str, Any]] = []
    setups: dict[tuple[RoundKey, Any], dict[str, Any]] = {}
    timings: dict[str, set[RoundKey]] = {label: set() for _, _, label in ROUND_TIME_BUCKETS}
    possession_by_round: dict[RoundKey, list[dict[str, Any]]] = defaultdict(list)

    for row in observations:
        key = _round_key(row)
        source = row["acquired_via"]
        observed_rounds.add(key)
        source_rounds[source].add(key)
        holders[row.get("player_id"), row.get("player_name"), row.get("agent")].add(key)
        elapsed = row.get("setup_t_s")
        bucket = _time_bucket(elapsed)
        if bucket and source in FALLBACK_SOURCES:
            timings[bucket].add(key)
        side = row.get("side") or round_sides.get(key)
        placement = setup_aggression(row.get("map"), row.get("setup_x"), row.get("setup_y")) if side == "def" else {
            "site": None, "aggression": "unknown", "advance": None,
        }
        callout = row.get("callout")
        if not callout:
            point = nearest_callout(row.get("map"), row.get("setup_x"), row.get("setup_y"))
            callout = point.name if point else None
        uv = game_to_uv(row.get("map"), row.get("setup_x"), row.get("setup_y"))
        record = {
            "map": row.get("map"), "u": uv[0] if uv else None, "v": uv[1] if uv else None,
            "source": source, "provenance": "direct" if source in DIRECT_SOURCES else "fallback",
            "callout": callout, "round_no": row.get("round_no"), "side": side,
            "player_id": row.get("player_id"), "player_name": row.get("player_name"),
            "agent": row.get("agent"),
            "elapsed_s": float(elapsed) if elapsed is not None else None,
            "site": placement["site"], "aggression": placement["aggression"],
        }
        if uv is not None:
            positions.append(record)
        possession_by_round[key].append(record)
        if uv is not None and side == "def":
            setup_key = (key, row.get("player_id"))
            previous = setups.get(setup_key)
            if previous is None or (
                record["elapsed_s"] is not None
                and (previous["elapsed_s"] is None or record["elapsed_s"] < previous["elapsed_s"])
            ):
                setups[setup_key] = record

    setup_values = list(setups.values())
    setup_rounds = {key for key, _ in setups}
    bins: dict[tuple[Any, int, int], dict[str, Any]] = {}
    for (round_key, _), record in setups.items():
        q, r, center_u, center_v = hex_bin(record["u"], record["v"])
        value = bins.setdefault((record["map"], q, r), {
            "map": record["map"], "u": center_u, "v": center_v, "radius": HEX_SIZE,
            "points": [], "round_keys": set(), "aggression": defaultdict(int),
        })
        value["points"].append((record["u"], record["v"]))
        value["round_keys"].add(round_key)
        value["aggression"][record["aggression"]] += 1

    location_tendencies = []
    by_callout: dict[tuple[Any, Any, str], list[tuple[RoundKey, dict[str, Any]]]] = defaultdict(list)
    for (round_key, _), record in setups.items():
        if record["callout"]:
            by_callout[record["map"], record["callout"], record["aggression"]].append((round_key, record))
    team_label = next((row.get("team_name") for row in rounds if row.get("team_name")), filters.team)
    for (map_name, callout, aggression), entries in by_callout.items():
        records = [record for _, record in entries]
        round_keys = {round_key for round_key, _ in entries}
        evidence = evidence_for(
            [row for row in rounds if row.get("map") == map_name and _round_key(row) in setup_rounds],
            round_keys,
        )
        times = [record["elapsed_s"] for record in records if record["elapsed_s"] is not None]
        label = {"aggressive": "an aggressive", "passive": "a passive"}.get(aggression, "an unclassified")
        location_tendencies.append({
            "id": _identifier("setup", map_name, callout, aggression),
            "text": (
                f"{team_label} sets up {label} {filters.weapon} angle at {callout}"
                + (f" on {map_name}" if map_name else "")
                + f" in {evidence['pct']:.0f}% ({evidence['rounds']}/{evidence['total_rounds']}) "
                "of defense rounds with an observed setup"
            ),
            "callout": callout, "map": map_name, "aggression": aggression,
            "u": sum(record["u"] for record in records) / len(records),
            "v": sum(record["v"] for record in records) / len(records),
            "observations": len(records), "rounds_observed": len(round_keys),
            "median_time_s": median(times) if times else None,
            "evidence": evidence,
        })
    location_tendencies.sort(key=lambda item: (-item["evidence"]["pct"], -item["observations"], str(item["callout"])))

    timing_tendencies = []
    by_timing: dict[tuple[Any, str], list[dict[str, Any]]] = defaultdict(list)
    for record in setup_values:
        bucket = _time_bucket(record["elapsed_s"])
        if bucket and record["callout"]:
            by_timing[record["callout"], bucket].append(record)
    for (callout, bucket), records in by_timing.items():
        share = round(100.0 * len(records) / len(setup_values), 1) if setup_values else 0.0
        timing_tendencies.append({
            "id": _identifier("timing", callout, bucket),
            "callout": callout, "bucket": bucket, "observations": len(records), "share_pct": share,
            "text": f"{share:.0f}% of observed {filters.weapon} setups happen {bucket} at {callout}",
        })
    timing_tendencies.sort(key=lambda item: (-item["share_pct"], item["callout"], item["bucket"]))

    timeline = []
    previous_holders: set[Any] | None = None
    previous_round: RoundKey | None = None
    for key in sorted(possession_by_round, key=lambda item: round_order.get(item, 0)):
        records = possession_by_round[key]
        current = {record["player_id"] for record in records}
        gap = (
            int(key[2]) - int(previous_round[2]) - 1
            if previous_round is not None and key[1] == previous_round[1]
            and isinstance(key[2], int) and isinstance(previous_round[2], int)
            else None
        )
        if previous_holders is None or previous_round is None or key[1] != previous_round[1]:
            change = "first_observation"
        elif gap:
            change = "after_unobserved_rounds"
        elif current == previous_holders:
            change = "same_holder"
        else:
            change = "holder_changed"
        seen: dict[Any, dict[str, Any]] = {}
        for record in records:
            seen.setdefault(record["player_id"], {
                "player_id": record["player_id"], "player_name": record["player_name"],
                "agent": record["agent"], "source": record["source"], "provenance": record["provenance"],
            })
        timeline.append({
            "series_id": key[0], "game_id": key[1], "round_no": key[2],
            "change": change,
            "unobserved_rounds_before": gap,
            # A transfer is only confirmed by a direct inventory or purchase event, which the
            # GRID feeds do not provide for weapons, so observed changes stay unconfirmed.
            "confirmed_transfer": False,
            "holders": list(seen.values()),
        })
        previous_holders = current
        previous_round = key

    coverage = {
        "total_rounds": len(rounds),
        "observed_rounds": len(observed_rounds),
        "direct_rounds": len({key for source in DIRECT_SOURCES for key in source_rounds.get(source, set())}),
        "fallback_rounds": len({key for source in FALLBACK_SOURCES for key in source_rounds.get(source, set())}),
        "setup_rounds": len(setup_rounds),
        "by_source": {source: len(keys) for source, keys in sorted(source_rounds.items())},
        "note": (
            "Purchase and inventory events for this weapon were not recorded in the ingested feeds; "
            "possession is observed through kills and deaths only."
            if not any(source_rounds.get(source) for source in DIRECT_SOURCES)
            else "Possession combines recorded purchases with kill and death fallbacks."
        ),
    }

    return {
        "weapon": filters.weapon,
        "observed_possession": evidence_for(rounds, observed_rounds),
        "recorded_purchases": evidence_for(rounds, source_rounds.get("purchase", set())),
        "holders": [
            {"player_id": player, "player_name": name, "agent": agent,
             "rounds": len(keys), "share_pct": round(100 * len(keys) / len(observed_rounds), 1)}
            for (player, name, agent), keys in sorted(
                holders.items(), key=lambda item: (-len(item[1]), tuple(str(value or "") for value in item[0]))
            )
        ],
        "positions": positions,
        "setups": [
            {
                "map": value["map"], "u": value["u"], "v": value["v"], "radius": value["radius"],
                "points": value["points"], "count": len(value["points"]), "rounds": len(value["round_keys"]),
                "aggression": dict(sorted(value["aggression"].items())),
            }
            for _, value in sorted(bins.items(), key=lambda item: (str(item[0][0]), item[0][1], item[0][2]))
        ],
        "setup_tendencies": location_tendencies,
        "timing_tendencies": timing_tendencies,
        "kill_timings": {label: evidence_for(rounds, keys) for label, keys in timings.items()},
        "possession": timeline,
        "coverage": coverage,
    }
