import asyncio
import datetime as dt
from typing import Any

from sqlalchemy.ext.asyncio import create_async_engine

from helmuth.jobs import worker
from helmuth.models.llm import ModelUnavailable

from .conftest import (
    BEFORE_TIME_ZERO,
    MARKER_KEY,
    PROJECT_KEY,
)


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, actor, decision_id, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _fact_count(pg: Any) -> int:
    return pg.count("events")


def _unprocessed(pg: Any) -> int:
    return int(pg.rows("SELECT count(*) AS n FROM raw_events WHERE processed_at IS NULL")[0]["n"])


def _comment_on_new_issue(
    stack: Any, key: str, comment: str, title: str = "Migrate to MongoDB"
) -> None:
    stack.jira.add_issue(key, title)
    stack.jira.comment(key, comment)


def _insert_running_replay(pg: Any, phase: str) -> str:
    board = pg.rows("SELECT id, tenant_id FROM boards")[0]
    return str(
        pg.rows(
            "INSERT INTO jobs (tenant_id, board_id, type, status, phase, progress, "
            "started_at, heartbeat_at, params) "
            "VALUES (:t, :b, 'replay', 'running', :p, 50, now(), now(), CAST('{}' AS jsonb)) "
            "RETURNING id",
            t=board["tenant_id"],
            b=board["id"],
            p=phase,
        )[0]["id"]
    )


def _recover_orphans(pg: Any) -> None:
    async def run() -> None:
        engine = create_async_engine(pg.url)
        try:
            await worker.recover_orphans(engine)
        finally:
            await engine.dispose()

    asyncio.run(run())


def _parse(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_T7_refresh_senza_board_risponde_404_no_board(client, headers_a, system_headers):
    response = client.post("/api/refresh", headers=system_headers)
    assert response.status_code == 404
    assert response.json()["error"] == "no_board"


def test_T7_refresh_con_board_in_bozza_risponde_409_invalid_state(stack, pg):
    response = stack.refresh()
    assert response.status_code == 409
    assert response.json()["error"] == "invalid_state"
    assert pg.count("jobs") == 0


def test_T7_la_conferma_della_baseline_accoda_il_replay_dal_tempo_zero(stack, pg):
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.extract_baseline()
    job_id = stack.confirm()["job_id"]
    assert job_id is not None
    job = stack.wait(job_id)
    assert job["type"] == "replay"
    assert job["status"] == "done"
    decision = stack.postgres()
    assert decision["pending_state"] == "challenged"
    assert stack.board()["pending_count"] == 1
    assert len(_events(pg, "transition_proposed")) == 1


def test_T7_aggiorna_avanza_la_data_dell_ultimo_aggiornamento(stack):
    stack.activate()
    first = stack.board()["board"]["last_refresh_at"]
    assert first is not None
    assert stack.run_refresh()["status"] == "done"
    second = stack.board()["board"]["last_refresh_at"]
    assert _parse(second) > _parse(first)


def test_T7_A1_commento_che_propone_mongodb_rende_la_pedina_contestata_da_confermare(stack, pg):
    stack.activate()
    assert stack.board()["pending_count"] == 0
    before = _fact_count(pg)
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    decision = stack.postgres()
    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    assert decision["state"] == "challenged"
    assert decision["pending_state"] == "challenged"
    assert decision["open_transition_id"] == str(proposed[0]["id"])
    assert stack.board()["pending_count"] == 1
    assert _fact_count(pg) > before


def test_T7_A1_la_transizione_porta_stato_di_partenza_prova_e_verdetto(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")

    stack.run_refresh()

    proposed = _events(pg, "transition_proposed")[0]
    payload = proposed["payload"]
    assert str(proposed["decision_id"]) == stack.postgres()["id"]
    assert payload["from_state"] == "confirmed"
    assert payload["to_state"] == "challenged"
    assert payload["relation"] == "challenges"
    assert payload["evidence"]
    evidence = payload["evidence"][0]
    assert evidence["source"] == "jira"
    assert "HELM-1" in evidence["ref"]
    assert evidence["nli"] == "contradict"
    assert evidence["committed"] is False
    assert evidence["proposes_alternative"] is False


def test_T7_A1_un_cambiamento_senza_decisioni_non_produce_fatti(stack, pg):
    stack.activate()
    before = _fact_count(pg)
    stack.jira.add_issue("HELM-1", "Fix the login button colour")
    stack.jira.comment("HELM-1", "Looks fine on my machine")

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert _fact_count(pg) == before
    assert stack.board()["pending_count"] == 0
    assert _unprocessed(pg) == 0


def test_T7_A2_chiusura_won_t_do_aggiunge_la_prova_e_riporta_a_confermata(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    opened = stack.postgres()["open_transition_id"]
    assert opened is not None

    stack.jira.close("HELM-1", "Won't Do")
    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert len(_events(pg, "transition_proposed")) == 1
    added = _events(pg, "evidence_added")
    assert len(added) == 1
    assert str(added[0]["payload"]["transition_id"]) == opened
    reviewed = _events(pg, "transition_reviewed")
    assert len(reviewed) == 1
    assert reviewed[0]["actor"] == "system"
    assert reviewed[0]["payload"]["outcome"] == "confirmed"
    assert str(reviewed[0]["payload"]["transition_id"]) == opened
    assert reviewed[0]["seq"] == added[0]["seq"] + 1
    decision = stack.postgres()
    assert decision["state"] == "confirmed"
    assert decision["open_transition_id"] is None
    assert decision["pending_state"] is None
    assert decision["last_transition_id"] == opened
    assert stack.board()["pending_count"] == 0


def test_T7_A2_il_ritorno_automatico_non_salva_un_esempio_etichettato(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    stack.jira.close("HELM-1", "Won't Do")

    stack.run_refresh()

    assert len(_events(pg, "transition_reviewed")) == 1
    assert pg.count("labeled_examples") == 0


def test_T7_A2_la_prova_di_chiusura_e_impegnata_e_implica_la_decisione(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    stack.jira.close("HELM-1", "Won't Do")

    stack.run_refresh()

    evidence = _events(pg, "evidence_added")[0]["payload"]["evidence"]
    assert any(item["committed"] is True and item["nli"] == "entail" for item in evidence)


def test_T7_A2_issue_done_che_adotta_mongodb_porta_la_transizione_aperta_a_sostituita(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    opened = stack.postgres()["open_transition_id"]

    stack.jira.add_issue(
        "HELM-2",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )
    job = stack.run_refresh()

    assert job["status"] == "done", job
    decision = stack.postgres()
    assert decision["open_transition_id"] == opened
    assert decision["pending_state"] == "superseded"
    assert len(_events(pg, "transition_proposed")) == 1
    added = _events(pg, "evidence_added")
    assert len(added) == 1
    assert str(added[0]["payload"]["transition_id"]) == opened
    assert _events(pg, "transition_reviewed") == []
    assert stack.board()["pending_count"] == 1
    evidence = added[0]["payload"]["evidence"]
    assert any(
        "HELM-2" in item["ref"]
        and item["committed"] is True
        and item["nli"] == "contradict"
        and item["proposes_alternative"] is True
        for item in evidence
    )


def test_T7_A2_issue_done_che_adotta_mongodb_senza_contestazione_apre_una_transizione_sostituita(
    stack, pg
):
    stack.activate()
    stack.jira.add_issue(
        "HELM-2",
        "Adopt MongoDB",
        "We adopt MongoDB as the primary database.",
        status="Done",
        resolution="Done",
    )

    stack.run_refresh()

    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    assert proposed[0]["payload"]["from_state"] == "confirmed"
    assert proposed[0]["payload"]["to_state"] == "superseded"
    assert proposed[0]["payload"]["relation"] == "supersedes"
    assert proposed[0]["payload"]["new_statement"]
    assert stack.postgres()["pending_state"] == "superseded"


def test_T7_A3_secondo_aggiorna_senza_novita_non_produce_fatti_due_volte(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    facts = _fact_count(pg)
    raw = pg.count("raw_events")
    calls = len(stack.models.judge_calls)

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert _fact_count(pg) == facts
    assert pg.count("raw_events") == raw
    assert len(stack.models.judge_calls) == calls
    assert len(_events(pg, "transition_proposed")) == 1
    assert _events(pg, "evidence_added") == []
    assert stack.board()["pending_count"] == 1


def test_T7_A3_raw_events_ha_una_riga_per_evento_anche_se_la_issue_si_rilegge(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.run_refresh()
    keys = pg.rows(
        "SELECT source, kind, external_id, version, count(*) AS n FROM raw_events "
        "GROUP BY source, kind, external_id, version"
    )
    assert keys
    assert all(row["n"] == 1 for row in keys)
    assert {row["source"] for row in keys} == {"jira"}
    assert {"issue", "comment"} <= {row["kind"] for row in keys}

    stack.run_refresh()

    again = pg.rows(
        "SELECT source, kind, external_id, version, count(*) AS n FROM raw_events "
        "GROUP BY source, kind, external_id, version"
    )
    assert len(again) == len(keys)
    assert all(row["n"] == 1 for row in again)


def test_T7_A3_secondo_aggiorna_durante_un_job_in_corso_restituisce_il_job_in_corso(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    replays_before = pg.rows("SELECT count(*) AS n FROM jobs WHERE type = 'replay'")[0]["n"]
    stack.models.delay_seconds = 1.5

    first = stack.refresh()
    second = stack.refresh()

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    assert second.json()["job_id"] == first.json()["job_id"]
    replays = pg.rows("SELECT count(*) AS n FROM jobs WHERE type = 'replay'")[0]["n"]
    assert replays == replays_before + 1
    assert stack.wait(first.json()["job_id"])["status"] == "done"
    assert len(_events(pg, "transition_proposed")) == 1


def test_T7_A4_modello_non_disponibile_ferma_il_job_e_aggiorna_riprende_dal_primo_non_elaborato(
    stack, pg
):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    _comment_on_new_issue(
        stack, "HELM-2", "Let's move to MongoDB, its flexible schema fits us", "Switch storage"
    )
    stack.models.fail_classification_on["flexible schema"] = ModelUnavailable()

    job = stack.run_refresh()

    assert job["status"] == "failed"
    assert job["error"] == "model_unavailable"
    assert len(_events(pg, "transition_proposed")) == 1
    assert _events(pg, "evidence_added") == []
    done = int(
        pg.rows("SELECT count(*) AS n FROM raw_events WHERE processed_at IS NOT NULL")[0]["n"]
    )
    assert done > 0
    assert _unprocessed(pg) > 0

    stack.models.fail_classification_on.clear()
    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert _unprocessed(pg) == 0
    assert len(_events(pg, "transition_proposed")) == 1
    assert len(_events(pg, "evidence_added")) == 1
    assert stack.board()["pending_count"] == 1


def test_T7_A4_modello_non_disponibile_non_marca_il_cambiamento_in_corso(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.models.fail_classification_on["move to MongoDB"] = ModelUnavailable()

    job = stack.run_refresh()

    assert job["status"] == "failed"
    assert job["error"] == "model_unavailable"
    assert _events(pg, "transition_proposed") == []
    assert _unprocessed(pg) > 0
    assert stack.board()["pending_count"] == 0


def test_T7_A4_riavvio_durante_l_elaborazione_riprende_senza_scaricare_di_nuovo(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    stack.models.fail_classification_on["move to MongoDB"] = ModelUnavailable()
    assert stack.run_refresh()["status"] == "failed"
    stack.models.fail_classification_on.clear()
    downloads = len(stack.jira.requests)
    orphan = _insert_running_replay(pg, "process")

    _recover_orphans(pg)

    status = pg.rows("SELECT status FROM jobs WHERE id = :i", i=orphan)[0]["status"]
    assert status in ("queued", "running", "done")
    resumed = stack.wait(orphan)
    assert resumed["status"] == "done", resumed
    assert len(stack.jira.requests) == downloads
    assert len(_events(pg, "transition_proposed")) == 1
    assert _unprocessed(pg) == 0
    assert stack.postgres()["pending_state"] == "challenged"


def test_T7_A4_riavvio_durante_il_download_fallisce_e_la_board_chiede_di_riaggiornare(stack, pg):
    stack.activate()
    _comment_on_new_issue(stack, "HELM-1", "Let's move to MongoDB")
    orphan = _insert_running_replay(pg, "download")

    _recover_orphans(pg)

    row = pg.rows("SELECT status, error FROM jobs WHERE id = :i", i=orphan)[0]
    assert row["status"] == "failed"
    assert row["error"] == "restart_during_download"
    job = stack.board()["job"]
    assert job["id"] == orphan
    assert job["type"] == "replay"
    assert job["status"] == "failed"
    assert job["error"] == "restart_during_download"

    assert stack.run_refresh()["status"] == "done"
    assert len(_events(pg, "transition_proposed")) == 1
    assert stack.board()["pending_count"] == 1


def test_T7_A5_commenti_e_cambi_di_stato_precedenti_al_tempo_zero_non_producono_transizioni(
    stack, pg
):
    stack.activate()
    before = _fact_count(pg)
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB", created=BEFORE_TIME_ZERO)
    stack.jira.comment(
        "HELM-1", "Let's move to MongoDB", at=BEFORE_TIME_ZERO + dt.timedelta(days=1)
    )
    stack.jira.close("HELM-1", "Done", at=BEFORE_TIME_ZERO + dt.timedelta(days=2))
    stack.jira.touch("HELM-1")
    calls = len(stack.models.judge_calls)

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert pg.count("raw_events") > 0
    assert _unprocessed(pg) == 0
    assert _fact_count(pg) == before
    assert stack.board()["pending_count"] == 0
    assert stack.postgres()["state"] == "confirmed"
    assert len(stack.models.judge_calls) == calls


def test_T7_A5_issue_creata_da_helmuth_con_il_marcatore_non_produce_transizioni(stack, pg):
    stack.activate()
    before = _fact_count(pg)
    stack.jira.add_issue(
        "HELM-1", "Migrate to MongoDB", properties={MARKER_KEY: {"source": "helmuth"}}
    )
    stack.jira.comment("HELM-1", "Let's move to MongoDB")
    stack.jira.close("HELM-1", "Done")
    calls = len(stack.models.judge_calls)

    job = stack.run_refresh()

    assert job["status"] == "done"
    assert _fact_count(pg) == before
    assert stack.board()["pending_count"] == 0
    assert _unprocessed(pg) == 0
    assert len(stack.models.judge_calls) == calls


def test_T7_A5_senza_marcatore_la_stessa_issue_produce_la_transizione(stack, pg):
    stack.activate()
    stack.jira.add_issue("HELM-1", "Migrate to MongoDB")
    stack.jira.comment("HELM-1", "Let's move to MongoDB")

    stack.run_refresh()

    assert len(_events(pg, "transition_proposed")) == 1


def test_T7_replay_legge_tutte_le_pagine_della_ricerca_jira(stack, pg):
    stack.activate()
    stack.jira.page_size = 1
    stack.jira.add_issue("HELM-1", "Fix the login button colour")
    stack.jira.add_issue("HELM-2", "Update the onboarding copy")
    _comment_on_new_issue(stack, "HELM-3", "Let's move to MongoDB")

    job = stack.run_refresh()

    assert job["status"] == "done"
    searches = [r for r in stack.jira.requests if r.url.path.endswith("/search/jql")]
    assert len(searches) >= 3
    assert PROJECT_KEY in stack.jira.searches[-1]
    assert len(_events(pg, "transition_proposed")) == 1
    seen = {
        row["external_id"]
        for row in pg.rows("SELECT external_id FROM raw_events WHERE kind = 'issue'")
    }
    assert len(seen) == 3
