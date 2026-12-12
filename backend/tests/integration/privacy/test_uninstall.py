from .conftest import tenant_rows

CORE_TABLES = (
    "boards",
    "tiles",
    "events",
    "raw_events",
    "decisions",
    "jobs",
    "account_refs",
    "mcp_tokens",
    "link_map",
    "spend",
)


def test_t19_a1_la_disinstallazione_cancella_ogni_dato_del_sito(client, pg, headers_a, populated):
    for table in CORE_TABLES:
        assert populated.before_a[table] > 0, table
    assert populated.before_a["tenants"] == 1

    response = client.post("/forge/uninstalled", json={}, headers=headers_a)

    assert 200 <= response.status_code < 300, response.text
    after = tenant_rows(pg, populated.tenant_a)
    assert all(count == 0 for count in after.values()), after
    assert (
        pg.rows("SELECT count(*) AS n FROM boards WHERE id = :b", b=populated.board_a)[0]["n"] == 0
    )


def test_t19_a1_il_token_del_repository_non_resta_nel_backend(client, pg, headers_a, populated):
    assert pg.rows(
        "SELECT repo_token_encrypted FROM boards WHERE tenant_id = :t", t=populated.tenant_a
    )[0]["repo_token_encrypted"]

    response = client.post("/forge/uninstalled", json={}, headers=headers_a)

    assert 200 <= response.status_code < 300
    assert pg.rows("SELECT * FROM boards WHERE tenant_id = :t", t=populated.tenant_a) == []


def test_t19_a1_la_disinstallazione_non_tocca_i_dati_di_un_altro_sito(
    client, pg, headers_a, populated
):
    seeded = ("boards", "tiles", "events")
    assert all(populated.before_b[name] > 0 for name in seeded)

    response = client.post("/forge/uninstalled", json={}, headers=headers_a)

    assert 200 <= response.status_code < 300
    assert tenant_rows(pg, populated.tenant_b) == populated.before_b


def test_t19_a1_fit_non_valido_risponde_401_e_non_cancella_nulla(client, pg, populated):
    response = client.post(
        "/forge/uninstalled", json={}, headers={"authorization": "Bearer not-a-valid-fit"}
    )

    assert response.status_code == 401
    assert response.json()["error"] == "invalid_fit"
    assert tenant_rows(pg, populated.tenant_a) == populated.before_a
    assert tenant_rows(pg, populated.tenant_b) == populated.before_b


def test_t19_a1_senza_authorization_risponde_401_e_non_cancella_nulla(client, pg, populated):
    response = client.post("/forge/uninstalled", json={})

    assert response.status_code == 401
    assert response.json()["error"] == "invalid_fit"
    assert tenant_rows(pg, populated.tenant_a) == populated.before_a
