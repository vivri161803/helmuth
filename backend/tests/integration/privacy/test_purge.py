import datetime as dt

from .conftest import run_async, tenant_rows


def purge_inactive(engine, **kwargs):
    from helmuth.jobs.purge_inactive import purge_inactive as run

    return run(engine, **kwargs)


def _age(pg, tenant_id, days):
    moment = dt.datetime.now(dt.UTC) - dt.timedelta(days=days)
    pg.rows(
        "UPDATE tenants SET last_seen_at = :m WHERE id = :t RETURNING id", m=moment, t=tenant_id
    )


def test_t19_a4_with_purge_on_site_inactive_over_30_days_is_deleted(populated, pg, monkeypatch):
    monkeypatch.setenv("PURGE_INACTIVE_ENABLED", "true")
    _age(pg, populated.tenant_a, 31)
    _age(pg, populated.tenant_b, 1)

    purged = run_async(pg, lambda engine: purge_inactive(engine))

    assert purged == 1
    after = tenant_rows(pg, populated.tenant_a)
    assert all(count == 0 for count in after.values()), after


def test_t19_a4_active_sites_remain(populated, pg, monkeypatch):
    monkeypatch.setenv("PURGE_INACTIVE_ENABLED", "true")
    _age(pg, populated.tenant_a, 31)
    _age(pg, populated.tenant_b, 29)

    run_async(pg, lambda engine: purge_inactive(engine))

    assert tenant_rows(pg, populated.tenant_b) == populated.before_b


def test_t19_a4_with_purge_off_data_remains(populated, pg, monkeypatch):
    monkeypatch.setenv("PURGE_INACTIVE_ENABLED", "false")
    _age(pg, populated.tenant_a, 90)
    _age(pg, populated.tenant_b, 90)

    purged = run_async(pg, lambda engine: purge_inactive(engine))

    assert purged == 0
    assert tenant_rows(pg, populated.tenant_a) == populated.before_a
    assert tenant_rows(pg, populated.tenant_b) == populated.before_b


def test_t19_a4_without_setting_purge_is_off(populated, pg, monkeypatch):
    monkeypatch.delenv("PURGE_INACTIVE_ENABLED", raising=False)
    _age(pg, populated.tenant_a, 90)

    purged = run_async(pg, lambda engine: purge_inactive(engine))

    assert purged == 0
    assert tenant_rows(pg, populated.tenant_a) == populated.before_a


def test_t19_a4_reference_date_can_be_passed(populated, pg, monkeypatch):
    monkeypatch.setenv("PURGE_INACTIVE_ENABLED", "true")
    _age(pg, populated.tenant_a, 1)
    _age(pg, populated.tenant_b, 1)
    later = dt.datetime.now(dt.UTC) + dt.timedelta(days=40)

    purged = run_async(pg, lambda engine: purge_inactive(engine, now=later))

    assert purged == 2
