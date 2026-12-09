from typing import Any

from .conftest import POSTGRES_STATEMENT, Stack


def _comment(stack: Stack, key: str, comment: str = "Let's move to MongoDB") -> None:
    stack.jira.add_issue(key, "Migrate to MongoDB")
    stack.jira.comment(key, comment)


def _adopt_mongodb(stack: Stack, key: str) -> None:
    stack.jira.add_issue(
        key,
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )


def _pending(stack: Stack) -> list[dict[str, Any]]:
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _only_pending(stack: Stack) -> dict[str, Any]:
    items = _pending(stack)
    assert len(items) == 1
    return items[0]


def _review(stack: Stack, transition_id: str, body: dict[str, Any]) -> Any:
    return stack.client.post(
        f"/api/transitions/{transition_id}/review", json=body, headers=stack.headers
    )


def _confirm(stack: Stack, item: dict[str, Any]) -> Any:
    return _review(
        stack, item["transition_id"], {"outcome": "confirmed", "expected_seq": item["last_seq"]}
    )


def _correct(stack: Stack, item: dict[str, Any], **fields: Any) -> Any:
    body = {
        "outcome": "corrected",
        "expected_seq": item["last_seq"],
        "state": item["to_state"],
        "statement": POSTGRES_STATEMENT,
        "tile_id": stack.postgres()["tile_id"],
        **fields,
    }
    return _review(stack, item["transition_id"], body)


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, actor, decision_id, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _examples(pg: Any, kind: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT kind, input, label, actor, source_event_id FROM labeled_examples WHERE kind = :k",
        k=kind,
    )


def _challenged(stack: Stack) -> dict[str, Any]:
    stack.activate()
    _comment(stack, "HELM-1")
    stack.run_refresh()
    return _only_pending(stack)


def _other_tile(stack: Stack) -> str:
    current = stack.postgres()["tile_id"]
    return next(str(t["id"]) for t in stack.board()["tiles"] if str(t["id"]) != str(current))


def test_T8_pending_elenca_le_transizioni_provvisorie_con_prove_e_verdetto(stack):
    item = _challenged(stack)
    decision = stack.postgres()
    assert item["transition_id"] == decision["open_transition_id"]
    assert item["decision_id"] == decision["id"]
    assert item["from_state"] == "confirmed"
    assert item["to_state"] == "challenged"
    assert item["relation"] == "challenges"
    assert item["new_statement"] is None
    assert item["new_tile_id"] is None
    assert item["evidence"]
    assert "HELM-1" in item["evidence"][0]["ref"]
    assert 0 < item["confidence"] <= 1
    assert isinstance(item["last_seq"], int)


def test_T8_A1_conferma_rende_definitivo_lo_stato_proposto(stack, pg):
    item = _challenged(stack)

    response = _confirm(stack, item)

    assert response.status_code == 200, response.text
    assert isinstance(response.json()["steps"], list)
    decision = stack.postgres()
    assert decision["state"] == "challenged"
    assert decision["open_transition_id"] is None
    assert decision["pending_state"] is None
    assert decision["pending_tile_id"] is None
    reviewed = _events(pg, "transition_reviewed")
    assert len(reviewed) == 1
    assert str(reviewed[0]["payload"]["transition_id"]) == item["transition_id"]
    assert reviewed[0]["payload"]["outcome"] == "confirmed"
    assert reviewed[0]["actor"] != "system"


def test_T8_A1_il_contatore_diminuisce_di_uno_e_la_lista_si_svuota(stack):
    item = _challenged(stack)
    assert stack.board()["pending_count"] == 1

    assert _confirm(stack, item).status_code == 200

    assert stack.board()["pending_count"] == 0
    assert _pending(stack) == []


def test_T8_A1_la_conferma_non_salva_un_esempio_etichettato(stack, pg):
    item = _challenged(stack)

    assert _confirm(stack, item).status_code == 200

    assert pg.count("labeled_examples") == 0


def test_T8_A2_correzione_di_stato_mostra_la_versione_dell_utente(stack, pg):
    item = _challenged(stack)

    response = _correct(stack, item, state="confirmed")

    assert response.status_code == 200, response.text
    decision = stack.postgres()
    assert decision["state"] == "confirmed"
    assert decision["open_transition_id"] is None
    assert decision["pending_state"] is None
    reviewed = _events(pg, "transition_reviewed")
    assert len(reviewed) == 1
    payload = reviewed[0]["payload"]
    assert payload["outcome"] == "corrected"
    assert payload["corrected_state"] == "confirmed"
    assert payload["corrected_statement"] == POSTGRES_STATEMENT
    assert stack.board()["pending_count"] == 0


def test_T8_A2_correzione_di_testo_cambia_il_testo_della_pedina(stack, pg):
    item = _challenged(stack)

    response = _correct(
        stack, item, state="superseded", statement="MongoDB is the primary database"
    )

    assert response.status_code == 200, response.text
    decisions = stack.board()["decisions"]
    assert [d["statement"] for d in decisions] == ["MongoDB is the primary database"]
    assert decisions[0]["state"] == "superseded"
    payload = _events(pg, "transition_reviewed")[0]["payload"]
    assert payload["corrected_statement"] == "MongoDB is the primary database"


def test_T8_A2_correzione_di_tile_sposta_la_pedina_senza_rovina(stack, pg):
    item = _challenged(stack)
    target = _other_tile(stack)

    response = _correct(stack, item, tile_id=target)

    assert response.status_code == 200, response.text
    decision = stack.postgres()
    assert str(decision["tile_id"]) == target
    assert decision["ruin_tile_id"] is None
    assert decision["ruin_slot"] is None
    moved = _events(pg, "decision_moved")
    assert len(moved) == 1
    assert moved[0]["payload"]["manual"] is True
    assert str(moved[0]["payload"]["to_tile"]) == target
    assert len(_events(pg, "transition_reviewed")) == 1
    assert any(step["type"] == "decision_moved" for step in response.json()["steps"])


def test_T8_A2_la_correzione_salva_un_esempio_etichettato_di_tipo_relation(stack, pg):
    item = _challenged(stack)

    assert _correct(stack, item, state="confirmed").status_code == 200

    examples = _examples(pg, "relation")
    assert len(examples) == 1
    assert examples[0]["actor"] != "system"
    reviewed = _events(pg, "transition_reviewed")[0]
    assert examples[0]["source_event_id"] == reviewed["id"]
    assert examples[0]["input"]
    assert examples[0]["label"]
    assert _examples(pg, "tile") == []


def test_T8_A2_la_correzione_che_cambia_tile_salva_anche_un_esempio_di_tipo_tile(stack, pg):
    item = _challenged(stack)

    assert _correct(stack, item, tile_id=_other_tile(stack)).status_code == 200

    assert len(_examples(pg, "relation")) == 1
    assert len(_examples(pg, "tile")) == 1


def test_T8_A3_conferma_con_expected_seq_vecchio_risponde_409_stale_seq(stack, pg):
    item = _challenged(stack)
    _adopt_mongodb(stack, "HELM-2")
    assert stack.run_refresh()["status"] == "done"

    response = _review(
        stack,
        item["transition_id"],
        {"outcome": "confirmed", "expected_seq": item["last_seq"]},
    )

    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "stale_seq"
    detail = body["detail"]
    assert detail["transition_id"] == item["transition_id"]
    assert detail["last_seq"] > item["last_seq"]
    assert len(detail["evidence"]) > len(item["evidence"])
    assert any("HELM-2" in evidence["ref"] for evidence in detail["evidence"])
    assert detail == _only_pending(stack)
    assert _events(pg, "transition_reviewed") == []
    assert stack.board()["pending_count"] == 1
    assert stack.postgres()["open_transition_id"] == item["transition_id"]


def test_T8_A3_la_correzione_con_expected_seq_vecchio_e_rifiutata_senza_esempi(stack, pg):
    item = _challenged(stack)
    _adopt_mongodb(stack, "HELM-2")
    stack.run_refresh()

    response = _correct(stack, item, state="confirmed")

    assert response.status_code == 409
    assert response.json()["error"] == "stale_seq"
    assert pg.count("labeled_examples") == 0
    assert _events(pg, "transition_reviewed") == []


def test_T8_A3_dopo_aver_riletto_la_transizione_la_conferma_riesce(stack, pg):
    item = _challenged(stack)
    _adopt_mongodb(stack, "HELM-2")
    stack.run_refresh()
    fresh = _only_pending(stack)

    response = _confirm(stack, fresh)

    assert response.status_code == 200, response.text
    decisions = stack.board()["decisions"]
    assert [d["statement"] for d in decisions] == ["MongoDB is the primary database"]
    assert decisions[0]["state"] == "superseded"
    assert decisions[0]["open_transition_id"] is None
    assert len(_events(pg, "transition_reviewed")) == 1
    assert item["last_seq"] < fresh["last_seq"]


def test_T8_A4_revisione_di_una_transizione_vecchia_risponde_409_invalid_state(stack, pg):
    old = _challenged(stack)
    assert _correct(stack, old, state="confirmed").status_code == 200
    _comment(stack, "HELM-3")
    stack.run_refresh()
    newer = _only_pending(stack)
    assert newer["transition_id"] != old["transition_id"]
    before = pg.count("events")

    response = _review(
        stack, old["transition_id"], {"outcome": "confirmed", "expected_seq": old["last_seq"]}
    )

    assert response.status_code == 409
    assert response.json()["error"] == "invalid_state"
    assert pg.count("events") == before
    assert stack.postgres()["open_transition_id"] == newer["transition_id"]


def test_T8_A4_la_transizione_nuova_resta_rivedibile(stack):
    old = _challenged(stack)
    assert _correct(stack, old, state="confirmed").status_code == 200
    _comment(stack, "HELM-3")
    stack.run_refresh()
    newer = _only_pending(stack)

    assert _confirm(stack, newer).status_code == 200
    assert stack.postgres()["state"] == "challenged"
