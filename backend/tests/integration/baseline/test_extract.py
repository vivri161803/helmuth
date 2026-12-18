import datetime as dt
import importlib

import pytest

from .conftest import (
    FABRICATED_QUOTE,
    FABRICATED_STATEMENT,
    KAFKA_QUOTE,
    KAFKA_STATEMENT,
    LICENSE_QUOTE,
    LICENSE_STATEMENT,
    POSTGRES_QUOTE,
    POSTGRES_STATEMENT,
    SYSTEM_TOKEN,
    decision_payload,
)


def _by_statement(items):
    return {item["decision"]["statement"]: item for item in items}


def _tile_id(pg, title):
    return str(pg.rows("SELECT id FROM tiles WHERE title = :t", t=title)[0]["id"])


def test_T2_A1_estrazione_avviata_su_board_in_bozza_restituisce_il_job(baseline):
    response = baseline.start()
    assert response.status_code == 200
    assert response.json()["job_id"]
    board = baseline.board()
    assert board["job"]["type"] == "build_baseline"
    assert board["job"]["id"] == response.json()["job_id"]
    baseline.wait(response.json()["job_id"])


def test_T2_A1_job_arriva_a_done_con_avanzamento_completo(baseline):
    job = baseline.run()
    assert job["type"] == "build_baseline"
    assert job["status"] == "done"
    assert job["progress"] == 100
    assert job["error"] is None


def test_T2_A1_bozza_contiene_le_decisioni_di_pagina_e_readme(baseline):
    baseline.run()
    items = _by_statement(baseline.draft())
    assert set(items) == {KAFKA_STATEMENT, POSTGRES_STATEMENT, LICENSE_STATEMENT}
    assert all(item["status"] == "pending" for item in items.values())
    assert all(item["draft_id"] for item in items.values())


def test_T2_A1_ogni_decisione_ha_citazione_posizionata_nel_testo_del_chunk(baseline):
    baseline.run()
    items = _by_statement(baseline.draft())
    expected = {
        KAFKA_STATEMENT: KAFKA_QUOTE,
        POSTGRES_STATEMENT: POSTGRES_QUOTE,
        LICENSE_STATEMENT: LICENSE_QUOTE,
    }
    for statement, quote in expected.items():
        item = items[statement]
        assert item["quote"] == quote
        assert item["decision"]["quote"] == quote
        chunk = item["chunk_text"]
        assert chunk[item["quote_start"] : item["quote_end"]] == quote
        assert item["section_path"]


def test_T2_A1_percorso_della_sezione_segue_i_titoli(baseline):
    baseline.run()
    items = _by_statement(baseline.draft())
    assert "Messaging" in items[KAFKA_STATEMENT]["section_path"]
    assert "Storage" in items[POSTGRES_STATEMENT]["section_path"]
    assert "Licensing" in items[LICENSE_STATEMENT]["section_path"]


def test_T2_A1_tile_assegnata_oppure_altro(baseline, pg):
    baseline.run()
    items = _by_statement(baseline.draft())
    assert items[KAFKA_STATEMENT]["tile_id"] == _tile_id(pg, "Architecture")
    assert items[POSTGRES_STATEMENT]["tile_id"] == _tile_id(pg, "Data model")
    assert items[LICENSE_STATEMENT]["tile_id"] is None


def test_T2_A1_bozza_salvata_con_embedding_e_documenti_scaricati(baseline, pg):
    baseline.run()
    rows = pg.rows(
        "SELECT status, quote_start, quote_end, embedding IS NOT NULL AS has_embedding "
        "FROM draft_decisions"
    )
    assert len(rows) == 3
    assert all(row["has_embedding"] and row["status"] == "pending" for row in rows)
    documents = pg.rows("SELECT kind, ref, version_date FROM spec_documents ORDER BY kind")
    assert [(d["kind"], d["ref"]) for d in documents] == [
        ("confluence", "12345"),
        ("repo_file", "README.md"),
    ]
    assert documents[0]["version_date"] is not None
    assert pg.count("chunks") >= 3


def test_T2_A1_confluence_letto_con_il_token_di_sistema_e_repository_con_il_suo_token(
    baseline, fake_specs
):
    baseline.run()
    assert fake_specs.confluence_calls
    assert fake_specs.repository_file_calls
    for request in fake_specs.confluence_calls:
        assert request.headers["authorization"] == f"Bearer {SYSTEM_TOKEN}"


def test_T2_A1_prompt_di_estrazione_racchiude_il_testo_della_fonte_in_untrusted_source(
    baseline, fake_models
):
    baseline.run()
    assert fake_models.judge_calls
    for prompt in fake_models.judge_calls:
        for quote in (KAFKA_QUOTE, POSTGRES_QUOTE, LICENSE_QUOTE):
            if quote in prompt:
                start = prompt.index("<untrusted_source>")
                end = prompt.index("</untrusted_source>")
                assert start < prompt.index(quote) < end
                assert prompt.count(quote) == 1


def test_T2_A1_estrazione_senza_board_risponde_404_no_board(
    client, headers_a, system_headers, fake_models
):
    response = client.post("/api/baseline/extract", headers=system_headers)
    assert response.status_code == 404
    assert response.json()["error"] == "no_board"


def test_T2_A1_estrazione_con_job_gia_in_corso_risponde_200_con_lo_stesso_job(
    baseline, fake_models
):
    fake_models.delay_seconds = 2.0
    first = baseline.start()
    second = baseline.start()
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["job_id"] == second.json()["job_id"]
    baseline.wait(first.json()["job_id"])


def test_T2_A2_citazione_assente_dal_documento_scarta_la_decisione(baseline, fake_models):
    fake_models.extractions.append(
        ("Kafka topics", [decision_payload(FABRICATED_STATEMENT, FABRICATED_QUOTE)])
    )
    job = baseline.run()
    assert job["status"] == "done"
    items = _by_statement(baseline.draft())
    assert FABRICATED_STATEMENT not in items
    assert KAFKA_STATEMENT in items
    assert POSTGRES_STATEMENT in items


def test_T2_A2_la_decisione_scartata_non_e_salvata_nel_database(baseline, fake_models, pg):
    fake_models.extractions.append(
        ("Kafka topics", [decision_payload(FABRICATED_STATEMENT, FABRICATED_QUOTE)])
    )
    baseline.run()
    stored = repr(pg.rows("SELECT decision FROM draft_decisions"))
    assert FABRICATED_STATEMENT not in stored
    assert FABRICATED_QUOTE not in stored
    assert pg.count("draft_decisions") == 3


def test_T2_A2_citazione_con_spazi_diversi_resta_valida(baseline, fake_models):
    spaced = KAFKA_QUOTE.replace(" ", "  ")
    fake_models.extractions = [
        ("Kafka topics", [decision_payload(KAFKA_STATEMENT, spaced)]),
    ]
    baseline.run()
    assert KAFKA_STATEMENT in _by_statement(baseline.draft())


def test_T2_A3_tetto_del_tenant_speso_risponde_429_e_non_chiama_i_modelli(
    baseline, fake_models, pg
):
    tenant_id = pg.rows("SELECT id FROM tenants")[0]["id"]
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) "
        "VALUES (:t, (now() at time zone 'utc')::date, 100) RETURNING id",
        t=tenant_id,
    )
    response = baseline.start()
    assert response.status_code == 429
    body = response.json()
    assert body["error"] == "budget_exceeded"
    assert set(body) == {"error", "message", "detail"}
    assert fake_models.judge_calls == []
    assert fake_models.embed_calls == []
    assert pg.rows("SELECT count(*) AS n FROM jobs WHERE type = 'build_baseline'")[0]["n"] == 0
    assert pg.count("draft_decisions") == 0


def test_T2_A3_tetto_globale_raggiunto_risponde_429(baseline, fake_models, pg):
    pg.rows(
        "INSERT INTO spend_global (day, usd) "
        "VALUES ((now() at time zone 'utc')::date, 100000) RETURNING id"
    )
    response = baseline.start()
    assert response.status_code == 429
    assert response.json()["error"] == "budget_exceeded"
    assert fake_models.judge_calls == []


@pytest.mark.parametrize(
    ("module", "exception", "error"),
    [
        ("helmuth.models.llm", "ModelUnavailable", "model_unavailable"),
        ("helmuth.models.budget", "BudgetExceeded", "budget_exceeded"),
    ],
)
def test_T2_A4_estrazione_fallita_poi_riprova_riparte_da_capo_senza_doppioni(
    baseline, fake_models, pg, module, exception, error
):
    raised = getattr(importlib.import_module(module), exception)()
    fake_models.fail_from_call = 2
    fake_models.fail_with = raised
    failed = baseline.run()
    assert failed["status"] == "failed"
    assert failed["error"] == error
    assert baseline.board()["job"]["error"] == error
    assert baseline.board()["job"]["status"] == "failed"

    fake_models.fail_from_call = None
    fake_models.reset()
    retried = baseline.run()
    assert retried["status"] == "done"
    assert retried["id"] != failed["id"]
    assert len(fake_models.judge_calls) >= 2

    items = baseline.draft()
    assert sorted(item["decision"]["statement"] for item in items) == sorted(
        [KAFKA_STATEMENT, POSTGRES_STATEMENT, LICENSE_STATEMENT]
    )
    assert pg.count("draft_decisions") == 3
    quotes = [row["decision"]["quote"] for row in pg.rows("SELECT decision FROM draft_decisions")]
    assert len(set(quotes)) == len(quotes)
    chunk_texts = [row["text"] for row in pg.rows("SELECT text FROM chunks")]
    assert len(set(chunk_texts)) == len(chunk_texts)


def test_T2_A4_estrazione_ripetuta_dopo_un_successo_non_duplica_le_bozze(baseline, pg):
    baseline.run()
    chunks_before = pg.count("chunks")
    baseline.run()
    assert pg.count("draft_decisions") == 3
    assert pg.count("chunks") == chunks_before
    assert len(baseline.draft()) == 3


def test_T20_A3_la_data_simulata_della_spec_vale_anche_su_una_board_non_demo(
    baseline, fake_specs, pg
):
    fake_specs.page_properties["helmuth.demo_date"] = "2025-10-16T09:00:00Z"
    baseline.run()
    documents = pg.rows("SELECT version_date FROM spec_documents WHERE kind = 'confluence'")
    assert documents[0]["version_date"] == dt.datetime(2025, 10, 16, 9, tzinfo=dt.UTC)


def test_T20_A3_senza_data_simulata_la_spec_tiene_la_data_vera(baseline, pg):
    baseline.run()
    documents = pg.rows("SELECT version_date FROM spec_documents WHERE kind = 'confluence'")
    assert documents[0]["version_date"] == dt.datetime(2026, 3, 1, 10, tzinfo=dt.UTC)


def test_T20_A3_il_file_del_repository_prende_la_data_della_sua_ultima_modifica(
    baseline, fake_specs, pg
):
    fake_specs.file_history["README.md"] = {
        "date": "2026-12-12T15:18:27+00:00",
        "message": "Initial commit\n\ndemo_date: 2025-10-13T15:00:00Z\n",
    }
    baseline.run()
    documents = pg.rows("SELECT version_date FROM spec_documents WHERE kind = 'repo_file'")
    assert documents[0]["version_date"] == dt.datetime(2025, 10, 13, 15, tzinfo=dt.UTC)
