import datetime as dt
from typing import Any

from helmuth.demo.scenario import load_scenario, shifted_to

PLANTED = "Kafka topics are replaced. We adopt MongoDB for the invoice events."


def _demo_shift() -> dt.timedelta:
    raw = load_scenario()
    shifted = shifted_to(raw, dt.datetime.now(dt.UTC).date())
    before = raw["issues"][0]["created_at"]
    after = shifted["issues"][0]["created_at"]
    return dt.datetime.fromisoformat(after.replace("Z", "+00:00")) - dt.datetime.fromisoformat(
        before.replace("Z", "+00:00")
    )


def _bitbucket_rows(pg: Any) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, kind, external_id, occurred_at, processed_at FROM raw_events "
        "WHERE source = 'bitbucket' ORDER BY kind, external_id"
    )


def _confirm_and_refresh(demo: Any) -> dict[str, Any]:
    response = demo.client.post(
        "/api/baseline/review",
        json={"items": [], "confirm": True},
        headers=demo.system_headers,
    )
    assert response.status_code == 200, response.text
    assert demo.wait(response.json()["job_id"])["status"] == "done"
    refreshed = demo.client.post("/api/refresh", headers=demo.system_headers)
    assert refreshed.status_code == 200, refreshed.text
    return demo.wait(refreshed.json()["job_id"])


def _plant_drift(pg: Any) -> None:
    pg.rows(
        "UPDATE raw_events SET payload = jsonb_set(payload, '{description}', "
        "to_jsonb(CAST(:text AS text))) "
        "WHERE source = 'bitbucket' AND kind = 'pull_request' AND external_id = 'PR1' "
        "RETURNING id",
        text=PLANTED,
    )


def test_T9_A4_aggiorna_elabora_gli_eventi_bitbucket_preparati_senza_chiamare_bitbucket(
    demo, demo_sources, demo_judge, fake_bitbucket, pg, scenario
):
    demo.run_all()
    prepared = _bitbucket_rows(pg)
    assert prepared
    assert all(row["processed_at"] is None for row in prepared)

    job = _confirm_and_refresh(demo)

    assert job["status"] == "done", job
    assert fake_bitbucket.calls == []
    after = _bitbucket_rows(pg)
    assert all(row["processed_at"] is not None for row in after)
    assert [(r["id"], r["kind"], r["external_id"], r["occurred_at"]) for r in after] == [
        (r["id"], r["kind"], r["external_id"], r["occurred_at"]) for r in prepared
    ]


def test_T9_A4_la_transizione_prende_la_data_simulata_degli_eventi_bitbucket(
    demo, demo_sources, demo_judge, fake_bitbucket, pg
):
    demo.run_all()
    _plant_drift(pg)

    job = _confirm_and_refresh(demo)

    assert job["status"] == "done", job
    proposed = pg.rows("SELECT occurred_at, payload FROM events WHERE type = 'transition_proposed'")
    assert len(proposed) == 1
    opened = proposed[0]["occurred_at"]
    assert opened >= dt.datetime(2026, 1, 7, 11, tzinfo=dt.UTC) + _demo_shift()
    assert opened <= dt.datetime(2026, 1, 8, 10, tzinfo=dt.UTC) + _demo_shift()
    evidence = proposed[0]["payload"]["evidence"]
    assert evidence[0]["source"] == "bitbucket"
    assert evidence[0]["committed"] is True
    cited = {
        str(row["id"]): row["kind"]
        for row in pg.rows("SELECT id, kind FROM raw_events WHERE source = 'bitbucket'")
    }
    assert "pull_request" in {cited[raw_id] for raw_id in evidence[0]["raw_event_ids"]}
    assert fake_bitbucket.calls == []


def test_T9_A4_la_board_demo_non_scarica_bitbucket_nemmeno_al_secondo_aggiorna(
    demo, demo_sources, demo_judge, fake_bitbucket, pg
):
    demo.run_all()
    _confirm_and_refresh(demo)
    rows = pg.count("raw_events")

    response = demo.client.post("/api/refresh", headers=demo.system_headers)
    assert response.status_code == 200, response.text
    job = demo.wait(response.json()["job_id"])

    assert job["status"] == "done", job
    assert fake_bitbucket.calls == []
    assert pg.count("raw_events") == rows
    assert all(row["processed_at"] is not None for row in _bitbucket_rows(pg))
