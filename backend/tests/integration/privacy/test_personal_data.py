import datetime as dt

from .conftest import CLOSED_ID, OPEN_ID, USER_TOKEN, run_async, seed_accounts

DELETED = "deleted-account"


def _report(pg, tenant_id):
    from helmuth.services.personal_data import report

    return run_async(pg, lambda engine: report(engine, tenant_id, USER_TOKEN))


def _refresh(populated, headers):
    response = populated.stack.client.post("/api/refresh", headers=headers)
    assert response.status_code == 200, response.text
    return populated.stack.wait(response.json()["job_id"])


def _refresh_headers(populated):
    return {**populated.stack.system_headers, "x-forge-oauth-user": USER_TOKEN}


def _set_reported(pg, tenant_id, moment):
    pg.rows(
        "UPDATE tenants SET personal_data_reported_at = :m WHERE id = :t RETURNING id",
        m=moment,
        t=tenant_id,
    )


def _reported_at(pg, tenant_id):
    return pg.rows("SELECT personal_data_reported_at AS r FROM tenants WHERE id = :t", t=tenant_id)[
        0
    ]["r"]


def _assert_anonymized(pg, populated):
    tenant = populated.tenant_a
    events = pg.rows("SELECT actor, payload::text AS p FROM events WHERE tenant_id = :t", t=tenant)
    assert all(row["actor"] != CLOSED_ID for row in events)
    assert all(CLOSED_ID not in row["p"] for row in events)
    assert any(row["actor"] == DELETED for row in events)
    assert any(row["actor"] == OPEN_ID for row in events)
    assert any(OPEN_ID in row["p"] for row in events)
    seeded = pg.rows(
        "SELECT payload::text AS p FROM events WHERE tenant_id = :t AND payload ? 'seeded_by'",
        t=tenant,
    )
    assert len(seeded) == 1
    assert DELETED in seeded[0]["p"]
    raw = pg.rows("SELECT payload::text AS p FROM raw_events WHERE tenant_id = :t", t=tenant)
    assert all(CLOSED_ID not in row["p"] for row in raw)
    assert any(DELETED in row["p"] for row in raw)
    assert any(OPEN_ID in row["p"] for row in raw)
    links = pg.rows(
        "SELECT from_ref, to_ref FROM link_map WHERE tenant_id = :t",
        t=tenant,
    )
    assert all(CLOSED_ID not in row["from_ref"] + row["to_ref"] for row in links)
    assert any(row["from_ref"] == f"atlassian:user:{DELETED}" for row in links)
    assert any(row["from_ref"] == f"atlassian:user:{OPEN_ID}" for row in links)
    refs = {
        row["account_id"]: row["closed_at"]
        for row in pg.rows(
            "SELECT account_id, closed_at FROM account_refs WHERE tenant_id = :t", t=tenant
        )
    }
    assert refs[CLOSED_ID] is not None
    assert refs[OPEN_ID] is None


def test_t19_a3_il_replay_sostituisce_l_account_chiuso_con_deleted_account(
    populated, pg, reporting
):
    seed_accounts(pg, populated.tenant_a)
    reporting.closed = {CLOSED_ID}
    _set_reported(pg, populated.tenant_a, None)

    job = _refresh(populated, _refresh_headers(populated))

    assert job["status"] == "done", job
    assert CLOSED_ID in reporting.reported_ids()
    _assert_anonymized(pg, populated)


def test_t19_a3_report_anonimizza_fatti_prove_eventi_e_collegamenti(populated, pg, reporting):
    seed_accounts(pg, populated.tenant_a)
    reporting.closed = {CLOSED_ID}

    _report(pg, populated.tenant_a)

    _assert_anonymized(pg, populated)


def test_t19_a3_report_non_tocca_i_dati_degli_altri_siti(populated, pg, reporting):
    seed_accounts(pg, populated.tenant_a)
    before = pg.rows(
        "SELECT actor, payload::text AS p FROM events WHERE tenant_id = :t ORDER BY seq, id",
        t=populated.tenant_b,
    )
    reporting.closed = {CLOSED_ID}

    _report(pg, populated.tenant_a)

    after = pg.rows(
        "SELECT actor, payload::text AS p FROM events WHERE tenant_id = :t ORDER BY seq, id",
        t=populated.tenant_b,
    )
    assert after == before
    assert reporting.reported_ids().count(CLOSED_ID) >= 1


def test_t19_a3_report_usa_il_token_dell_utente_e_l_endpoint_dei_dati_personali(
    populated, pg, reporting
):
    seed_accounts(pg, populated.tenant_a)

    _report(pg, populated.tenant_a)

    assert reporting.calls
    for call in reporting.calls:
        assert str(call.url).startswith("https://api.atlassian.com/app/report-accounts/")
        assert call.method == "POST"
        assert call.headers["authorization"] == f"Bearer {USER_TOKEN}"
    sent = reporting.reported_ids()
    assert CLOSED_ID in sent and OPEN_ID in sent
    for body in reporting.bodies():
        assert all(item["accountId"] and item["updatedAt"] for item in body["accounts"])


def test_t19_a3_report_senza_account_chiusi_non_cambia_i_dati(populated, pg, reporting):
    seed_accounts(pg, populated.tenant_a)
    before = pg.rows(
        "SELECT actor, payload::text AS p FROM events WHERE tenant_id = :t ORDER BY seq",
        t=populated.tenant_a,
    )

    _report(pg, populated.tenant_a)

    after = pg.rows(
        "SELECT actor, payload::text AS p FROM events WHERE tenant_id = :t ORDER BY seq",
        t=populated.tenant_a,
    )
    assert after == before
    closed = pg.rows(
        "SELECT count(*) AS n FROM account_refs WHERE tenant_id = :t AND closed_at IS NOT NULL",
        t=populated.tenant_a,
    )
    assert closed[0]["n"] == 0


def test_t19_a3_report_invia_gli_account_a_blocchi_da_90(populated, pg, reporting):
    for number in range(200):
        pg.rows(
            "INSERT INTO account_refs (tenant_id, account_id, last_seen_at) "
            "VALUES (:t, :a, now()) RETURNING id",
            t=populated.tenant_a,
            a=f"bulk-{number}",
        )
    total = pg.rows(
        "SELECT count(*) AS n FROM account_refs WHERE tenant_id = :t", t=populated.tenant_a
    )[0]["n"]

    _report(pg, populated.tenant_a)

    sizes = [len(body["accounts"]) for body in reporting.bodies()]
    assert max(sizes) <= 90
    assert len(sizes) >= 3
    sent = reporting.reported_ids()
    assert len(set(sent)) == total
    assert {f"bulk-{n}" for n in range(200)} <= set(sent)


def test_t19_a3_report_aggiorna_la_data_dell_ultima_segnalazione(populated, pg, reporting):
    _set_reported(pg, populated.tenant_a, None)
    started = dt.datetime.now(dt.UTC)

    _report(pg, populated.tenant_a)

    assert _reported_at(pg, populated.tenant_a) >= started


def test_t19_a3_il_replay_segnala_se_la_data_e_nulla(populated, pg, reporting):
    _set_reported(pg, populated.tenant_a, None)

    job = _refresh(populated, _refresh_headers(populated))

    assert job["status"] == "done", job
    assert reporting.calls
    assert _reported_at(pg, populated.tenant_a) is not None


def test_t19_a3_il_replay_segnala_se_l_ultima_data_e_piu_vecchia_di_7_giorni(
    populated, pg, reporting
):
    old = dt.datetime.now(dt.UTC) - dt.timedelta(days=8)
    _set_reported(pg, populated.tenant_a, old)

    job = _refresh(populated, _refresh_headers(populated))

    assert job["status"] == "done", job
    assert reporting.calls
    assert _reported_at(pg, populated.tenant_a) > old + dt.timedelta(days=7)


def test_t19_a3_il_replay_non_segnala_se_l_ultima_data_e_recente(populated, pg, reporting):
    recent = dt.datetime.now(dt.UTC) - dt.timedelta(days=2)
    _set_reported(pg, populated.tenant_a, recent)

    job = _refresh(populated, _refresh_headers(populated))

    assert job["status"] == "done", job
    assert reporting.calls == []
    assert _reported_at(pg, populated.tenant_a) == recent


def test_t19_a3_il_replay_segnala_una_sola_volta_per_esecuzione(populated, pg, reporting):
    _set_reported(pg, populated.tenant_a, None)
    _refresh(populated, _refresh_headers(populated))
    first = len(reporting.calls)
    assert first >= 1

    _refresh(populated, _refresh_headers(populated))

    assert len(reporting.calls) == first
