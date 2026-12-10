from typing import Any

import pytest

from helmuth.config import get_settings

from ..replay.conftest import POSTGRES_STATEMENT


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT payload, decision_id FROM events WHERE type = :t ORDER BY seq", t=event_type
    )


def test_T10_una_contraddizione_con_coseno_sotto_soglia_produce_la_transizione(
    stack, pg, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("NEW_DECISION_THRESHOLD", "0.99")
    assert get_settings().new_decision_threshold == 0.99
    stack.activate()
    stack.jira.add_issue(
        "HELM-1",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )

    stack.run_refresh()

    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    assert proposed[0]["payload"]["from_state"] == "confirmed"
    assert proposed[0]["payload"]["to_state"] == "superseded"
    created = [
        row
        for row in _events(pg, "decision_created")
        if row["payload"]["decision"]["origin"] == "emerged"
    ]
    assert created == []
    assert stack.postgres()["statement"] == POSTGRES_STATEMENT
