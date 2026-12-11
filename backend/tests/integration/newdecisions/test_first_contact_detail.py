import datetime as dt
import json
from typing import Any

from ..replay.conftest import Stack
from .conftest import moment
from .test_new_decisions import (
    COMMIT_SHA,
    REDIS_ISSUE,
    _add_redis,
    _bitbucket_row,
    _board_row,
    _challenge_postgres,
    _history,
    _link,
    _parse,
    _redis_decision,
)


def _bitbucket_payload_row(
    pg: Any, kind: str, external_id: str, occurred_at: dt.datetime, payload: dict[str, Any]
) -> None:
    board = _board_row(pg)
    pg.rows(
        "INSERT INTO raw_events (tenant_id, board_id, source, external_id, version, kind, "
        "occurred_at, payload, processed_at) VALUES (:t, :b, 'bitbucket', :e, '1', :k, :o, "
        "CAST(:p AS jsonb), now()) RETURNING id",
        t=board["tenant_id"],
        b=board["id"],
        e=external_id,
        k=kind,
        o=occurred_at,
        p=json.dumps(payload),
    )


def _set_time_zero(pg: Any, value: dt.datetime | None) -> None:
    pg.rows("UPDATE boards SET time_zero = :v RETURNING id", v=value)


def _first_contact_history(stack: Stack) -> Any:
    response = _history(stack, stack.postgres()["id"])
    assert response.status_code == 200, response.text
    return response.json()["first_contact"]


def test_T25_A3_la_storia_porta_il_primo_contatto_con_pr_titolo_giorni_e_issue(stack, pg):
    stack.activate()
    _set_time_zero(pg, moment(2025, 3, 7))
    _challenge_postgres(stack)
    _link(pg, "jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr")
    _bitbucket_payload_row(
        pg,
        "pull_request",
        "7",
        moment(2025, 3, 10),
        {"title": "Switch the cache layer", "links": {"html": {"href": "https://bb.test/pr/7"}}},
    )

    assert stack.run_refresh()["status"] == "done"

    first = _first_contact_history(stack)
    assert _parse(first["date"]) == moment(2025, 3, 10)
    assert first["days_after_spec"] == 3
    assert first["born_in_work"] is False
    assert first["kind"] == "pull_request"
    assert first["ref"] == "PR #7"
    assert first["title"] == "Switch the cache layer"
    assert first["url"] == "https://bb.test/pr/7"
    assert first["issue"]["key"] == "HELM-1"
    assert "url" in first["issue"]
    assert first["issue_link"] == "classifier"


def test_T25_A3_per_un_commit_il_riferimento_e_l_hash_corto_e_il_titolo_la_prima_riga(stack, pg):
    stack.activate()
    _set_time_zero(pg, moment(2025, 2, 1))
    _challenge_postgres(stack)
    _link(pg, "jira:issue:HELM-1", f"bitbucket:commit:{COMMIT_SHA}abcdef", "issue_commit")
    _bitbucket_payload_row(
        pg,
        "commit",
        f"{COMMIT_SHA}abcdef",
        moment(2025, 2, 1),
        {"message": "Add cache\n\nLonger body"},
    )

    assert stack.run_refresh()["status"] == "done"

    first = _first_contact_history(stack)
    assert first["kind"] == "commit"
    assert first["ref"] == COMMIT_SHA
    assert first["title"] == "Add cache"
    assert first["url"] is None
    assert first["days_after_spec"] == 0


def test_T25_A3_senza_time_zero_i_giorni_dopo_la_spec_sono_nulli(stack, pg):
    stack.activate()
    _challenge_postgres(stack)
    _link(pg, "jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr")
    _bitbucket_row(pg, "pull_request", "7", moment(2025, 3, 10))
    stack.run_refresh()
    _set_time_zero(pg, None)

    first = _first_contact_history(stack)

    assert first["days_after_spec"] is None
    assert first["title"] is None


def test_T25_A3_senza_fatto_di_primo_contatto_il_campo_e_nullo(stack, pg):
    stack.activate()
    _challenge_postgres(stack)
    assert stack.run_refresh()["status"] == "done"

    assert _first_contact_history(stack) is None


def test_T25_A3_una_decisione_emerged_risulta_nata_nel_lavoro(stack, pg):
    stack.activate()
    _add_redis(stack)
    _link(pg, f"jira:issue:{REDIS_ISSUE}", "bitbucket:pr:8", "issue_pr")
    _bitbucket_row(pg, "pull_request", "8", moment(2025, 4, 1))

    stack.run_refresh()

    facts = pg.rows("SELECT decision_id FROM events WHERE type = 'first_contact'")
    assert [str(f["decision_id"]) for f in facts] == [_redis_decision(stack)["id"]]
    response = _history(stack, _redis_decision(stack)["id"])
    assert response.status_code == 200, response.text
    first = response.json()["first_contact"]
    assert first["born_in_work"] is True
    assert first["issue"]["key"] == REDIS_ISSUE
