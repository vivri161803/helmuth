import json
from typing import Any

from ..replay.conftest import MONGO_REPLACEMENT, POSTGRES_STATEMENT, Stack
from .conftest import USER_TOKEN, WritableJira

MARKER_KEY = "helmuth:generated"
REASON = "The team agreed that MongoDB is the way forward"


def _reviewed_superseded(stack: Stack) -> dict[str, Any]:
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
    item = items[0]
    reviewed = stack.client.post(
        f"/api/transitions/{item['transition_id']}/review",
        json={"outcome": "confirmed", "expected_seq": item["last_seq"]},
        headers=stack.headers,
    )
    assert reviewed.status_code == 200, reviewed.text
    return item


def _provisional_challenge(stack: Stack) -> dict[str, Any]:
    stack.activate()
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    return items[0]


def _preview(
    stack: Stack, user_headers: dict[str, str], kind: str, item: dict[str, Any], **extra: Any
) -> Any:
    body = {
        "kind": kind,
        "decision_id": item["decision_id"],
        "transition_id": item["transition_id"],
        **extra,
    }
    return stack.client.post("/api/realign/preview", json=body, headers=user_headers)


def _execute(stack: Stack, user_headers: dict[str, str], preview_id: str) -> Any:
    return stack.client.post(f"/api/realign/{preview_id}/execute", headers=user_headers)


def _decision(stack: Stack, decision_id: str) -> dict[str, Any]:
    found = [d for d in stack.board()["decisions"] if d["id"] == decision_id]
    assert len(found) == 1
    return found[0]


def _history(stack: Stack, decision_id: str) -> dict[str, Any]:
    response = stack.client.get(f"/api/decisions/{decision_id}/history", headers=stack.headers)
    assert response.status_code == 200, response.text
    return response.json()


def _facts(stack: Stack, decision_id: str, fact_type: str) -> list[dict[str, Any]]:
    return [f for f in _history(stack, decision_id)["facts"] if f["type"] == fact_type]


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, actor, decision_id, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _in_drift(decision: dict[str, Any]) -> bool:
    return decision["state"] != "confirmed" and decision["accepted_at"] is None


def test_T12_A1_accetta_senza_motivo_risponde_422_e_non_scrive(stack, user_headers, pg):
    item = _reviewed_superseded(stack)

    missing = _preview(stack, user_headers, "accept", item)
    blank = _preview(stack, user_headers, "accept", item, reason="")

    assert missing.status_code == 422, missing.text
    assert missing.json()["error"] == "validation_error"
    assert blank.status_code == 422, blank.text
    assert blank.json()["error"] == "validation_error"
    assert _events(pg, "realignment_previewed") == []
    assert _events(pg, "realignment_executed") == []
    assert _in_drift(_decision(stack, item["decision_id"]))


def test_T12_A1_anteprima_di_accetta_riporta_il_motivo(stack, user_headers):
    item = _reviewed_superseded(stack)

    response = _preview(stack, user_headers, "accept", item, reason=REASON)

    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["kind"] == "accept"
    assert preview["body"]["reason"] == REASON
    assert isinstance(preview["suggested"], bool)
    assert preview["preview_id"]


def test_T12_A1_accetta_riporta_la_decisione_confermata_con_il_testo_nuovo(stack, user_headers):
    item = _reviewed_superseded(stack)
    before = _decision(stack, item["decision_id"])
    assert before["state"] == "superseded"
    assert before["accepted_at"] is None
    assert _in_drift(before)
    preview_id = _preview(stack, user_headers, "accept", item, reason=REASON).json()["preview_id"]

    response = _execute(stack, user_headers, preview_id)

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "executed"
    assert result["external_ref"] is None
    assert result["external_version"] is None
    assert isinstance(result["steps"], list)
    after = _decision(stack, item["decision_id"])
    assert after["state"] == "confirmed"
    assert after["statement"] == MONGO_REPLACEMENT
    assert after["accepted_at"] is not None
    assert not _in_drift(after)


def test_T12_A1_accetta_non_scrive_su_jira_ne_su_confluence(stack, user_headers):
    item = _reviewed_superseded(stack)
    preview_id = _preview(stack, user_headers, "accept", item, reason=REASON).json()["preview_id"]

    assert _execute(stack, user_headers, preview_id).status_code == 200

    jira: WritableJira = stack.jira
    assert jira.created == []
    assert jira.user_requests == []
    assert all(request.method == "GET" for request in jira.requests)


def test_T12_A1_accetta_registra_i_fatti_con_il_motivo(stack, user_headers, pg):
    item = _reviewed_superseded(stack)
    preview_id = _preview(stack, user_headers, "accept", item, reason=REASON).json()["preview_id"]
    assert _execute(stack, user_headers, preview_id).status_code == 200

    previewed = _events(pg, "realignment_previewed")
    executed = _events(pg, "realignment_executed")

    assert len(previewed) == 1
    assert len(executed) == 1
    payload = executed[0]["payload"]
    assert payload["kind"] == "accept"
    assert payload["reason"] == REASON
    assert str(payload["preview_id"]) == preview_id
    assert str(payload["transition_id"]) == item["transition_id"]
    assert executed[0]["actor"] != "system"
    assert str(executed[0]["decision_id"]) == item["decision_id"]


def test_T12_A1_la_cronologia_mostra_l_azione_con_il_motivo(stack, user_headers):
    item = _reviewed_superseded(stack)
    preview_id = _preview(stack, user_headers, "accept", item, reason=REASON).json()["preview_id"]
    assert _execute(stack, user_headers, preview_id).status_code == 200

    executed = _facts(stack, item["decision_id"], "realignment_executed")

    assert len(executed) == 1
    assert REASON in executed[0]["summary"]
    assert _history(stack, item["decision_id"])["pending"] == []


def test_T12_A1_la_decisione_accettata_esce_dall_elenco_delle_transizioni_e_resta_confermata(
    stack, user_headers
):
    item = _reviewed_superseded(stack)
    preview_id = _preview(stack, user_headers, "accept", item, reason=REASON).json()["preview_id"]
    assert _execute(stack, user_headers, preview_id).status_code == 200

    reread = stack.client.get(f"/api/realign/{preview_id}", headers=user_headers)

    assert reread.status_code == 200, reread.text
    assert reread.json()["status"] == "executed"
    assert reread.json()["kind"] == "accept"
    assert stack.board()["pending_count"] == 0


def test_T12_A2_anteprima_di_apri_ticket_mostra_titolo_descrizione_e_assegnatario(
    stack, user_headers
):
    item = _reviewed_superseded(stack)

    response = _preview(stack, user_headers, "open_ticket", item)

    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["kind"] == "open_ticket"
    assert preview["preview_id"]
    assert isinstance(preview["suggested"], bool)
    body = preview["body"]
    assert body["project_key"] == "HELM"
    assert body["issue_type"] == "Task"
    assert body["summary"].startswith("Realign: ")
    assert POSTGRES_STATEMENT in body["summary"]
    assert POSTGRES_STATEMENT in body["description"]
    assert MONGO_REPLACEMENT in body["description"]
    assert "HELM-2" in body["description"]
    assert "helmuth" in body["labels"]
    assert "assignee_account_id" in body
    assert "assignee_name" in body
    assert (body["assignee_account_id"] is None) == (body["assignee_name"] is None)
    if body["assignee_account_id"] is not None:
        assert body["assignee_account_id"] == "acc-1"


def test_T12_A2_l_anteprima_non_crea_la_issue_e_si_rilegge(stack, user_headers):
    item = _reviewed_superseded(stack)
    preview = _preview(stack, user_headers, "open_ticket", item).json()

    reread = stack.client.get(f"/api/realign/{preview['preview_id']}", headers=user_headers)

    jira: WritableJira = stack.jira
    assert jira.created == []
    assert reread.status_code == 200, reread.text
    assert reread.json()["body"] == preview["body"]
    assert reread.json()["kind"] == "open_ticket"
    assert reread.json()["status"] == "pending"
    pending = _history(stack, item["decision_id"])["pending"]
    assert [p["kind"] for p in pending] == ["open_ticket"]
    assert pending[0]["status"] == "pending"


def test_T12_A2_dopo_la_conferma_la_issue_nasce_con_il_marcatore_e_il_token_dell_utente(
    stack, user_headers
):
    item = _reviewed_superseded(stack)
    preview = _preview(stack, user_headers, "open_ticket", item).json()

    response = _execute(stack, user_headers, preview["preview_id"])

    assert response.status_code == 200, response.text
    result = response.json()
    jira: WritableJira = stack.jira
    assert len(jira.created) == 1
    created = jira.created[0]
    assert result["status"] == "executed"
    assert result["external_ref"] == created["key"]
    assert created["key"] in result["external_url"]
    assert created["fields"]["project"] == {"key": "HELM"}
    assert created["fields"]["summary"] == preview["body"]["summary"]
    assert created["fields"]["description"]["type"] == "doc"
    assert MARKER_KEY in created["properties"]
    writes = [r for r in jira.user_requests if r.method in ("POST", "PUT")]
    assert writes
    assert all(r.headers["authorization"] == f"Bearer {USER_TOKEN}" for r in writes)
    assert all(r.method == "GET" for r in jira.requests)


def test_T12_A2_la_decisione_resta_in_drift_con_il_ticket_nella_cronologia(stack, user_headers, pg):
    item = _reviewed_superseded(stack)
    preview = _preview(stack, user_headers, "open_ticket", item).json()
    assert _execute(stack, user_headers, preview["preview_id"]).status_code == 200

    decision = _decision(stack, item["decision_id"])
    executed = _facts(stack, item["decision_id"], "realignment_executed")
    events = _events(pg, "realignment_executed")

    assert decision["state"] == "superseded"
    assert decision["accepted_at"] is None
    assert _in_drift(decision)
    created_key = stack.jira.created[0]["key"]
    assert len(executed) == 1
    assert created_key in executed[0]["summary"]
    assert len(events) == 1
    assert events[0]["payload"]["kind"] == "open_ticket"
    assert "reason" not in events[0]["payload"] or events[0]["payload"]["reason"] is None
    assert _history(stack, item["decision_id"])["pending"] == []


def test_T12_A3_senza_permesso_jira_rifiuta_e_l_api_risponde_403_forbidden(stack, user_headers, pg):
    item = _reviewed_superseded(stack)
    stack.jira.deny_create = True
    preview = _preview(stack, user_headers, "open_ticket", item)
    assert preview.status_code == 200, preview.text

    response = _execute(stack, user_headers, preview.json()["preview_id"])

    assert response.status_code == 403, response.text
    assert response.json()["error"] == "forbidden"
    assert response.json()["message"]
    assert stack.jira.created == []


def test_T12_A3_il_rifiuto_non_registra_l_azione_e_lascia_la_decisione_com_e(
    stack, user_headers, pg
):
    item = _reviewed_superseded(stack)
    stack.jira.deny_create = True
    preview_id = _preview(stack, user_headers, "open_ticket", item).json()["preview_id"]

    assert _execute(stack, user_headers, preview_id).status_code == 403

    assert _events(pg, "realignment_executed") == []
    assert _facts(stack, item["decision_id"], "realignment_executed") == []
    decision = _decision(stack, item["decision_id"])
    assert decision["state"] == "superseded"
    assert decision["accepted_at"] is None
    reread = stack.client.get(f"/api/realign/{preview_id}", headers=user_headers)
    assert reread.json()["status"] == "pending"


def test_T12_A4_rivedere_una_transizione_con_azione_eseguita_scrive_realignment_stale(
    stack, user_headers, pg
):
    item = _reviewed_superseded(stack)
    preview_id = _preview(stack, user_headers, "open_ticket", item).json()["preview_id"]
    assert _execute(stack, user_headers, preview_id).status_code == 200
    last_seq = max(f["seq"] for f in _history(stack, item["decision_id"])["facts"])
    assert _events(pg, "realignment_stale") == []

    response = stack.client.post(
        f"/api/transitions/{item['transition_id']}/review",
        json={"outcome": "confirmed", "expected_seq": last_seq},
        headers=stack.headers,
    )

    assert response.status_code == 200, response.text
    stale = _events(pg, "realignment_stale")
    assert len(stale) == 1
    assert str(stale[0]["payload"]["transition_id"]) == item["transition_id"]
    assert str(stale[0]["decision_id"]) == item["decision_id"]
    facts = _facts(stack, item["decision_id"], "realignment_stale")
    assert len(facts) == 1
    assert stack.jira.created[0]["key"] in json.dumps(facts[0])


def test_T12_A4_senza_azione_eseguita_la_revisione_non_scrive_realignment_stale(
    stack, user_headers, pg
):
    item = _reviewed_superseded(stack)
    last_seq = max(f["seq"] for f in _history(stack, item["decision_id"])["facts"])

    response = stack.client.post(
        f"/api/transitions/{item['transition_id']}/review",
        json={"outcome": "confirmed", "expected_seq": last_seq},
        headers=stack.headers,
    )

    assert response.status_code == 200, response.text
    assert _events(pg, "realignment_stale") == []


def test_T12_A5_con_una_transizione_provvisoria_l_anteprima_risponde_409_invalid_state(
    stack, user_headers, pg
):
    item = _provisional_challenge(stack)

    accept = _preview(stack, user_headers, "accept", item, reason=REASON)
    ticket = _preview(stack, user_headers, "open_ticket", item)

    assert accept.status_code == 409, accept.text
    assert accept.json()["error"] == "invalid_state"
    assert ticket.status_code == 409, ticket.text
    assert ticket.json()["error"] == "invalid_state"
    assert _events(pg, "realignment_previewed") == []
    assert stack.jira.created == []
