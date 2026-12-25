from __future__ import annotations

from collections import Counter, defaultdict
from math import log
from typing import Any

from valscout.analytics.antistrat import suggestions_for
from valscout.analytics.evidence import confidence_for
from valscout.analytics.filters import cast_conditions, fetch_dicts, round_conditions, table_exists
from valscout.analytics.operator import operator_profile
from valscout.analytics.utility import utility_heatmap
from valscout.api.schemas import OperatorFilter, ScoutFilter

MIN_SCORED_CASTS = 5


def predictability(locations: Counter[str]) -> float:
    """Return how concentrated a set of locations is, from 0 (spread out) to 1 (always the same)."""
    total = sum(locations.values())
    if total == 0 or len(locations) <= 1:
        return 1.0 if total else 0.0
    entropy = -sum((count / total) * log(count / total) for count in locations.values())
    return round(1.0 - entropy / log(len(locations)), 3)


def predictability_scores(
    connection: Any,
    filters: ScoutFilter,
    *,
    min_casts: int = MIN_SCORED_CASTS,
) -> list[dict[str, Any]]:
    """Score how repeatable each player and ability pairing is across its callouts.

    Pairings with fewer casts than ``min_casts`` are left out, because a single cast would
    otherwise score as perfectly predictable.
    """
    if not table_exists(connection, "rounds") or not table_exists(connection, "ability_casts"):
        return []
    round_where, round_parameters = round_conditions(filters)
    cast_where, cast_parameters = cast_conditions(filters)
    casts = fetch_dicts(
        connection,
        "SELECT a.player_id, a.player_name, a.agent, a.ability, a.callout, a.series_id, "
        "a.game_id, a.round_no FROM ability_casts a INNER JOIN rounds r "
        "ON a.series_id = r.series_id AND a.game_id = r.game_id AND a.round_no = r.round_no "
        "AND a.team_id = r.team_id "
        f"WHERE {round_where} AND {cast_where} AND a.callout IS NOT NULL",
        round_parameters + cast_parameters,
    )
    grouped: dict[tuple[Any, Any, Any, Any], Counter[str]] = defaultdict(Counter)
    rounds_seen: dict[tuple[Any, Any, Any, Any], set[tuple[Any, Any, Any]]] = defaultdict(set)
    for cast in casts:
        key = (cast["player_id"], cast["player_name"], cast["agent"], cast["ability"])
        grouped[key][str(cast["callout"])] += 1
        rounds_seen[key].add((cast["series_id"], cast["game_id"], cast["round_no"]))
    scores = []
    for (player_id, player_name, agent, ability), locations in grouped.items():
        favourite, favourite_casts = locations.most_common(1)[0]
        total = sum(locations.values())
        if total < min_casts:
            continue
        scores.append({
            "player_id": player_id, "player_name": player_name, "agent": agent, "ability": ability,
            "score": predictability(locations), "casts": total, "rounds": len(rounds_seen[player_id, player_name, agent, ability]),
            "callouts": len(locations), "top_callout": favourite,
            "top_callout_pct": round(100.0 * favourite_casts / total, 1),
            "confidence": confidence_for(len(rounds_seen[player_id, player_name, agent, ability])),
            "text": (
                f"{player_name or player_id or 'Unknown player'} places {ability} at {favourite} in "
                f"{round(100.0 * favourite_casts / total):.0f}% of their {total} casts"
            ),
        })
    scores.sort(key=lambda item: (-item["score"], -item["casts"], str(item["ability"])))
    return scores


def selfscout_report(connection: Any, filters: ScoutFilter) -> dict[str, Any]:
    utility = utility_heatmap(connection, filters)
    operator = operator_profile(connection, OperatorFilter(**{
        **filters.model_dump(), "weapon": filters.weapon if filters.weapon in ("Operator", "Odin") else "Operator",
    }))
    labels = {"team": "Our team", "weapon": operator["weapon"]}
    return {
        "utility": utility,
        "operator": operator,
        "predictability": predictability_scores(connection, filters),
        "suggestions": (
            suggestions_for(utility["tendencies"], "utility", labels)
            + suggestions_for(operator["setup_tendencies"], "operator", labels)
        ),
    }
