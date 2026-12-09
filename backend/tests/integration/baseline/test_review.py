from datetime import datetime

from .conftest import (
    KAFKA_STATEMENT,
    LICENSE_STATEMENT,
    POSTGRES_STATEMENT,
)


def _by_statement(items):
    return {item["decision"]["statement"]: item for item in items}


def _tile_id(pg, title):
    return str(pg.rows("SELECT id FROM tiles WHERE title = :t", t=title)[0]["id"])


def _review(baseline, items, confirm=True):
    return baseline.client.post(
        "/api/baseline/review",
        json={"items": items, "confirm": confirm},
        headers=baseline.headers,
    )


def _decisions(board):
    return {d["statement"]: d for d in board["decisions"]}


def _parse(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_T3_A1_board_attiva_con_solo_le_decisioni_non_scartate_nella_tile_scelta(baseline, pg):
    baseline.run()
    drafts = _by_statement(baseline.draft())
    api_tile = _tile_id(pg, "API & contracts")
    response = _review(
        baseline,
        [
            {"draft_id": drafts[KAFKA_STATEMENT]["draft_id"], "action": "accept"},
            {"draft_id": drafts[POSTGRES_STATEMENT]["draft_id"], "action": "discard"},
            {
                "draft_id": drafts[LICENSE_STATEMENT]["draft_id"],
                "action": "move",
                "tile_id": api_tile,
            },
        ],
    )
    assert response.status_code == 200, response.text
    assert "job_id" in response.json()
    board = baseline.board()
    assert board["status"] == "active"
    assert board["board"]["status"] == "active"
    decisions = _decisions(board)
    assert set(decisions) == {KAFKA_STATEMENT, LICENSE_STATEMENT}
    assert decisions[KAFKA_STATEMENT]["tile_id"] == _tile_id(pg, "Architecture")
    assert decisions[LICENSE_STATEMENT]["tile_id"] == api_tile
    assert all(d["origin"] == "baseline" for d in decisions.values())


def test_T3_A1_decisioni_scritte_nel_database_e_fatti_nello_event_store(baseline, pg):
    baseline.run()
    drafts = _by_statement(baseline.draft())
    _review(
        baseline,
        [
            {"draft_id": drafts[KAFKA_STATEMENT]["draft_id"], "action": "accept"},
            {"draft_id": drafts[POSTGRES_STATEMENT]["draft_id"], "action": "discard"},
            {"draft_id": drafts[LICENSE_STATEMENT]["draft_id"], "action": "accept"},
        ],
    )
    rows = pg.rows("SELECT statement FROM decisions")
    assert {r["statement"] for r in rows} == {KAFKA_STATEMENT, LICENSE_STATEMENT}
    types = [r["type"] for r in pg.rows("SELECT type FROM events ORDER BY seq")]
    assert types.count("decision_created") == 2
    assert types.count("baseline_confirmed") == 1
    assert types.index("baseline_confirmed") > max(
        i for i, t in enumerate(types) if t == "decision_created"
    )


def test_T3_A2_bozze_non_riviste_sono_accettate_alla_conferma(baseline, pg):
    baseline.run()
    drafts = _by_statement(baseline.draft())
    response = _review(
        baseline,
        [{"draft_id": drafts[POSTGRES_STATEMENT]["draft_id"], "action": "discard"}],
    )
    assert response.status_code == 200, response.text
    decisions = _decisions(baseline.board())
    assert set(decisions) == {KAFKA_STATEMENT, LICENSE_STATEMENT}
    assert decisions[KAFKA_STATEMENT]["tile_id"] == _tile_id(pg, "Architecture")
    assert decisions[LICENSE_STATEMENT]["tile_id"] is None


def test_T3_A2_conferma_senza_alcuna_azione_accetta_tutte_le_bozze(baseline):
    baseline.run()
    response = _review(baseline, [])
    assert response.status_code == 200, response.text
    assert set(_decisions(baseline.board())) == {
        KAFKA_STATEMENT,
        POSTGRES_STATEMENT,
        LICENSE_STATEMENT,
    }


def test_T3_A3_revisione_su_board_attiva_rifiutata_con_invalid_state(baseline, pg):
    baseline.run()
    assert _review(baseline, []).status_code == 200
    before = pg.count("events")
    again = _review(baseline, [])
    assert again.status_code == 409
    assert again.json()["error"] == "invalid_state"
    assert pg.count("events") == before


def test_T3_A4_primo_passo_della_timeline_datato_al_tempo_zero(baseline):
    baseline.run()
    assert _review(baseline, []).status_code == 200
    board = baseline.board()
    assert board["board"]["time_zero"] is not None
    assert _parse(board["board"]["time_zero"]) == _parse("2026-03-01T10:00:00Z")
    steps = board["steps"]
    assert steps
    assert _parse(steps[0]["occurred_at"]) == _parse(board["board"]["time_zero"])
    assert steps[0]["seq"] < steps[-1]["seq"] or len(steps) == 1
    assert all(
        {"seq", "type", "occurred_at", "changed_decisions", "changed_tiles"} <= set(s)
        for s in steps
    )
    assert "pending_count" in board
