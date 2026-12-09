from uuid import uuid4

from .conftest import KAFKA_STATEMENT


def _tile_id(pg, title):
    return str(pg.rows("SELECT id FROM tiles WHERE title = :t", t=title)[0]["id"])


def _confirm(baseline):
    baseline.run()
    response = baseline.client.post(
        "/api/baseline/review",
        json={"items": [], "confirm": True},
        headers=baseline.headers,
    )
    assert response.status_code == 200, response.text
    return {d["statement"]: d for d in baseline.board()["decisions"]}


def _move(baseline, decision_id, tile_id):
    return baseline.client.post(
        f"/api/decisions/{decision_id}/move",
        json={"tile_id": tile_id},
        headers=baseline.headers,
    )


def test_T4_A3_move_su_board_attiva_risponde_il_passo_nuovo(baseline, pg):
    decisions = _confirm(baseline)
    kafka = decisions[KAFKA_STATEMENT]
    target = _tile_id(pg, "API & contracts")
    response = _move(baseline, kafka["id"], target)
    assert response.status_code == 200, response.text
    step = response.json()
    assert step["type"] == "decision_moved"
    assert [d["tile_id"] for d in step["changed_decisions"]] == [target]


def test_T4_A3_la_pedina_resta_nella_nuova_tile_anche_rileggendo_senza_rovine(baseline, pg):
    kafka = _confirm(baseline)[KAFKA_STATEMENT]
    target = _tile_id(pg, "API & contracts")
    assert _move(baseline, kafka["id"], target).status_code == 200
    for _ in range(2):
        moved = {d["statement"]: d for d in baseline.board()["decisions"]}[KAFKA_STATEMENT]
        assert moved["tile_id"] == target
        assert moved["ruin_tile_id"] is None
        assert moved["ruin_slot"] is None
    row = pg.rows("SELECT tile_id, ruin_tile_id FROM decisions WHERE id = :i", i=kafka["id"])[0]
    assert str(row["tile_id"]) == target
    assert row["ruin_tile_id"] is None


def test_T4_A3_scrive_un_fatto_decision_moved_manuale(baseline, pg):
    kafka = _confirm(baseline)[KAFKA_STATEMENT]
    target = _tile_id(pg, "API & contracts")
    _move(baseline, kafka["id"], target)
    rows = pg.rows("SELECT payload FROM events WHERE type = 'decision_moved'")
    assert len(rows) == 1
    payload = rows[0]["payload"]
    assert payload["manual"] is True
    assert str(payload["from_tile"]) == kafka["tile_id"]
    assert str(payload["to_tile"]) == target


def test_T4_A3_salva_un_esempio_etichettato_di_tipo_tile(baseline, pg):
    kafka = _confirm(baseline)[KAFKA_STATEMENT]
    before = pg.count("labeled_examples")
    _move(baseline, kafka["id"], _tile_id(pg, "API & contracts"))
    rows = pg.rows("SELECT kind FROM labeled_examples")
    assert len(rows) == before + 1
    assert rows[-1]["kind"] == "tile"


def test_T4_A3_lo_spostamento_compare_nella_cronologia(baseline, pg):
    kafka = _confirm(baseline)[KAFKA_STATEMENT]
    _move(baseline, kafka["id"], _tile_id(pg, "API & contracts"))
    response = baseline.client.get(
        f"/api/decisions/{kafka['id']}/history", headers=baseline.headers
    )
    assert response.status_code == 200, response.text
    types = [fact["type"] for fact in response.json()["facts"]]
    assert "decision_created" in types
    assert "decision_moved" in types


def test_T4_A3_spostare_in_altro_con_tile_nulla_mette_la_pedina_in_panchina(baseline, pg):
    kafka = _confirm(baseline)[KAFKA_STATEMENT]
    response = _move(baseline, kafka["id"], None)
    assert response.status_code == 200, response.text
    moved = {d["statement"]: d for d in baseline.board()["decisions"]}[KAFKA_STATEMENT]
    assert moved["tile_id"] is None
    assert moved["slot"] is None
    assert moved["ruin_tile_id"] is None


def test_T4_A3_decisione_inesistente_risponde_404(baseline, pg):
    _confirm(baseline)
    response = _move(baseline, str(uuid4()), _tile_id(pg, "API & contracts"))
    assert response.status_code == 404


def test_T4_A4_la_pedina_spostata_in_una_tile_con_cinque_pedine_prende_lo_slot_5_e_le_altre_restano(
    baseline, pg
):
    kafka = _confirm(baseline)[KAFKA_STATEMENT]
    target = _tile_id(pg, "API & contracts")
    ctx = pg.rows("SELECT tenant_id, board_id FROM decisions LIMIT 1")[0]
    for slot in range(5):
        pg.rows(
            "INSERT INTO decisions (tenant_id, board_id, statement, tile_id, slot, state, origin)"
            " VALUES (:t, :b, :s, :tile, :slot, 'confirmed', 'baseline') RETURNING id",
            t=ctx["tenant_id"],
            b=ctx["board_id"],
            s=f"Filler {slot}",
            tile=target,
            slot=slot,
        )
    assert _move(baseline, kafka["id"], target).status_code == 200
    decisions = baseline.board()["decisions"]
    in_tile = {d["statement"]: d["slot"] for d in decisions if d["tile_id"] == target}
    assert in_tile[KAFKA_STATEMENT] == 5
    for slot in range(5):
        assert in_tile[f"Filler {slot}"] == slot
