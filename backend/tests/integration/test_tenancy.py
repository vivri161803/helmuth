from .data import OTHER_REPO_URL, OTHER_VALID_TOKEN, VALID_TOKEN


def test_T1_A5_un_sito_non_vede_la_board_di_un_altro(client, headers_a, headers_b, board_body):
    created = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert created.status_code in (200, 201)

    response = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_b)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "none"
    assert body["board_project_key"] is None
    assert not body.get("tiles")
    assert VALID_TOKEN not in response.text


def test_T1_A5_due_siti_hanno_ciascuno_la_propria_board_senza_mescolare_dati(
    client, pg, headers_a, headers_b, board_body
):
    first = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    second = client.post(
        "/api/setup/board",
        json=board_body(token=OTHER_VALID_TOKEN, project_key="HELM", repository_url=OTHER_REPO_URL),
        headers=headers_b,
    )
    assert first.status_code in (200, 201)
    assert second.status_code in (200, 201)
    assert first.json()["board_id"] != second.json()["board_id"]

    read_a = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_a)
    read_b = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_b)
    assert read_a.json()["board"]["id"] == first.json()["board_id"]
    assert read_b.json()["board"]["id"] == second.json()["board_id"]
    assert len(read_a.json()["tiles"]) == 7
    assert len(read_b.json()["tiles"]) == 7
    tiles_a = {t["id"] for t in read_a.json()["tiles"]}
    tiles_b = {t["id"] for t in read_b.json()["tiles"]}
    assert tiles_a.isdisjoint(tiles_b)
    assert OTHER_VALID_TOKEN not in read_a.text
    assert VALID_TOKEN not in read_b.text

    assert pg.count("tenants") == 2
    boards = pg.rows("SELECT id, tenant_id, repo_workspace FROM boards ORDER BY repo_workspace")
    assert [b["repo_workspace"] for b in boards] == ["acme", "globex"]
    assert boards[0]["tenant_id"] != boards[1]["tenant_id"]
    events = pg.rows("SELECT board_id, tenant_id, count(*) AS n FROM events GROUP BY 1, 2")
    assert len(events) == 2
    assert all(e["n"] == 8 for e in events)
    assert {(e["board_id"], e["tenant_id"]) for e in events} == {
        (b["id"], b["tenant_id"]) for b in boards
    }
