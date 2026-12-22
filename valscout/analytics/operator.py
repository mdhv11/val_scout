from collections import defaultdict
from typing import Any

from valscout.analytics.evidence import evidence_for
from valscout.analytics.filters import fetch_dicts, round_conditions, table_exists
from valscout.api.schemas import OperatorFilter
from valscout.config import ROUND_TIME_BUCKETS
from valscout.spatial.maps import game_to_uv


def operator_profile(connection: Any, filters: OperatorFilter) -> dict[str, Any]:
    where, parameters = round_conditions(filters, include_weapon=False)
    rounds = []
    observations = []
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
    observed_rounds = set()
    purchase_rounds = set()
    holders = defaultdict(set)
    positions = []
    timings = {label: set() for _, _, label in ROUND_TIME_BUCKETS}
    for row in observations:
        if filters.players and row["player_id"] not in filters.players:
            continue
        if filters.agents and row["agent"] not in filters.agents:
            continue
        key = row["series_id"], row["game_id"], row["round_no"]
        source = row["acquired_via"]
        observed_rounds.add(key)
        if source == "purchase":
            purchase_rounds.add(key)
        holders[row["player_id"], row["player_name"], row["agent"]].add(key)
        elapsed = row["setup_t_s"]
        if source == "kill" and elapsed is not None:
            for start, end, label in ROUND_TIME_BUCKETS:
                if elapsed >= start and (end is None or elapsed < end):
                    timings[label].add(key)
                    break
        uv = game_to_uv(row["map"], row["setup_x"], row["setup_y"])
        if uv is not None:
            positions.append({
                "map": row["map"], "u": uv[0], "v": uv[1], "source": source,
                "callout": row["callout"], "round_no": row["round_no"],
            })
    return {
        "weapon": filters.weapon,
        "observed_possession": evidence_for(rounds, observed_rounds),
        "recorded_purchases": evidence_for(rounds, purchase_rounds),
        "holders": [
            {"player_id": player, "player_name": name, "agent": agent,
             "rounds": len(keys), "share_pct": round(100 * len(keys) / len(observed_rounds), 1)}
            for (player, name, agent), keys in sorted(
                holders.items(), key=lambda item: (-len(item[1]), tuple(value or "" for value in item[0]))
            )
        ],
        "positions": positions,
        "kill_timings": {label: evidence_for(rounds, keys) for label, keys in timings.items()},
    }
