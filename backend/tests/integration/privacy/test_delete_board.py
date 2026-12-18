import pytest

from helmuth.jobs import worker

from .conftest import USER_TOKEN, board_rows, tenant_rows


def _delete(populated, user_headers):
    return populated.stack.client.delete("/api/board", headers=user_headers)


def test_t19_a2_amministratore_cancella_la_board_e_i_suoi_dati(populated, pg, user_headers):
    assert sum(populated.before_a.values()) > 0
    before = board_rows(pg, populated.board_a)
    assert before["tiles"] > 0 and before["events"] > 0 and before["raw_events"] > 0
    assert before["decisions"] > 0 and before["link_map"] > 0

    response = _delete(populated, user_headers)

    assert 200 <= response.status_code < 300, response.text
    after = board_rows(pg, populated.board_a)
    assert all(count == 0 for count in after.values()), after
    read = populated.stack.client.get(
        "/api/board", params={"projectKey": "HELM"}, headers=user_headers
    )
    assert read.status_code == 200
    assert read.json()["status"] == "none"


def test_t19_a2_il_permesso_si_controlla_con_il_token_dell_utente(populated, jira, user_headers):
    response = _delete(populated, user_headers)

    assert 200 <= response.status_code < 300
    asked = [
        q for q in jira.permission_queries if q.headers["authorization"] == f"Bearer {USER_TOKEN}"
    ]
    assert asked
    params = dict(asked[-1].url.params)
    assert params["projectKey"] == "HELM"
    assert params["permissions"] == "ADMINISTER_PROJECTS"


def test_t19_a2_jira_e_confluence_restano_intatti(populated, jira, traffic, user_headers):
    mark = traffic.mark()

    response = _delete(populated, user_headers)

    assert 200 <= response.status_code < 300
    assert traffic.writes_since(mark) == []
    assert jira.created == []


def test_t19_a2_restano_il_tenant_e_il_limite_giornaliero_della_demo(populated, pg, user_headers):
    pg.rows(
        "UPDATE tenants SET demo_loaded_on = DATE '2026-03-04' WHERE id = :t RETURNING id",
        t=populated.tenant_a,
    )

    response = _delete(populated, user_headers)

    assert 200 <= response.status_code < 300
    row = pg.rows(
        "SELECT demo_loaded_on::text AS d FROM tenants WHERE id = :t", t=populated.tenant_a
    )
    assert row == [{"d": "2026-03-04"}]


def test_t19_a2_la_cancellazione_non_tocca_un_altro_sito(populated, pg, user_headers):
    response = _delete(populated, user_headers)

    assert 200 <= response.status_code < 300
    assert tenant_rows(pg, populated.tenant_b) == populated.before_b


def test_t19_a2_utente_senza_permesso_riceve_403_forbidden_e_i_dati_restano(
    populated, jira, pg, user_headers
):
    jira.admin = False

    response = _delete(populated, user_headers)

    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"
    assert tenant_rows(pg, populated.tenant_a) == populated.before_a


def test_t20_un_amministratore_di_jira_senza_permesso_sul_progetto_cancella_la_board(
    populated, jira, pg, user_headers
):
    jira.admin = False
    jira.jira_admin = True

    response = _delete(populated, user_headers)

    assert 200 <= response.status_code < 300
    asked = [dict(q.url.params)["permissions"] for q in jira.permission_queries]
    assert asked[-2:] == ["ADMINISTER_PROJECTS", "ADMINISTER"]


def test_t19_a2_senza_board_risponde_404_no_board(client, user_headers, jira):
    response = client.delete("/api/board", headers=user_headers)

    assert response.status_code == 404
    assert response.json()["error"] == "no_board"


@pytest.mark.parametrize("status", ["running", "queued"])
def test_t19_a2_con_un_job_in_corso_o_in_coda_risponde_409_invalid_state(
    populated, pg, user_headers, monkeypatch, status
):
    async def never_claim(engine):
        return None

    monkeypatch.setattr(worker, "_claim", never_claim)
    pg.rows(
        "INSERT INTO jobs (tenant_id, board_id, type, status, progress, params) "
        "VALUES (:t, :b, 'replay', :s, 0, CAST('{}' AS jsonb)) RETURNING id",
        t=populated.tenant_a,
        b=populated.board_a,
        s=status,
    )
    before = tenant_rows(pg, populated.tenant_a)

    response = _delete(populated, user_headers)

    assert response.status_code == 409
    assert response.json()["error"] == "invalid_state"
    assert tenant_rows(pg, populated.tenant_a) == before
