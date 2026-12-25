from __future__ import annotations

from fastapi.testclient import TestClient

from valscout.analytics.antistrat import load_rules, suggestions_for
from valscout.api.app import app
from valscout.api.dependencies import get_db


def _tendency(pct: float, rounds: int, **overrides) -> dict:
    tendency = {
        "id": "t1", "text": "Opponent uses trapwire at B Main", "callout": "B Main",
        "map": "Ascent", "ability": "trapwire", "agent": "Cypher", "category": "placeable",
        "evidence": {"rounds": rounds, "total_rounds": 20, "matches": 2, "pct": pct, "confidence": "medium"},
    }
    return {**tendency, **overrides}


def test_rules_file_loads_with_identifiers_and_details() -> None:
    rules = load_rules()

    assert {rule["id"] for rule in rules} >= {"placeable-hotspot", "aggressive-operator-angle"}
    assert all(rule.get("detail") for rule in rules)


def test_strong_tendency_triggers_a_counter_with_its_evidence() -> None:
    suggestions = suggestions_for([_tendency(60.0, 12)], "utility", {"team": "Opponent A"})

    assert len(suggestions) == 1
    suggestion = suggestions[0]
    assert suggestion["rule_id"] == "placeable-hotspot"
    assert suggestion["tendency_id"] == "t1"
    assert "B Main" in suggestion["detail"]
    assert "60% of rounds (12/20)" in suggestion["detail"]
    assert suggestion["evidence"]["rounds"] == 12


def test_weak_tendencies_do_not_trigger_counters() -> None:
    assert suggestions_for([_tendency(30.0, 12)], "utility") == []
    assert suggestions_for([_tendency(60.0, 4)], "utility") == []


def test_rules_only_apply_to_their_own_source_and_category() -> None:
    assert suggestions_for([_tendency(60.0, 12)], "operator") == []
    assert suggestions_for([_tendency(60.0, 12, category="other")], "utility") == []


def test_aggressive_operator_setup_triggers_the_operator_rule() -> None:
    setup = _tendency(60.0, 12, category=None, aggression="aggressive", callout="A Long")

    suggestions = suggestions_for([setup], "operator", {"team": "Team C", "weapon": "Operator"})

    assert [row["rule_id"] for row in suggestions] == ["aggressive-operator-angle"]
    assert "aggressive Operator angle at A Long" in suggestions[0]["detail"]


def test_antistrat_endpoint_returns_thresholds_and_suggestions(scout_connection) -> None:
    app.dependency_overrides[get_db] = lambda: scout_connection
    try:
        with TestClient(app) as client:
            response = client.post("/api/antistrat", json={"team": "t1", "map": "Ascent"})
    finally:
        app.dependency_overrides.pop(get_db)

    assert response.status_code == 200
    payload = response.json()
    assert payload["thresholds"] == {"min_pct": 40.0, "min_rounds": 8}
    assert isinstance(payload["suggestions"], list)
