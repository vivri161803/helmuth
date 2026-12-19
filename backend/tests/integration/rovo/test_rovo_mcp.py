import time
from pathlib import Path
from typing import Any

import pytest
import yaml

from ..replay.conftest import POSTGRES_STATEMENT, Stack

ACTIONS = (
    "get_drift_summary",
    "get_decision_history",
    "check_against_spec",
    "list_pending_transitions",
)
MANIFEST = Path(__file__).resolve().parents[4] / "forge-app" / "manifest.yml"
MONGO_QUESTION = "we want to move to MongoDB, does it conflict with the spec?"
SINCE = "2020-01-01"
TIME_LIMIT_SECONDS = 20.0


def _context(action: str) -> dict[str, Any]:
    return {"cloudId": "cloud-id-1", "moduleKey": f"helmuth-{action.replace('_', '-')}"}


def _call(stack: Stack, action: str, **inputs: Any) -> Any:
    return stack.client.post(
        f"/rovo/{action}",
        json={**inputs, "context": _context(action)},
        headers=stack.system_headers,
    )


def _objects(items: Any) -> list[dict[str, Any]]:
    if isinstance(items, dict):
        found: list[dict[str, Any]] = []
        for value in items.values():
            found.extend(_objects(value))
        return found
    return [item for item in items if isinstance(item, dict)]


def _challenge_postgres(stack: Stack) -> None:
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")


def _drifted(stack: Stack) -> None:
    stack.activate()
    _challenge_postgres(stack)
    assert stack.run_refresh()["status"] == "done"


def _snapshot(pg: Any) -> dict[str, Any]:
    return {
        "events": pg.rows("SELECT id, seq, type FROM events ORDER BY seq"),
        "decisions": pg.rows(
            "SELECT id, state, open_transition_id, tile_id FROM decisions ORDER BY id"
        ),
        "examples": pg.count("labeled_examples"),
    }


def _manifest() -> dict[str, Any]:
    return yaml.safe_load(MANIFEST.read_text())


def _rovo_actions() -> list[dict[str, Any]]:
    return _manifest()["modules"]["action"]


def test_T15_A1_check_against_spec_quotes_decision_section_and_link(stack):
    stack.activate()
    postgres = stack.postgres()

    response = _call(stack, "check_against_spec", text=MONGO_QUESTION)

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) >= {"summary", "items"}
    assert isinstance(body["summary"], str) and body["summary"]
    assert POSTGRES_STATEMENT in body["summary"]
    matches = [m for m in _objects(body["items"]) if m.get("decision_id") == postgres["id"]]
    assert len(matches) == 1
    match = matches[0]
    assert match["statement"] == POSTGRES_STATEMENT
    assert match["relation"] == "challenges"
    assert "Data" in str(match["section"])
    assert match["quote"]
    assert match["board_url"].endswith(f"?decision={postgres['id']}")
    assert "/jira/software/projects/HELM/apps/" in match["board_url"]


def test_T15_A1_check_against_spec_text_consistent_with_spec_reports_no_contradiction(stack):
    stack.activate()

    response = _call(stack, "check_against_spec", text="We keep using PostgreSQL as the database")

    assert response.status_code == 200, response.text
    relations = {m.get("relation") for m in _objects(response.json()["items"])}
    assert "challenges" not in relations


def test_T15_A1_check_against_spec_without_text_returns_422(stack):
    stack.activate()

    response = stack.client.post(
        "/rovo/check_against_spec",
        json={"context": _context("check_against_spec")},
        headers=stack.system_headers,
    )

    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


@pytest.mark.parametrize("action", ACTIONS)
def test_T15_A1_without_valid_fit_returns_401(stack, action):
    stack.activate()

    response = stack.client.post(
        f"/rovo/{action}",
        json={"text": "x", "since": SINCE, "context": _context(action)},
        headers={"authorization": "Bearer not-a-fit"},
    )

    assert response.status_code == 401
    assert response.json()["error"] == "invalid_fit"


def test_T15_A1_without_board_returns_404_no_board(client, headers_a):
    response = client.post(
        "/rovo/list_pending_transitions",
        json={"context": _context("list_pending_transitions")},
        headers=headers_a,
    )

    assert response.status_code == 404
    assert response.json()["error"] == "no_board"


def test_T15_A2_get_drift_summary_lists_drift_per_tile_and_changes(stack):
    _drifted(stack)
    postgres = stack.postgres()

    response = _call(stack, "get_drift_summary", since=SINCE)

    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["summary"], str) and body["summary"]
    objects = _objects(body["items"])
    tiles = [o for o in objects if "drift_count" in o]
    assert [t for t in tiles if t["tile_id"] == postgres["tile_id"] and t["drift_count"] >= 1]
    changes = [o for o in objects if o.get("decision_id") == postgres["id"]]
    assert changes
    change = changes[0]
    assert change["statement"] == POSTGRES_STATEMENT
    assert change["state"]
    assert change["occurred_at"]
    assert change["board_url"].endswith(f"?decision={postgres['id']}")


def test_T15_A2_get_drift_summary_after_future_date_lists_no_changes(stack):
    _drifted(stack)
    postgres = stack.postgres()

    response = _call(stack, "get_drift_summary", since="2999-01-01")

    assert response.status_code == 200, response.text
    assert [
        o for o in _objects(response.json()["items"]) if o.get("decision_id") == postgres["id"]
    ] == []


def test_T15_A2_get_decision_history_has_facts_and_evidence(stack):
    _drifted(stack)
    postgres = stack.postgres()

    response = _call(stack, "get_decision_history", decision_id=postgres["id"])

    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["summary"], str) and body["summary"]
    objects = _objects(body["items"])
    facts = [o for o in objects if "seq" in o and "type" in o]
    assert facts
    assert all(isinstance(f["summary"], str) and f["summary"] for f in facts)
    assert any(f["evidence"] for f in facts)


def test_T15_A2_list_pending_transitions_lists_transition_with_link(stack):
    _drifted(stack)
    postgres = stack.postgres()

    response = _call(stack, "list_pending_transitions")

    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body["summary"], str) and body["summary"]
    pending = [o for o in _objects(body["items"]) if o.get("decision_id") == postgres["id"]]
    assert len(pending) == 1
    assert pending[0]["transition_id"]
    assert pending[0]["board_url"].endswith(f"?decision={postgres['id']}")


@pytest.mark.parametrize("action", ACTIONS)
def test_T15_A3_no_action_writes_facts_or_confirms_transitions(stack, pg, action):
    _drifted(stack)
    postgres = stack.postgres()
    inputs = {
        "get_drift_summary": {"since": SINCE},
        "get_decision_history": {"decision_id": postgres["id"]},
        "check_against_spec": {"text": MONGO_QUESTION},
        "list_pending_transitions": {},
    }[action]
    before = _snapshot(pg)
    writes_before = len(stack.jira.requests)

    response = _call(stack, action, **inputs)

    assert response.status_code == 200, response.text
    assert _snapshot(pg) == before
    assert before["decisions"] == _snapshot(pg)["decisions"]
    assert pg.count("realign_previews") == 0
    assert all(r.method == "GET" for r in stack.jira.requests[writes_before:])


def test_T15_A3_actions_do_not_change_number_of_provisional_transitions(stack):
    _drifted(stack)
    before = stack.client.get("/api/transitions/pending", headers=stack.headers).json()["items"]
    assert len(before) == 1

    for action, inputs in (
        ("get_drift_summary", {"since": SINCE}),
        ("check_against_spec", {"text": MONGO_QUESTION}),
        ("list_pending_transitions", {}),
    ):
        assert _call(stack, action, **inputs).status_code == 200

    after = stack.client.get("/api/transitions/pending", headers=stack.headers).json()["items"]
    assert after == before


def test_T15_A4_slow_model_returns_502_upstream_error_within_time_limit(stack):
    stack.activate()
    stack.models.delay_seconds = 60.0

    started = time.monotonic()
    response = _call(stack, "check_against_spec", text=MONGO_QUESTION)
    elapsed = time.monotonic() - started

    assert response.status_code == 502, response.text
    body = response.json()
    assert body["error"] == "upstream_error"
    assert set(body) == {"error", "message", "detail"}
    assert elapsed < TIME_LIMIT_SECONDS


def test_T15_A4_spending_cap_reached_returns_429_without_calling_models(stack, pg):
    stack.activate()
    tenant_id = pg.rows("SELECT id FROM tenants")[0]["id"]
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) "
        "VALUES (:t, (now() at time zone 'utc')::date, 100) RETURNING id",
        t=tenant_id,
    )
    stack.models.reset()

    response = _call(stack, "check_against_spec", text=MONGO_QUESTION)

    assert response.status_code == 429, response.text
    body = response.json()
    assert body["error"] == "budget_exceeded"
    assert set(body) == {"error", "message", "detail"}
    assert stack.models.judge_calls == []


def test_T15_A1_manifest_has_four_read_only_rovo_action_modules():
    actions = _rovo_actions()

    assert len(actions) == 4
    assert {a["actionVerb"] for a in actions} == {"GET"}
    assert all(str(a["description"]).strip() for a in actions)
    assert {a["endpoint"] for a in actions} == {f"helmuth-rovo-{n}" for n in ACTIONS}


def test_T15_A1_manifest_rovo_endpoints_point_to_backend_routes():
    endpoints = {e["key"]: e for e in _manifest()["modules"]["endpoint"]}

    for name in ACTIONS:
        endpoint = endpoints[f"helmuth-rovo-{name}"]
        assert endpoint["remote"] == "helmuth-backend"
        assert endpoint["route"]["path"] == f"/rovo/{name}"
        assert endpoint["auth"]["appSystemToken"]["enabled"] is True
    assert "route" not in endpoints["helmuth-api"]


def test_T15_A1_manifest_action_inputs_match_the_design():
    by_endpoint = {a["endpoint"]: a for a in _rovo_actions()}

    def names(action: str) -> set[str]:
        return set((by_endpoint[f"helmuth-rovo-{action}"].get("inputs") or {}).keys())

    assert names("get_drift_summary") == {"since"}
    assert names("get_decision_history") == {"decision_id"}
    assert names("check_against_spec") == {"text"}
    assert names("list_pending_transitions") == set()


def test_T15_A1_manifest_has_helmuth_agent_with_four_actions():
    manifest = _manifest()
    agents = manifest["modules"]["rovo:agent"]
    action_keys = {a["endpoint"]: a["key"] for a in _rovo_actions()}

    assert len(agents) == 1
    agent = agents[0]
    assert "Helmuth" in agent["name"]
    assert set(agent["actions"]) == set(action_keys.values())
    for key in action_keys.values():
        assert key in agent["prompt"]
