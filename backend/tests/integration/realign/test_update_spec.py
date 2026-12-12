import re
from typing import Any

from helmuth import eventstore

from ..baseline.conftest import decision_payload
from ..replay.conftest import MONGO_REPLACEMENT, POSTGRES_QUOTE
from .conftest import (
    COCKROACH_STATEMENT,
    EDITED_BODY,
    EDITED_INTRO,
    INTRO_BLOCK,
    NEW_TEXT,
    PAGE,
    PAGE_BODY,
    PAGE_TITLE,
    SECOND_TEXT,
    TAIL_BLOCK,
    USER_TOKEN,
)
from .test_realign import (
    _decision,
    _events,
    _execute,
    _facts,
    _in_drift,
    _preview,
    _reviewed_superseded,
)


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _row(pg: Any, decision_id: str) -> dict[str, Any]:
    rows = pg.rows(
        "SELECT state, statement, spec_statement, quote, source, accepted_at "
        "FROM decisions WHERE id = :i",
        i=decision_id,
    )
    assert len(rows) == 1
    return rows[0]


def _update_preview(stack: Any, headers: dict[str, str], item: dict[str, Any]) -> dict[str, Any]:
    response = _preview(stack, headers, "update_spec", item)
    assert response.status_code == 200, response.text
    return response.json()


def _review_pending(stack: Any) -> dict[str, Any]:
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    reviewed = stack.client.post(
        f"/api/transitions/{item['transition_id']}/review",
        json={"outcome": "confirmed", "expected_seq": item["last_seq"]},
        headers=stack.headers,
    )
    assert reviewed.status_code == 200, reviewed.text
    return item


def test_T13_A1_anteprima_mostra_il_diff_del_paragrafo_marcato_come_generato(
    page_stack, wiki, user_headers
):
    item = _reviewed_superseded(page_stack)

    response = _preview(page_stack, user_headers, "update_spec", item)

    assert response.status_code == 200, response.text
    preview = response.json()
    body = preview["body"]
    assert preview["kind"] == "update_spec"
    assert preview["suggested"] is True
    assert body["page_id"] == PAGE
    assert body["page_title"] == PAGE_TITLE
    assert body["page_version"] == 1
    assert POSTGRES_QUOTE in body["old_block"]
    assert NEW_TEXT in body["new_text"]
    assert body["model_generated"] is True
    ops = {line["op"] for line in body["diff"]}
    assert ops <= {"equal", "delete", "insert"}
    assert {"delete", "insert"} <= ops


def test_T13_A1_l_anteprima_non_scrive_su_confluence(page_stack, wiki, user_headers, pg):
    item = _reviewed_superseded(page_stack)

    _update_preview(page_stack, user_headers, item)

    assert wiki.writes == []
    assert len(wiki.pages[PAGE]) == 1
    assert _events(pg, "baseline_updated") == []
    assert _events(pg, "realignment_executed") == []


def test_T13_A1_dopo_la_conferma_la_pagina_ha_una_nuova_versione_con_il_paragrafo_aggiornato(
    page_stack, wiki, user_headers
):
    item = _reviewed_superseded(page_stack)
    preview = _update_preview(page_stack, user_headers, item)

    response = _execute(page_stack, user_headers, preview["preview_id"])

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "executed"
    assert result["external_version"] == 2
    assert PAGE in str(result["external_ref"])
    assert len(wiki.pages[PAGE]) == 2
    assert len(wiki.writes) == 1
    write = wiki.writes[0]
    assert write["authorization"] == f"Bearer {USER_TOKEN}"
    assert write["title"] == PAGE_TITLE
    assert wiki.rejected == []
    latest = wiki.latest()
    assert NEW_TEXT in latest
    assert POSTGRES_QUOTE not in latest
    assert "<h1>Data</h1>" in latest
    assert INTRO_BLOCK in latest
    assert TAIL_BLOCK in latest


def test_T13_A1_la_decisione_torna_confermata_con_testo_nella_spec_uguale_al_testo_attuale(
    page_stack, wiki, user_headers, pg
):
    item = _reviewed_superseded(page_stack)
    assert _in_drift(_decision(page_stack, item["decision_id"]))
    preview = _update_preview(page_stack, user_headers, item)

    assert _execute(page_stack, user_headers, preview["preview_id"]).status_code == 200

    after = _decision(page_stack, item["decision_id"])
    assert after["state"] == "confirmed"
    assert not _in_drift(after)
    row = _row(pg, item["decision_id"])
    assert row["state"] == "confirmed"
    assert row["statement"] == MONGO_REPLACEMENT
    assert row["spec_statement"] == row["statement"]
    assert _squash(row["quote"]) == _squash(preview["body"]["new_text"])
    assert row["source"]["kind"] == "confluence"
    assert row["source"]["version"] == 2


def test_T13_A1_registra_baseline_updated_e_realignment_executed(
    page_stack, wiki, user_headers, pg
):
    item = _reviewed_superseded(page_stack)
    preview = _update_preview(page_stack, user_headers, item)
    assert _execute(page_stack, user_headers, preview["preview_id"]).status_code == 200

    updated = _events(pg, "baseline_updated")
    executed = _events(pg, "realignment_executed")

    assert len(updated) == 1
    assert str(updated[0]["decision_id"]) == item["decision_id"]
    assert len(executed) == 1
    assert executed[0]["payload"]["kind"] == "update_spec"
    assert executed[0]["payload"]["external_version"] == 2
    assert str(executed[0]["payload"]["preview_id"]) == preview["preview_id"]
    assert executed[0]["actor"] != "system"
    assert len(_facts(page_stack, item["decision_id"], "realignment_executed")) == 1


def test_T13_A1_il_replay_successivo_non_crea_drift_da_quella_modifica(
    page_stack, wiki, page_jira, user_headers, pg
):
    item = _reviewed_superseded(page_stack)
    preview = _update_preview(page_stack, user_headers, item)
    assert _execute(page_stack, user_headers, preview["preview_id"]).status_code == 200
    proposals = len(_events(pg, "transition_proposed"))
    page_jira.add_issue("HELM-3", "Documentation upkeep")
    page_jira.link_page("HELM-3", PAGE)

    job = page_stack.run_refresh()

    assert job["status"] == "done", job
    assert len(_events(pg, "transition_proposed")) == proposals
    assert page_stack.board()["pending_count"] == 0
    assert _decision(page_stack, item["decision_id"])["state"] == "confirmed"
    reads = [r for r in wiki.requests_for(PAGE) if r.url.params.get("version") == "2"]
    assert reads == []


def test_T13_A2_pagina_modificata_dopo_l_anteprima_risponde_409_e_non_scrive(
    page_stack, wiki, user_headers, pg
):
    item = _reviewed_superseded(page_stack)
    preview = _update_preview(page_stack, user_headers, item)
    wiki.add_version(PAGE, EDITED_BODY)

    response = _execute(page_stack, user_headers, preview["preview_id"])

    assert response.status_code == 409, response.text
    assert response.json()["error"] == "stale_page_version"
    assert wiki.writes == []
    assert len(wiki.pages[PAGE]) == 2
    assert _events(pg, "baseline_updated") == []
    assert _events(pg, "realignment_executed") == []
    assert _in_drift(_decision(page_stack, item["decision_id"]))


def test_T13_A2_la_nuova_anteprima_parte_dalla_versione_attuale_e_conserva_la_modifica(
    page_stack, wiki, user_headers
):
    item = _reviewed_superseded(page_stack)
    stale = _update_preview(page_stack, user_headers, item)
    wiki.add_version(PAGE, EDITED_BODY)
    assert _execute(page_stack, user_headers, stale["preview_id"]).status_code == 409

    fresh = _update_preview(page_stack, user_headers, item)
    response = _execute(page_stack, user_headers, fresh["preview_id"])

    assert fresh["body"]["page_version"] == 2
    assert fresh["preview_id"] != stale["preview_id"]
    assert response.status_code == 200, response.text
    assert len(wiki.writes) == 1
    assert wiki.writes[0]["version"] == 3
    latest = wiki.latest()
    assert NEW_TEXT in latest
    assert EDITED_INTRO in latest
    assert _decision(page_stack, item["decision_id"])["state"] == "confirmed"


def test_T13_A3_decisione_da_file_del_repository_risponde_409_action_unavailable(
    stack, user_headers, pg
):
    item = _reviewed_superseded(stack)

    response = _preview(stack, user_headers, "update_spec", item)

    assert response.status_code == 409, response.text
    assert response.json()["error"] == "action_unavailable"
    assert response.json()["message"]
    assert _events(pg, "realignment_previewed") == []


def test_T13_A3_per_un_file_del_repository_restano_ticket_e_accetta(stack, user_headers):
    item = _reviewed_superseded(stack)

    ticket = _preview(stack, user_headers, "open_ticket", item)
    accept = _preview(stack, user_headers, "accept", item, reason="The team agreed")

    assert ticket.status_code == 200, ticket.text
    assert accept.status_code == 200, accept.text
    assert ticket.json()["suggested"] is False


def test_T13_A3_con_confluence_in_sola_lettura_risponde_409_action_unavailable(
    page_stack, wiki, judge, user_headers, pg, monkeypatch
):
    item = _reviewed_superseded(page_stack)
    monkeypatch.setenv("CONFLUENCE_WRITE_ENABLED", "false")
    judge.calls.clear()

    response = _preview(page_stack, user_headers, "update_spec", item)

    assert response.status_code == 409, response.text
    assert response.json()["error"] == "action_unavailable"
    assert judge.calls == []
    assert wiki.writes == []
    assert _events(pg, "realignment_previewed") == []


def test_T13_A3_con_confluence_in_sola_lettura_restano_ticket_e_accetta(
    page_stack, user_headers, monkeypatch
):
    item = _reviewed_superseded(page_stack)
    monkeypatch.setenv("CONFLUENCE_WRITE_ENABLED", "false")

    ticket = _preview(page_stack, user_headers, "open_ticket", item)
    accept = _preview(page_stack, user_headers, "accept", item, reason="The team agreed")

    assert ticket.status_code == 200, ticket.text
    assert accept.status_code == 200, accept.text


def test_T13_A4_dopo_la_scrittura_riuscita_e_l_errore_del_backend_il_nuovo_tentativo_non_riscrive(
    page_stack, wiki, user_headers, pg, monkeypatch
):
    item = _reviewed_superseded(page_stack)
    preview = _update_preview(page_stack, user_headers, item)
    original = eventstore.append
    armed = {"on": True}

    async def append(conn: Any, tenant_id: Any, board_id: Any, facts: Any, *args: Any, **kw: Any):
        written = {fact.type for fact in facts}
        if armed["on"] and written & {"baseline_updated", "realignment_executed"}:
            armed["on"] = False
            raise RuntimeError("backend unavailable")
        return await original(conn, tenant_id, board_id, facts, *args, **kw)

    monkeypatch.setattr(eventstore, "append", append)

    first = _execute(page_stack, user_headers, preview["preview_id"])

    assert first.status_code == 502, first.text
    assert first.json()["error"] == "upstream_error"
    assert first.json()["detail"]["status"] == "external_done"
    assert len(wiki.writes) == 1
    assert _events(pg, "realignment_executed") == []
    assert _in_drift(_decision(page_stack, item["decision_id"]))
    stored = pg.rows("SELECT status, external_version FROM realign_previews")
    assert [(r["status"], r["external_version"]) for r in stored] == [("external_done", 2)]

    second = _execute(page_stack, user_headers, preview["preview_id"])

    assert second.status_code == 200, second.text
    assert second.json()["status"] == "executed"
    assert second.json()["external_version"] == 2
    assert len(wiki.writes) == 1
    assert len(wiki.pages[PAGE]) == 2
    assert len(_events(pg, "baseline_updated")) == 1
    assert len(_events(pg, "realignment_executed")) == 1
    row = _row(pg, item["decision_id"])
    assert row["state"] == "confirmed"
    assert row["spec_statement"] == row["statement"]


def test_T13_A5_dopo_un_secondo_cambiamento_l_app_ritrova_il_paragrafo_scritto_la_volta_prima(
    page_stack, wiki, judge, page_jira, user_headers, pg
):
    item = _reviewed_superseded(page_stack)
    first = _update_preview(page_stack, user_headers, item)
    assert _execute(page_stack, user_headers, first["preview_id"]).status_code == 200
    assert NEW_TEXT in wiki.latest()
    judge.text = SECOND_TEXT
    judge.contradictions["CockroachDB"] = COCKROACH_STATEMENT
    page_stack.models.extractions.append(
        ("CockroachDB", [decision_payload(COCKROACH_STATEMENT, "CockroachDB")])
    )
    page_stack.models.known_statements = [MONGO_REPLACEMENT]
    page_jira.add_issue(
        "HELM-4",
        "Adopt CockroachDB",
        "We adopt CockroachDB as the primary database.",
        status="Done",
        resolution="Done",
    )
    assert page_stack.run_refresh()["status"] == "done"
    second_item = _review_pending(page_stack)
    assert second_item["decision_id"] == item["decision_id"]

    preview = _update_preview(page_stack, user_headers, second_item)
    response = _execute(page_stack, user_headers, preview["preview_id"])

    assert NEW_TEXT in preview["body"]["old_block"]
    assert preview["body"]["page_version"] == 2
    assert response.status_code == 200, response.text
    assert len(wiki.writes) == 2
    assert wiki.writes[1]["version"] == 3
    latest = wiki.latest()
    assert SECOND_TEXT in latest
    assert NEW_TEXT not in latest
    assert INTRO_BLOCK in latest
    assert TAIL_BLOCK in latest
    assert PAGE_BODY.count("<p>") == 2
    assert latest.count("<p>") == 2
    row = _row(pg, item["decision_id"])
    assert row["state"] == "confirmed"
    assert row["spec_statement"] == row["statement"]
    assert row["source"]["version"] == 3
