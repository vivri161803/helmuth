import datetime as dt
from typing import Any

from ..replay.conftest import POSTGRES_STATEMENT, Stack
from .conftest import REDIS_STATEMENT, REJECTED_MARKER, moment

REDIS_ISSUE = "HELM-2"
REDIS_DESCRIPTION = "We introduce Redis as the cache for sessions."
COMMIT_SHA = "c0ffee1"


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, actor, decision_id, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _redis_created(pg: Any) -> list[dict[str, Any]]:
    return [
        event
        for event in _events(pg, "decision_created")
        if event["payload"]["decision"]["statement"] == REDIS_STATEMENT
    ]


def _add_redis(stack: Stack, description: str = REDIS_DESCRIPTION, **fields: Any) -> None:
    stack.jira.add_issue(
        REDIS_ISSUE,
        "Add Redis cache",
        description,
        status="Done",
        resolution="Done",
        **fields,
    )


def _redis_decision(stack: Stack) -> dict[str, Any]:
    found = [d for d in stack.board()["decisions"] if d["statement"] == REDIS_STATEMENT]
    assert len(found) == 1
    return found[0]


def _pending(stack: Stack) -> list[dict[str, Any]]:
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _tile_id(stack: Stack, title: str) -> str:
    return next(str(t["id"]) for t in stack.board()["tiles"] if t["title"] == title)


def _history(stack: Stack, decision_id: str) -> Any:
    return stack.client.get(f"/api/decisions/{decision_id}/history", headers=stack.headers)


def _board_row(pg: Any) -> dict[str, Any]:
    return pg.rows("SELECT id, tenant_id FROM boards")[0]


def _link(pg: Any, from_ref: str, to_ref: str, relation: str) -> None:
    board = _board_row(pg)
    pg.rows(
        "INSERT INTO link_map (tenant_id, board_id, from_ref, to_ref, relation, source, "
        "observed_at) VALUES (:t, :b, :f, :o, :r, 'payload', now()) RETURNING id",
        t=board["tenant_id"],
        b=board["id"],
        f=from_ref,
        o=to_ref,
        r=relation,
    )


def _bitbucket_row(pg: Any, kind: str, external_id: str, occurred_at: dt.datetime) -> None:
    board = _board_row(pg)
    pg.rows(
        "INSERT INTO raw_events (tenant_id, board_id, source, external_id, version, kind, "
        "occurred_at, payload, processed_at) VALUES (:t, :b, 'bitbucket', :e, '1', :k, :o, "
        "CAST('{}' AS jsonb), now()) RETURNING id",
        t=board["tenant_id"],
        b=board["id"],
        e=external_id,
        k=kind,
        o=occurred_at,
    )


def _challenge_postgres(stack: Stack) -> None:
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")


def _history_first_contact(stack: Stack) -> Any:
    response = _history(stack, stack.postgres()["id"])
    assert response.status_code == 200, response.text
    return response.json()["decision"]["first_contact_at"]


def _parse(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_T10_A1_issue_done_che_introduce_redis_crea_una_decisione_emerged_nuova(stack, pg):
    stack.activate()
    before = len(_events(pg, "decision_created"))

    _add_redis(stack)

    assert stack.run_refresh()["status"] == "done"

    created = _redis_created(pg)
    assert len(created) == 1
    decision = created[0]["payload"]["decision"]
    assert decision["origin"] == "emerged"
    assert decision["state"] == "new"
    assert len(_events(pg, "decision_created")) == before + 1
    shown = _redis_decision(stack)
    assert shown["origin"] == "emerged"
    assert shown["state"] == "new"
    assert shown["id"] == str(created[0]["decision_id"])


def test_T10_A1_la_pedina_nuova_sta_nella_tile_assegnata_da_tile_assign(stack):
    stack.activate()
    _add_redis(stack)

    stack.run_refresh()

    assert _redis_decision(stack)["tile_id"] == _tile_id(stack, "Non-functional")


def test_T10_A1_la_creazione_e_seguita_da_transition_proposed_da_null_a_new(stack, pg):
    stack.activate()
    _add_redis(stack)

    stack.run_refresh()

    created = _redis_created(pg)[0]
    proposed = [
        event
        for event in _events(pg, "transition_proposed")
        if str(event["decision_id"]) == str(created["decision_id"])
    ]
    assert len(proposed) == 1
    assert proposed[0]["seq"] > created["seq"]
    assert proposed[0]["payload"].get("from_state") is None
    assert proposed[0]["payload"]["to_state"] == "new"
    assert str(proposed[0]["id"]) == _redis_decision(stack)["open_transition_id"]


def test_T10_A1_il_contatore_da_confermare_aumenta_di_uno(stack):
    stack.activate()
    assert stack.board()["pending_count"] == 0
    _add_redis(stack)

    stack.run_refresh()

    assert stack.board()["pending_count"] == 1
    items = _pending(stack)
    assert len(items) == 1
    assert items[0]["from_state"] is None
    assert items[0]["to_state"] == "new"
    assert items[0]["decision_id"] == _redis_decision(stack)["id"]


def test_T10_A1_il_giudice_riceve_la_domanda_di_conferma_con_la_regola_won_t_do(stack):
    stack.activate()
    _add_redis(stack)

    stack.run_refresh()

    assert len(stack.models.confirm_prompts) == 1
    assert "Won't Do" in stack.models.confirm_prompts[0]


def test_T10_A2_la_stessa_idea_solo_in_un_commento_non_crea_decisioni_nuove(stack, pg):
    stack.activate()
    before = len(_events(pg, "decision_created"))
    stack.jira.add_issue(REDIS_ISSUE, "Cache idea")
    stack.jira.comment(REDIS_ISSUE, REDIS_DESCRIPTION)

    assert stack.run_refresh()["status"] == "done"

    assert _redis_created(pg) == []
    assert len(_events(pg, "decision_created")) == before
    assert [d["statement"] for d in stack.board()["decisions"]] == [POSTGRES_STATEMENT]
    assert stack.board()["pending_count"] == 0


def test_T10_A2_la_stessa_idea_in_una_issue_non_chiusa_non_crea_decisioni_nuove(stack, pg):
    stack.activate()
    stack.jira.add_issue(REDIS_ISSUE, "Add Redis cache", REDIS_DESCRIPTION)

    assert stack.run_refresh()["status"] == "done"

    assert _redis_created(pg) == []
    assert stack.board()["pending_count"] == 0


def test_T10_A2_issue_chiusa_won_t_do_non_crea_decisioni_nuove(stack, pg):
    stack.activate()
    stack.jira.add_issue(
        REDIS_ISSUE,
        "Add Redis cache",
        f"{REDIS_DESCRIPTION} {REJECTED_MARKER}.",
        status="Done",
        resolution="Won't Do",
    )
    stack.jira.issues[REDIS_ISSUE].labels.append("wont-do")

    assert stack.run_refresh()["status"] == "done"

    assert _redis_created(pg) == []
    assert [d["statement"] for d in stack.board()["decisions"]] == [POSTGRES_STATEMENT]
    assert stack.board()["pending_count"] == 0
    assert stack.models.confirm_prompts
    assert all("Won't Do" in prompt for prompt in stack.models.confirm_prompts)


def test_T10_A3_un_cambiamento_che_contraddice_postgres_produce_solo_la_transizione(stack, pg):
    stack.activate()
    before = len(_events(pg, "decision_created"))
    stack.jira.add_issue(
        "HELM-3",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )

    assert stack.run_refresh()["status"] == "done"

    assert len(_events(pg, "decision_created")) == before
    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    assert str(proposed[0]["decision_id"]) == stack.postgres()["id"]
    assert proposed[0]["payload"]["from_state"] == "confirmed"
    assert proposed[0]["payload"]["to_state"] == "superseded"
    assert stack.board()["pending_count"] == 1
    assert len(stack.board()["decisions"]) == 1


def test_T10_A3_il_giudice_non_viene_interpellato_per_una_decisione_con_verdetto_non_neutrale(
    stack,
):
    stack.activate()
    stack.jira.add_issue(
        "HELM-3",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )

    stack.run_refresh()

    assert stack.models.confirm_prompts == []


def test_T10_A4_la_data_del_primo_contatto_e_la_piu_vecchia_tra_pr_e_commit(stack, pg):
    stack.activate()
    assert stack.postgres()["first_contact_at"] is None
    _challenge_postgres(stack)
    _link(pg, "jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr")
    _link(pg, "jira:issue:HELM-1", f"bitbucket:commit:{COMMIT_SHA}", "issue_commit")
    _link(pg, "jira:issue:HELM-9", "bitbucket:pr:99", "issue_pr")
    _bitbucket_row(pg, "pull_request", "7", moment(2025, 3, 10))
    _bitbucket_row(pg, "commit", COMMIT_SHA, moment(2025, 2, 1))
    _bitbucket_row(pg, "pull_request", "99", moment(2024, 1, 1))

    assert stack.run_refresh()["status"] == "done"

    first = _history_first_contact(stack)
    assert first is not None
    assert _parse(first) == moment(2025, 2, 1)
    assert _parse(stack.postgres()["first_contact_at"]) == moment(2025, 2, 1)


def test_T10_A4_il_primo_contatto_e_un_fatto_con_la_data(stack, pg):
    stack.activate()
    _challenge_postgres(stack)
    _link(pg, "jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr")
    _bitbucket_row(pg, "pull_request", "7", moment(2025, 3, 10))

    stack.run_refresh()

    facts = _events(pg, "first_contact")
    assert len(facts) == 1
    assert str(facts[0]["decision_id"]) == stack.postgres()["id"]
    assert _parse(facts[0]["payload"]["date"]) == moment(2025, 3, 10)


def test_T10_A4_senza_pr_o_commit_collegati_il_primo_contatto_resta_vuoto(stack, pg):
    stack.activate()
    _challenge_postgres(stack)
    _link(pg, "jira:issue:HELM-9", "bitbucket:pr:99", "issue_pr")
    _bitbucket_row(pg, "pull_request", "99", moment(2024, 1, 1))

    assert stack.run_refresh()["status"] == "done"

    assert _history_first_contact(stack) is None
    assert _events(pg, "first_contact") == []


def _emerged_pending(stack: Stack) -> dict[str, Any]:
    stack.activate()
    _add_redis(stack)
    stack.run_refresh()
    items = _pending(stack)
    assert len(items) == 1
    return items[0]


def _dismiss(stack: Stack, item: dict[str, Any]) -> Any:
    decision = _redis_decision(stack)
    return stack.client.post(
        f"/api/transitions/{item['transition_id']}/review",
        json={
            "outcome": "corrected",
            "expected_seq": item["last_seq"],
            "state": None,
            "statement": REDIS_STATEMENT,
            "tile_id": decision["tile_id"],
        },
        headers=stack.headers,
    )


def test_T10_A5_la_correzione_senza_stato_toglie_la_pedina_dalla_board(stack, pg):
    item = _emerged_pending(stack)
    decision_id = _redis_decision(stack)["id"]

    response = _dismiss(stack, item)

    assert response.status_code == 200, response.text
    assert [d["statement"] for d in stack.board()["decisions"]] == [POSTGRES_STATEMENT]
    assert stack.board()["pending_count"] == 0
    rows = pg.rows("SELECT dismissed_at FROM decisions WHERE id = :i", i=decision_id)
    assert rows[0]["dismissed_at"] is not None
    reviewed = _events(pg, "transition_reviewed")
    assert len(reviewed) == 1
    assert reviewed[0]["payload"]["outcome"] == "corrected"
    assert reviewed[0]["payload"]["corrected_state"] is None


def test_T10_A5_la_pedina_rimossa_resta_nella_cronologia(stack):
    item = _emerged_pending(stack)
    decision_id = _redis_decision(stack)["id"]
    assert _dismiss(stack, item).status_code == 200

    response = _history(stack, decision_id)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["decision"]["statement"] == REDIS_STATEMENT
    types = [fact["type"] for fact in body["facts"]]
    assert "decision_created" in types
    assert "transition_reviewed" in types
