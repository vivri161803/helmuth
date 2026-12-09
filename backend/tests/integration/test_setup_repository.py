from .data import DEFAULT_TILES, OTHER_VALID_TOKEN, REPO_URL, VALID_TOKEN

INVALID_TOKEN = "bb-token-rejected"


def test_T1_A1_sito_senza_board_risponde_none(client, headers_a):
    response = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_a)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "none"
    assert body["board_project_key"] is None
    assert body["job"] is None


def test_T1_A2_token_non_valido_verify_risponde_400_e_non_salva_nulla(client, pg, headers_a):
    response = client.post(
        "/api/setup/repository/verify",
        json={"repository_url": REPO_URL, "token": INVALID_TOKEN},
        headers=headers_a,
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error"] == "invalid_repo_token"
    assert set(body) == {"error", "message", "detail"}
    assert INVALID_TOKEN not in response.text
    assert pg.count("boards") == 0
    assert pg.count("tiles") == 0
    assert pg.count("events") == 0
    assert INVALID_TOKEN not in pg.dump_text()


def test_T1_A2_token_non_valido_setup_board_rifiutato_senza_scrivere(
    client, pg, headers_a, board_body
):
    response = client.post(
        "/api/setup/board", json=board_body(token=INVALID_TOKEN), headers=headers_a
    )
    assert response.status_code == 400
    assert response.json()["error"] == "invalid_repo_token"
    assert pg.count("boards") == 0
    assert pg.count("events") == 0
    assert INVALID_TOKEN not in pg.dump_text()


def test_T1_A2_verify_valido_restituisce_repository_e_non_salva_nulla(
    client, pg, headers_a, fake_bitbucket
):
    response = client.post(
        "/api/setup/repository/verify",
        json={"repository_url": REPO_URL, "token": VALID_TOKEN},
        headers=headers_a,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["workspace"] == "acme"
    assert body["slug"] == "widgets"
    assert body["name"] == "Widgets"
    assert VALID_TOKEN not in response.text
    assert pg.count("boards") == 0
    assert pg.count("events") == 0
    assert VALID_TOKEN not in pg.dump_text()
    assert any(
        call.headers.get("authorization") == f"Bearer {VALID_TOKEN}"
        for call in fake_bitbucket.calls
    )


def test_T1_A3_crea_board_in_bozza_con_le_7_tile_e_token_cifrato(client, pg, headers_a, board_body):
    created = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert created.status_code in (200, 201)
    assert "board_id" in created.json()
    assert VALID_TOKEN not in created.text

    boards = pg.rows("SELECT * FROM boards")
    assert len(boards) == 1
    board = boards[0]
    assert board["status"] == "draft"
    assert board["jira_project_key"] == "HELM"
    assert board["repo_workspace"] == "acme"
    assert board["repo_slug"] == "widgets"
    assert board["repo_token_encrypted"]
    assert VALID_TOKEN not in str(board["repo_token_encrypted"])

    events = pg.rows("SELECT type, seq FROM events ORDER BY seq")
    assert [e["type"] for e in events] == ["board_created"] + ["tile_created"] * 7
    assert [e["seq"] for e in events] == list(range(1, 9))
    assert pg.rows("SELECT last_seq FROM boards")[0]["last_seq"] == 8
    assert pg.count("tiles") == 7
    assert (
        VALID_TOKEN not in pg.rows("SELECT string_agg(payload::text, '') AS p FROM events")[0]["p"]
    )


def test_T1_A3_get_board_in_bozza_porta_le_7_tile_nelle_posizioni_senza_token(
    client, headers_a, board_body
):
    created = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert created.status_code in (200, 201)
    response = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_a)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "draft"
    assert body["board"]["jira_project_key"] == "HELM"
    assert {(t["title"], t["q"], t["r"]) for t in body["tiles"]} == {
        (title, q, r) for title, _, _, _, _, q, r in DEFAULT_TILES
    }
    assert len(body["tiles"]) == 7
    assert VALID_TOKEN not in response.text
    assert "repo_token_encrypted" not in response.text


def test_T1_A4_seconda_board_nello_stesso_sito_rifiutata_con_board_exists(
    client, pg, headers_a, board_body
):
    first = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert first.status_code in (200, 201)
    for project_key in ("HELM", "OTHER"):
        second = client.post(
            "/api/setup/board",
            json=board_body(token=OTHER_VALID_TOKEN, project_key=project_key),
            headers=headers_a,
        )
        assert second.status_code == 409
        body = second.json()
        assert body["error"] == "board_exists"
        assert set(body) == {"error", "message", "detail"}
        assert OTHER_VALID_TOKEN not in second.text
    assert pg.count("boards") == 1
    assert pg.count("tiles") == 7
    assert pg.count("events") == 8


def test_T1_A4_altro_progetto_riceve_il_rimando_al_progetto_della_board(
    client, headers_a, board_body
):
    client.post("/api/setup/board", json=board_body(), headers=headers_a)
    response = client.get("/api/board", params={"projectKey": "OTHER"}, headers=headers_a)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "other_project"
    assert body["board_project_key"] == "HELM"
    assert "tiles" not in body or not body["tiles"]
    assert VALID_TOKEN not in response.text
