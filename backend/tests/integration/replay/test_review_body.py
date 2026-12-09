from typing import Any

from .conftest import MONGO_REPLACEMENT, POSTGRES_STATEMENT, Stack


def _challenged(stack: Stack) -> dict[str, Any]:
    stack.activate()
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    return items[0]


def _superseded(stack: Stack) -> dict[str, Any]:
    stack.activate()
    stack.jira.add_issue(
        "HELM-2",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )
    stack.run_refresh()
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    return items[0]


def _review(stack: Stack, transition_id: str, body: dict[str, Any]) -> Any:
    return stack.client.post(
        f"/api/transitions/{transition_id}/review", json=body, headers=stack.headers
    )


def test_T8_correzione_senza_tile_id_risponde_422_e_non_sposta_la_pedina(stack, pg):
    item = _challenged(stack)
    original_tile = stack.postgres()["tile_id"]
    before_events = pg.count("events")

    response = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": item["last_seq"],
            "state": "confirmed",
            "statement": POSTGRES_STATEMENT,
        },
    )

    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert any("tile_id" in entry.get("loc", []) for entry in body["detail"])
    assert pg.count("events") == before_events
    assert pg.count("labeled_examples") == 0
    assert stack.postgres()["tile_id"] == original_tile


def test_T8_correzione_senza_state_o_statement_risponde_422(stack, pg):
    item = _challenged(stack)
    tile_id = stack.postgres()["tile_id"]

    missing_state = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": item["last_seq"],
            "statement": POSTGRES_STATEMENT,
            "tile_id": tile_id,
        },
    )
    assert missing_state.status_code == 422
    assert missing_state.json()["error"] == "validation_error"
    assert any("state" in entry.get("loc", []) for entry in missing_state.json()["detail"])

    missing_statement = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": item["last_seq"],
            "state": "confirmed",
            "tile_id": tile_id,
        },
    )
    assert missing_statement.status_code == 422
    assert missing_statement.json()["error"] == "validation_error"
    assert any("statement" in entry.get("loc", []) for entry in missing_statement.json()["detail"])
    assert pg.count("labeled_examples") == 0


def test_T8_correzione_con_tile_id_null_sposta_in_altro(stack, pg):
    item = _challenged(stack)

    response = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": item["last_seq"],
            "state": "confirmed",
            "statement": POSTGRES_STATEMENT,
            "tile_id": None,
        },
    )

    assert response.status_code == 200, response.text
    decision = stack.postgres()
    assert decision["tile_id"] is None
    assert decision["slot"] is None
    assert pg.count("labeled_examples") == 2


def test_T8_nuova_revisione_dopo_conferma_usa_last_seq_da_409(stack, pg):
    item = _superseded(stack)
    original_tile = stack.postgres()["tile_id"]

    confirmed = _review(
        stack,
        item["transition_id"],
        {"outcome": "confirmed", "expected_seq": item["last_seq"]},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert [d["statement"] for d in stack.board()["decisions"]] == [MONGO_REPLACEMENT]

    stale = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": item["last_seq"],
            "state": "confirmed",
            "statement": POSTGRES_STATEMENT,
            "tile_id": original_tile,
        },
    )
    assert stale.status_code == 409
    stale_body = stale.json()
    assert stale_body["error"] == "stale_seq"
    updated_seq = stale_body["detail"]["last_seq"]
    assert updated_seq > item["last_seq"]

    reverted = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": updated_seq,
            "state": "confirmed",
            "statement": POSTGRES_STATEMENT,
            "tile_id": original_tile,
        },
    )
    assert reverted.status_code == 200, reverted.text
    decision = stack.postgres()
    assert decision["state"] == "confirmed"
    assert decision["statement"] == POSTGRES_STATEMENT
    assert decision["open_transition_id"] is None
    reviewed = pg.rows("SELECT seq FROM events WHERE type = 'transition_reviewed' ORDER BY seq")
    assert len(reviewed) == 2
    assert reviewed[0]["seq"] == updated_seq


def test_T8_nuova_revisione_dopo_conferma_usa_seq_dalla_cronologia(stack):
    item = _challenged(stack)
    tile_id = stack.postgres()["tile_id"]

    assert (
        _review(
            stack,
            item["transition_id"],
            {"outcome": "confirmed", "expected_seq": item["last_seq"]},
        ).status_code
        == 200
    )

    history = stack.client.get(
        f"/api/decisions/{item['decision_id']}/history", headers=stack.headers
    )
    assert history.status_code == 200, history.text
    last_fact = history.json()["facts"][-1]
    assert last_fact["type"] == "transition_reviewed"

    corrected = _review(
        stack,
        item["transition_id"],
        {
            "outcome": "corrected",
            "expected_seq": last_fact["seq"],
            "state": "confirmed",
            "statement": POSTGRES_STATEMENT,
            "tile_id": tile_id,
        },
    )
    assert corrected.status_code == 200, corrected.text
    assert stack.postgres()["state"] == "confirmed"
