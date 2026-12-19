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


def test_T26_A2_move_to_free_spot_returns_tile_moved_step(baseline):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    response = _move(baseline, tile["id"], q, r)
    assert response.status_code == 200, response.text
    step = response.json()
    assert step["type"] == "tile_moved"
    assert [(t["id"], t["q"], t["r"]) for t in step["changed_tiles"]] == [(tile["id"], q, r)]


def test_T26_A2_board_returns_tile_at_new_spot_and_last_step(baseline):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    _move(baseline, tile["id"], q, r)
    for _ in range(2):
        after = baseline.board()
        assert _tiles(baseline)[tile["id"]] == (q, r)
        assert after["steps"][-1]["type"] == "tile_moved"


def test_T26_A2_writes_one_tile_moved_fact_with_one_move(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    q, r = _free_point(board)
    _move(baseline, tile["id"], q, r)
    rows = _events(pg, "tile_moved")
    assert len(rows) == 1
    moves = rows[0]["payload"]["moves"]
    assert [(str(m["tile_id"]), m["q"], m["r"]) for m in moves] == [(tile["id"], q, r)]


def test_T26_A2_pawns_stay_in_their_tile(baseline):
    board = _confirm(baseline)
    before = {d["id"]: (d["tile_id"], d["slot"]) for d in board["decisions"]}
    assert before
    tile = board["tiles"][0]
    q, r = _free_point(board)
    assert _move(baseline, tile["id"], q, r).status_code == 200
    after = {d["id"]: (d["tile_id"], d["slot"]) for d in baseline.board()["decisions"]}
    assert after == before


def test_T26_A3_swap_writes_one_fact_with_two_moves(baseline, pg):
    board = _confirm(baseline)
    a, b = board["tiles"][0], board["tiles"][1]
    response = _move(baseline, a["id"], b["q"], b["r"])
    assert response.status_code == 200, response.text
    rows = _events(pg, "tile_moved")
    assert len(rows) == 1
    moves = {str(m["tile_id"]): (m["q"], m["r"]) for m in rows[0]["payload"]["moves"]}
    assert moves == {a["id"]: (b["q"], b["r"]), b["id"]: (a["q"], a["r"])}


def test_T26_A3_swap_returns_one_step_with_two_changed_tiles(baseline):
    board = _confirm(baseline)
    a, b = board["tiles"][0], board["tiles"][1]
    step = _move(baseline, a["id"], b["q"], b["r"]).json()
    assert step["type"] == "tile_moved"
    assert {(t["id"], t["q"], t["r"]) for t in step["changed_tiles"]} == {
        (a["id"], b["q"], b["r"]),
        (b["id"], a["q"], a["r"]),
    }


def test_T26_A3_timeline_has_one_step_for_the_swap(baseline):
    board = _confirm(baseline)
    a, b = board["tiles"][0], board["tiles"][1]
    _move(baseline, a["id"], b["q"], b["r"])
    after = baseline.board()
    assert len(after["steps"]) == len(board["steps"]) + 1
    assert after["steps"][-1]["type"] == "tile_moved"
    assert _tiles(baseline)[a["id"]] == (b["q"], b["r"])
    assert _tiles(baseline)[b["id"]] == (a["q"], a["r"])


def test_T26_A5_off_the_plane_returns_422_validation_error_and_does_not_write(baseline, pg):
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


def test_T26_A5_sum_beyond_radius_returns_422(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    events = pg.count("events")
    response = _move(baseline, tile["id"], 7, 6)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert pg.count("events") == events


def test_T26_A5_to_own_spot_returns_422_and_does_not_write(baseline, pg):
    board = _confirm(baseline)
    tile = board["tiles"][0]
    events = pg.count("events")
    response = _move(baseline, tile["id"], tile["q"], tile["r"])
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
    assert pg.count("events") == events


def test_T26_A5_missing_tile_returns_404_not_found_and_does_not_write(baseline, pg):
    board = _confirm(baseline)
    q, r = _free_point(board)
    events = pg.count("events")
    response = _move(baseline, str(uuid4()), q, r)
    assert response.status_code == 404
    body = response.json()
    assert body["error"] == "not_found"
    assert body["message"]
    assert pg.count("events") == events


def test_T26_A5_deleted_tile_returns_404_not_found_and_does_not_write(baseline, pg):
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


def test_T26_A5_decision_stays_where_it_was_after_rejection(baseline):
    board = _confirm(baseline)
    before = {d["id"]: d["tile_id"] for d in board["decisions"]}
    _move(baseline, board["tiles"][0]["id"], 99, 99)
    assert {d["id"]: d["tile_id"] for d in baseline.board()["decisions"]} == before
