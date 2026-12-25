from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from valscout.analytics.filters import fetch_dicts, round_conditions, table_exists
from valscout.analytics.operator import operator_profile
from valscout.analytics.utility import utility_heatmap
from valscout.api.schemas import OperatorFilter, ScoutFilter
from valscout.config import ANTISTRAT_MIN_PCT, ANTISTRAT_MIN_ROUNDS


def _static_rules_path() -> Path:
    return Path(__file__).resolve().parents[1] / "static" / "antistrat_rules.yaml"


@lru_cache(maxsize=2)
def load_rules(path: str | None = None) -> tuple[dict[str, Any], ...]:
    source = Path(path) if path else _static_rules_path()
    payload = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
    return tuple(rule for rule in payload.get("rules", []) if isinstance(rule, dict) and rule.get("id"))


def _matches(rule: dict[str, Any], tendency: dict[str, Any], source: str) -> bool:
    if rule.get("source", source) != source:
        return False
    conditions = rule.get("when", {}) or {}
    for field, column in (("categories", "category"), ("abilities", "ability"), ("aggression", "aggression")):
        wanted = conditions.get(field)
        if wanted and str(tendency.get(column) or "").lower() not in {str(value).lower() for value in wanted}:
            return False
    return True


def _suggestion(
    rule: dict[str, Any],
    tendency: dict[str, Any],
    source: str,
    labels: dict[str, Any],
) -> dict[str, Any]:
    evidence = tendency["evidence"]
    values = {
        "team": labels.get("team", "The opponent"),
        "weapon": labels.get("weapon", "Operator"),
        "ability": tendency.get("ability") or "utility",
        "agent": tendency.get("agent") or "an agent",
        "callout": tendency.get("callout") or "an unlabeled area",
        "map": tendency.get("map") or "this map",
        "pct": f"{evidence['pct']:.0f}",
        "rounds": evidence["rounds"],
        "total_rounds": evidence["total_rounds"],
    }
    return {
        "tendency_id": tendency["id"],
        "rule_id": rule["id"],
        "source": source,
        "title": str(rule.get("title", rule["id"])),
        "detail": " ".join(str(rule.get("detail", "")).format(**values).split()),
        "trigger": tendency.get("text", ""),
        "callout": tendency.get("callout"),
        "map": tendency.get("map"),
        "evidence": evidence,
    }


def suggestions_for(
    tendencies: list[dict[str, Any]],
    source: str,
    labels: dict[str, Any] | None = None,
    *,
    rules: tuple[dict[str, Any], ...] | None = None,
    min_pct: float = ANTISTRAT_MIN_PCT,
    min_rounds: int = ANTISTRAT_MIN_ROUNDS,
) -> list[dict[str, Any]]:
    """Return rule-backed counters for every tendency that passes the evidence thresholds."""
    results = []
    for tendency in tendencies:
        evidence = tendency.get("evidence") or {}
        if evidence.get("pct", 0.0) < min_pct or evidence.get("rounds", 0) < min_rounds:
            continue
        for rule in rules if rules is not None else load_rules():
            if _matches(rule, tendency, source):
                results.append(_suggestion(rule, tendency, source, labels or {}))
    results.sort(key=lambda item: (-item["evidence"]["pct"], -item["evidence"]["rounds"], item["rule_id"]))
    return results


def team_label(connection: Any, filters: ScoutFilter) -> str:
    if not table_exists(connection, "rounds"):
        return filters.team
    where, parameters = round_conditions(filters, include_weapon=False)
    rows = fetch_dicts(
        connection,
        f"SELECT DISTINCT r.team_name FROM rounds r WHERE {where} AND r.team_name IS NOT NULL LIMIT 1",
        parameters,
    )
    return str(rows[0]["team_name"]) if rows else filters.team


def antistrat_report(connection: Any, filters: ScoutFilter) -> dict[str, Any]:
    utility = utility_heatmap(connection, filters)
    operator = operator_profile(connection, OperatorFilter(**{
        **filters.model_dump(), "weapon": filters.weapon if filters.weapon in ("Operator", "Odin") else "Operator",
    }))
    labels = {"team": team_label(connection, filters), "weapon": operator["weapon"]}
    return {
        "thresholds": {"min_pct": ANTISTRAT_MIN_PCT, "min_rounds": ANTISTRAT_MIN_ROUNDS},
        "suggestions": (
            suggestions_for(utility["tendencies"], "utility", labels)
            + suggestions_for(operator["setup_tendencies"], "operator", labels)
        ),
    }
