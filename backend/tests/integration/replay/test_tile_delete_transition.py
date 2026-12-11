import time

from .conftest import POSTGRES_STATEMENT, Stack


def _pending(stack: Stack):
    response = stack.client.get("/api/transitions/pending", headers=stack.headers)
    assert response.status_code == 200, response.text
    return response.json()["items"]


def _challenged(stack: Stack):
    stack.activate()
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    items = _pending(stack)
    assert len(items) == 1
    return items[0]


def _storage(q, r):
    return {
        "title": "Storage",
        "description": "Postgres database storage",
        "biome": "mare",
        "pawn_set": "barche",
        "color": "avorio",
        "q": q,
        "r": r,
        "sources": {
            "confluence_pages": [],
            "jira_epics": [],
            "jira_components": [],
            "jira_labels": [],
            "repo_paths": [],
        },
    }


def _free_point(board):
    taken = {(t["q"], t["r"]) for t in board["tiles"]}
    for q in range(-6, 7):
        for r in range(-6, 7):
            if (q, r) not in taken and abs(q + r) <= 6:
                return q, r
    raise AssertionError("no free point")


def _wait_reassign(pg):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        rows = pg.rows("SELECT status FROM jobs WHERE type = 'reassign_tiles'")
        if rows and all(r["status"] in ("done", "failed") for r in rows):
            assert all(r["status"] == "done" for r in rows)
            return
        time.sleep(0.2)
    raise AssertionError("reassign_tiles did not finish")


def test_t16_a5_pedina_con_transizione_aperta_nella_tile_cancellata_riceve_la_proposta_dopo_la_revisione(
    stack, pg
):
    item = _challenged(stack)
    board = stack.board()
    q, r = _free_point(board)
    created = stack.client.post("/api/tiles", json=_storage(q, r), headers=stack.headers)
    assert created.status_code in (200, 201), created.text
    storage = created.json()["id"]
    decision = stack.postgres()
    tile = decision["tile_id"]
    assert tile

    deleted = stack.client.delete(f"/api/tiles/{tile}", headers=stack.headers)
    assert deleted.status_code == 200, deleted.text
    assert stack.wait(deleted.json()["job_id"])["status"] == "done"

    open_item = next(p for p in _pending(stack) if p["decision_id"] == decision["id"])
    assert open_item["transition_id"] == item["transition_id"]
    assert open_item["new_tile_id"] is None
    assert stack.postgres()["tile_id"] is None

    review = stack.client.post(
        f"/api/transitions/{item['transition_id']}/review",
        json={"outcome": "confirmed", "expected_seq": open_item["last_seq"]},
        headers=stack.headers,
    )
    assert review.status_code == 200, review.text
    _wait_reassign(pg)

    proposals = {p["decision_id"]: p for p in _pending(stack)}
    assert proposals[decision["id"]]["new_tile_id"] == storage
    row = pg.rows(
        "SELECT tile_id, pending_tile_id, needs_reassign FROM decisions WHERE id = :i",
        i=decision["id"],
    )[0]
    assert row["tile_id"] is None
    assert str(row["pending_tile_id"]) == storage
    assert row["needs_reassign"] is False


def test_t16_a5_la_pedina_con_transizione_aperta_resta_ferma_finche_non_e_rivista(stack, pg):
    item = _challenged(stack)
    decision = stack.postgres()
    q, r = _free_point(stack.board())
    stack.client.post("/api/tiles", json=_storage(q, r), headers=stack.headers)
    deleted = stack.client.delete(f"/api/tiles/{decision['tile_id']}", headers=stack.headers)
    assert stack.wait(deleted.json()["job_id"])["status"] == "done"
    row = pg.rows(
        "SELECT open_transition_id, pending_tile_id, needs_reassign FROM decisions WHERE id = :i",
        i=decision["id"],
    )[0]
    assert str(row["open_transition_id"]) == item["transition_id"]
    assert row["pending_tile_id"] is None
    assert row["needs_reassign"] is True
