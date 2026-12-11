from uuid import uuid4


def _confirm(baseline):
    baseline.run()
    response = baseline.client.post(
        "/api/baseline/review",
        json={"items": [], "confirm": True},
        headers=baseline.headers,
    )
    assert response.status_code == 200, response.text
    return baseline.board()


def _move(baseline, tile_id, q, r):
    return baseline.client.post(
        f"/api/tiles/{tile_id}/move",
        json={"q": q, "r": r},
        headers=baseline.headers,
    )


def _free_point(board):
    taken = {(t["q"], t["r"]) for t in board["tiles"]}
    for q in range(-6, 7):
        for r in range(-6, 7):
            if (q, r) not in taken and abs(q + r) <= 6:
                return q, r
    raise AssertionError("no free point")


def _events(pg, type_):
    return pg.rows("SELECT seq, payload FROM events WHERE type = :t ORDER BY seq", t=type_)


def _tiles(baseline):
    return {t["id"]: (t["q"], t["r"]) for t in baseline.board()["tiles"]}


def test_T26_A2_spostare_su_punto_libero_risponde_il_passo_tile_moved(baseline):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    response = _move(baseline, tile["id"], q, r)
    assert response.status_code == 200, response.text
    step = response.json()
    assert step["type"] == "tile_moved"
    assert [(t["id"], t["q"], t["r"]) for t in step["changed_tiles"]] == [(tile["id"], q, r)]


def test_T26_A2_la_board_restituisce_la_tile_nel_nuovo_punto_e_l_ultimo_passo(baseline):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    _move(baseline, tile["id"], q, r)
    for _ in range(2):
        after = baseline.board()
        assert _tiles(baseline)[tile["id"]] == (q, r)
        assert after["steps"][-1]["type"] == "tile_moved"


def test_T26_A2_scrive_un_solo_fatto_tile_moved_con_una_mossa(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    _move(baseline, tile["id"], q, r)
    rows = _events(pg, "tile_moved")
    assert len(rows) == 1
    moves = rows[0]["payload"]["moves"]
    assert [(str(m["tile_id"]), m["q"], m["r"]) for m in moves] == [(tile["id"], q, r)]


def test_T26_A2_le_pedine_restano_nella_loro_tile(baseline):
    board = _confirm(baseline)
    before = {d["id"]: (d["tile_id"], d["slot"]) for d in board["decisions"]}
    assert before
    tile = board["tiles"][0]
    q, r = _free_point(board)
    assert _move(baseline, tile["id"], q, r).status_code == 200
    after = {d["id"]: (d["tile_id"], d["slot"]) for d in baseline.board()["decisions"]}
    assert after == before


def test_T26_A3_scambio_scrive_un_solo_fatto_con_due_mosse(baseline, pg):
    board = _confirm(baseline)
    a, b = board["tiles"][0], board["tiles"][1]
    response = _move(baseline, a["id"], b["q"], b["r"])
    assert response.status_code == 200, response.text
    rows = _events(pg, "tile_moved")
    assert len(rows) == 1
    moves = {str(m["tile_id"]): (m["q"], m["r"]) for m in rows[0]["payload"]["moves"]}
    assert moves == {a["id"]: (b["q"], b["r"]), b["id"]: (a["q"], a["r"])}


def test_T26_A3_scambio_risponde_un_passo_con_due_tile_cambiate(baseline):
    board = _confirm(baseline)
    a, b = board["tiles"][0], board["tiles"][1]
    step = _move(baseline, a["id"], b["q"], b["r"]).json()
    assert step["type"] == "tile_moved"
    assert {(t["id"], t["q"], t["r"]) for t in step["changed_tiles"]} == {
        (a["id"], b["q"], b["r"]),
        (b["id"], a["q"], a["r"]),
    }


def test_T26_A3_la_timeline_ha_un_solo_passo_per_lo_scambio(baseline):
    board = _confirm(baseline)
    a, b = board["tiles"][0], board["tiles"][1]
    _move(baseline, a["id"], b["q"], b["r"])
    after = baseline.board()
    assert len(after["steps"]) == len(board["steps"]) + 1
    assert after["steps"][-1]["type"] == "tile_moved"
    assert _tiles(baseline)[a["id"]] == (b["q"], b["r"])
    assert _tiles(baseline)[b["id"]] == (a["q"], a["r"])


def test_T26_A5_fuori_dal_piano_risponde_422_validation_error_e_non_scrive(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    events = pg.count("events")
    response = _move(baseline, tile["id"], 13, 0)
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert body["message"]
    assert "detail" in body
    assert pg.count("events") == events
    assert _tiles(baseline)[tile["id"]] == (tile["q"], tile["r"])


def test_T26_A5_somma_oltre_il_raggio_risponde_422(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    events = pg.count("events")
    response = _move(baseline, tile["id"], 7, 6)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert pg.count("events") == events


def test_T26_A5_verso_il_proprio_punto_risponde_422_e_non_scrive(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    events = pg.count("events")
    response = _move(baseline, tile["id"], tile["q"], tile["r"])
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert pg.count("events") == events


def test_T26_A5_tile_inesistente_risponde_404_not_found_e_non_scrive(baseline, pg):
    board = _confirm(baseline)
    q, r = _free_point(board)
    events = pg.count("events")
    response = _move(baseline, str(uuid4()), q, r)
    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "not_found"
    assert body["message"]
    assert pg.count("events") == events


def test_T26_A5_tile_cancellata_risponde_404_not_found_e_non_scrive(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    from sqlalchemy import text

    with pg.engine.begin() as conn:
        conn.execute(text("UPDATE tiles SET deleted_at = now() WHERE id = :i"), {"i": tile["id"]})
    events = pg.count("events")
    response = _move(baseline, tile["id"], q, r)
    assert response.status_code == 404
    assert response.json()["error"] == "not_found"
    assert pg.count("events") == events


def test_T26_A5_decisione_resta_dov_era_dopo_un_rifiuto(baseline):
    board = _confirm(baseline)
    before = {d["id"]: d["tile_id"] for d in board["decisions"]}
    _move(baseline, board["tiles"][0]["id"], 99, 99)
    assert {d["id"]: d["tile_id"] for d in baseline.board()["decisions"]} == before
