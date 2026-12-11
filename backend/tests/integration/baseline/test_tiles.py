import time

from .conftest import KAFKA_STATEMENT, POSTGRES_STATEMENT


def _confirm(baseline):
    baseline.run()
    response = baseline.client.post(
        "/api/baseline/review",
        json={"items": [], "confirm": True},
        headers=baseline.headers,
    )
    assert response.status_code == 200, response.text
    return baseline.board()


def _free_point(board):
    taken = {(t["q"], t["r"]) for t in board["tiles"]}
    for q in range(-6, 7):
        for r in range(-6, 7):
            if (q, r) not in taken and abs(q + r) <= 6:
                return q, r
    raise AssertionError("no free point")


def _spec(q, r, **fields):
    body = {
        "title": "Storage",
        "description": "Postgres storage and persistence",
        "biome": "mare",
        "pawn_set": "barche",
        "color": "verde abete",
        "q": q,
        "r": r,
        "sources": {
            "confluence_pages": [],
            "jira_epics": [],
            "jira_components": [],
            "jira_labels": ["db"],
            "repo_paths": [],
        },
    }
    body.update(fields)
    return body


def _create(baseline, body):
    return baseline.client.post("/api/tiles", json=body, headers=baseline.headers)


def _delete(baseline, tile_id):
    return baseline.client.delete(f"/api/tiles/{tile_id}", headers=baseline.headers)


def _tile_id(pg, title):
    return str(pg.rows("SELECT id FROM tiles WHERE title = :t", t=title)[0]["id"])


def _decisions(baseline):
    return {d["statement"]: d for d in baseline.board()["decisions"]}


def _pending(baseline):
    response = baseline.client.get("/api/transitions/pending", headers=baseline.headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _events(pg, type_):
    return pg.rows("SELECT seq, payload FROM events WHERE type = :t ORDER BY seq", t=type_)


def _delete_and_wait(baseline, tile_id):
    response = _delete(baseline, tile_id)
    assert response.status_code == 200, response.text
    job_id = response.json()["job_id"]
    assert job_id is not None
    assert baseline.wait(job_id)["status"] == "done"
    return response


def test_t16_a1_crea_la_tile_nel_punto_scelto_con_i_campi_dell_editor(baseline):
    board = _confirm(baseline)
    q, r = _free_point(board)
    response = _create(baseline, _spec(q, r, title="Storage", color="avorio"))
    assert response.status_code in (200, 201), response.text
    created = response.json()
    assert created["id"]
    assert (created["q"], created["r"]) == (q, r)
    after = {t["id"]: t for t in baseline.board()["tiles"]}
    tile = after[created["id"]]
    assert (tile["q"], tile["r"]) == (q, r)
    assert tile["title"] == "Storage"
    assert tile["biome"] == "mare"
    assert tile["pawn_set"] == "barche"
    assert tile["color"] == "avorio"
    assert len(after) == len(board["tiles"]) + 1


def test_t16_a1_scrive_un_solo_fatto_tile_created_e_un_passo_in_timeline(baseline, pg):
    board = _confirm(baseline)
    q, r = _free_point(board)
    created = _create(baseline, _spec(q, r)).json()
    rows = _events(pg, "tile_created")
    assert len(rows) == len(board["tiles"]) + 1
    assert str(rows[-1]["payload"]["tile"]["id"]) == created["id"]
    steps = baseline.board()["steps"]
    assert len(steps) == len(board["steps"]) + 1
    assert steps[-1]["type"] == "tile_created"


def test_t16_a1_la_nuova_tile_non_sposta_le_pedine_esistenti(baseline):
    board = _confirm(baseline)
    before = {d["id"]: (d["tile_id"], d["slot"]) for d in board["decisions"]}
    q, r = _free_point(board)
    assert _create(baseline, _spec(q, r)).status_code in (200, 201)
    after = {d["id"]: (d["tile_id"], d["slot"]) for d in baseline.board()["decisions"]}
    assert after == before


def test_t16_a1_titolo_o_descrizione_vuoti_risultano_422_e_non_scrivono(baseline, pg):
    board = _confirm(baseline)
    q, r = _free_point(board)
    events = pg.count("events")
    for field in ("title", "description"):
        response = _create(baseline, _spec(q, r, **{field: ""}))
        assert response.status_code == 422
        assert response.json()["error"] == "validation_error"
    assert pg.count("events") == events
    assert len(baseline.board()["tiles"]) == len(board["tiles"])


def test_t16_a4_posizione_occupata_risponde_409_position_taken_e_non_scrive(baseline, pg):
    board = _confirm(baseline)
    taken = board["tiles"][0]
    events = pg.count("events")
    response = _create(baseline, _spec(taken["q"], taken["r"]))
    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "position_taken"
    assert body["message"]
    assert pg.count("events") == events
    assert len(baseline.board()["tiles"]) == len(board["tiles"])


def test_t16_a4_fuori_dal_piano_risponde_422_validation_error_e_non_scrive(baseline, pg):
    board = _confirm(baseline)
    events = pg.count("events")
    for q, r in ((12, 12), (7, 6), (13, 0), (-12, -1)):
        response = _create(baseline, _spec(q, r))
        assert response.status_code == 422, (q, r)
        body = response.json()
        assert body["error"] == "validation_error"
        assert body["message"]
    assert pg.count("events") == events
    assert len(baseline.board()["tiles"]) == len(board["tiles"])


def test_t16_a2_cancellare_risponde_job_id_e_scrive_tile_deleted(baseline, pg):
    board = _confirm(baseline)
    tile = _tile_id(pg, "Data model")
    response = _delete(baseline, tile)
    assert response.status_code == 200, response.text
    assert response.json()["job_id"]
    rows = _events(pg, "tile_deleted")
    assert len(rows) == 1
    assert str(rows[0]["payload"]["tile_id"]) == tile
    assert tile not in {t["id"] for t in baseline.board()["tiles"]}
    assert len(baseline.board()["tiles"]) == len(board["tiles"]) - 1


def test_t16_a2_le_pedine_della_tile_cancellata_passano_in_other(baseline, pg):
    _confirm(baseline)
    tile = _tile_id(pg, "Data model")
    postgres = _decisions(baseline)[POSTGRES_STATEMENT]
    assert postgres["tile_id"] == tile
    response = _delete(baseline, tile)
    assert response.status_code == 200
    moved = _decisions(baseline)[POSTGRES_STATEMENT]
    assert moved["tile_id"] is None


def test_t16_a2_dopo_il_job_la_pedina_ha_la_tile_proposta_da_confermare(baseline, pg):
    board = _confirm(baseline)
    q, r = _free_point(board)
    storage = _create(baseline, _spec(q, r)).json()["id"]
    tile = _tile_id(pg, "Data model")
    postgres = _decisions(baseline)[POSTGRES_STATEMENT]
    _delete_and_wait(baseline, tile)
    proposals = {p["decision_id"]: p for p in _pending(baseline)}
    assert proposals[postgres["id"]]["new_tile_id"] == storage
    row = pg.rows(
        "SELECT tile_id, pending_tile_id, needs_reassign, open_transition_id "
        "FROM decisions WHERE id = :i",
        i=postgres["id"],
    )[0]
    assert row["open_transition_id"] is not None
    assert row["tile_id"] is None
    assert str(row["pending_tile_id"]) == storage
    assert row["needs_reassign"] is False
    assert _decisions(baseline)[POSTGRES_STATEMENT]["tile_id"] is None


def test_t16_a2_la_proposta_e_una_transizione_confirms_a_stato_invariato(baseline, pg):
    board = _confirm(baseline)
    q, r = _free_point(board)
    _create(baseline, _spec(q, r))
    postgres = _decisions(baseline)[POSTGRES_STATEMENT]
    _delete_and_wait(baseline, _tile_id(pg, "Data model"))
    item = next(p for p in _pending(baseline) if p["decision_id"] == postgres["id"])
    assert item["relation"] == "confirms"
    assert item["from_state"] == item["to_state"] == postgres["state"]


def test_t16_a2_senza_tile_adatta_la_pedina_resta_in_other_senza_proposta(baseline, pg):
    _confirm(baseline)
    tile = _tile_id(pg, "Architecture")
    kafka = _decisions(baseline)[KAFKA_STATEMENT]
    assert kafka["tile_id"] == tile
    _delete_and_wait(baseline, tile)
    after = _decisions(baseline)[KAFKA_STATEMENT]
    assert after["tile_id"] is None
    assert all(p["decision_id"] != kafka["id"] for p in _pending(baseline))
    row = pg.rows(
        "SELECT pending_tile_id, needs_reassign, open_transition_id FROM decisions WHERE id = :i",
        i=kafka["id"],
    )[0]
    assert row["pending_tile_id"] is None
    assert row["open_transition_id"] is None
    assert row["needs_reassign"] is False


def test_t16_a2_il_job_non_crea_tile_e_non_tocca_le_altre_pedine(baseline, pg):
    board = _confirm(baseline)
    tiles_before = len(board["tiles"])
    other = {
        d["id"]: d["tile_id"]
        for d in board["decisions"]
        if d["tile_id"] != _tile_id(pg, "Data model")
    }
    _delete_and_wait(baseline, _tile_id(pg, "Data model"))
    after = baseline.board()
    assert len(after["tiles"]) == tiles_before - 1
    assert len(_events(pg, "tile_created")) == tiles_before
    assert {d["id"]: d["tile_id"] for d in after["decisions"] if d["id"] in other} == other


def test_t16_a2_cancellare_una_tile_gia_cancellata_o_inesistente_risponde_404(baseline, pg):
    _confirm(baseline)
    tile = _tile_id(pg, "Data model")
    _delete_and_wait(baseline, tile)
    events = pg.count("events")
    again = _delete(baseline, tile)
    assert again.status_code == 404
    assert again.json()["error"] == "not_found"
    missing = _delete(baseline, "00000000-0000-4000-8000-000000000000")
    assert missing.status_code == 404
    assert pg.count("events") == events


def test_t16_a2_la_cancellazione_si_vede_come_passo_nella_timeline(baseline, pg):
    board = _confirm(baseline)
    _delete(baseline, _tile_id(pg, "Data model"))
    steps = baseline.board()["steps"]
    assert len(steps) >= len(board["steps"]) + 1
    assert "tile_deleted" in [s["type"] for s in steps]


def test_t16_a2_il_job_di_riassegnazione_termina_e_non_resta_in_coda(baseline, pg):
    _confirm(baseline)
    _delete_and_wait(baseline, _tile_id(pg, "Data model"))
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        rows = pg.rows("SELECT status FROM jobs WHERE type = 'reassign_tiles'")
        if rows and all(r["status"] == "done" for r in rows):
            return
        time.sleep(0.2)
    raise AssertionError("reassign_tiles did not finish")
