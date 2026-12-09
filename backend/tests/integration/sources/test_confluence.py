import datetime as dt
from typing import Any

from ..baseline.conftest import PAGE_ID
from ..replay.conftest import BEFORE_TIME_ZERO, MONGO_REPLACEMENT
from .conftest import FakeConfluence

PAGE = "5001"
OLD_BODY = "<p>Working notes for the data layer.</p>"
ADOPT_BODY = "<p>We adopt MongoDB as the primary database.</p>"
SPEC_DATES = ["2026-01-01T10:00:00Z", "2026-02-01T10:00:00Z", "2026-03-01T10:00:00Z"]


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, actor, decision_id, occurred_at, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _page_versions(pg: Any, page_id: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, kind, external_id, version, occurred_at, processed_at FROM raw_events "
        "WHERE kind = 'page_version' AND external_id = :p ORDER BY occurred_at",
        p=page_id,
    )


def _linked_page(stack: Any, confluence: FakeConfluence, page_id: str = PAGE) -> None:
    stack.jira.add_issue("HELM-1", "Data layer notes")
    stack.jira.link_page("HELM-1", page_id)
    confluence.add_page(page_id, "Data layer working notes", OLD_BODY, BEFORE_TIME_ZERO)


def _only_proposal(pg: Any) -> dict[str, Any]:
    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    return proposed[0]


def _insert_edge(pg: Any, from_ref: str, to_ref: str, relation: str) -> None:
    board = pg.rows("SELECT id, tenant_id FROM boards")[0]
    pg.rows(
        "INSERT INTO link_map (tenant_id, board_id, from_ref, to_ref, relation, source, "
        "observed_at) VALUES (:t, :b, :f, :o, :r, 'payload', now()) RETURNING id",
        t=board["tenant_id"],
        b=board["id"],
        f=from_ref,
        o=to_ref,
        r=relation,
    )


def test_T9_A1_nuova_versione_che_contraddice_apre_una_transizione_provvisoria(
    stack, confluence, pg
):
    _linked_page(stack, confluence)
    stack.activate()
    assert stack.board()["pending_count"] == 0
    confluence.add_version(PAGE, ADOPT_BODY)

    job = stack.run_refresh()

    assert job["status"] == "done", job
    proposed = _only_proposal(pg)
    payload = proposed["payload"]
    assert str(proposed["decision_id"]) == stack.postgres()["id"]
    assert payload["from_state"] == "confirmed"
    assert payload["to_state"] == "superseded"
    assert payload["relation"] == "supersedes"
    assert payload["new_statement"] == MONGO_REPLACEMENT
    decision = stack.postgres()
    assert decision["pending_state"] == "superseded"
    assert decision["open_transition_id"] == str(proposed["id"])
    assert stack.board()["pending_count"] == 1


def test_T9_A1_la_prova_rimanda_alla_pagina_e_alla_versione(stack, confluence, pg):
    _linked_page(stack, confluence)
    stack.activate()
    confluence.add_version(PAGE, ADOPT_BODY)

    stack.run_refresh()

    evidence = _only_proposal(pg)["payload"]["evidence"]
    assert len(evidence) == 1
    item = evidence[0]
    assert item["source"] == "confluence"
    assert item["ref"].startswith(f"confluence:page:{PAGE}")
    assert item["committed"] is True
    assert item["nli"] == "contradict"
    assert item["proposes_alternative"] is True
    stored = {str(row["id"]): row for row in _page_versions(pg, PAGE)}
    cited = [stored[raw_id] for raw_id in item["raw_event_ids"] if raw_id in stored]
    assert [row["version"] for row in cited] == ["2"]


def test_T9_A1_il_link_remoto_della_issue_entra_in_link_map_come_arco_issue_page(
    stack, confluence, pg
):
    _linked_page(stack, confluence)

    stack.activate()

    links = pg.rows(
        "SELECT from_ref, to_ref, relation, source FROM link_map WHERE relation = 'issue_page'"
    )
    assert links == [
        {
            "from_ref": "jira:issue:HELM-1",
            "to_ref": f"confluence:page:{PAGE}",
            "relation": "issue_page",
            "source": "payload",
        }
    ]


def test_T9_A1_pagina_collegata_solo_in_link_map_entra_nel_perimetro(stack, confluence, pg):
    stack.jira.add_issue("HELM-1", "Data layer notes")
    confluence.add_page(PAGE, "Data layer working notes", OLD_BODY, BEFORE_TIME_ZERO)
    stack.activate()
    _insert_edge(pg, "jira:issue:HELM-1", f"confluence:page:{PAGE}", "issue_page")
    confluence.add_version(PAGE, ADOPT_BODY)

    stack.run_refresh()

    evidence = _only_proposal(pg)["payload"]["evidence"]
    assert evidence[0]["source"] == "confluence"
    assert evidence[0]["ref"].startswith(f"confluence:page:{PAGE}")


def test_T9_A1_pagina_indicata_come_fonte_di_una_tile_entra_nel_perimetro(
    tile_stack, confluence, pg
):
    confluence.add_page("5002", "Tile source page", OLD_BODY, BEFORE_TIME_ZERO)
    tile_stack.activate()
    confluence.add_version("5002", ADOPT_BODY)

    tile_stack.run_refresh()

    evidence = _only_proposal(pg)["payload"]["evidence"]
    assert evidence[0]["source"] == "confluence"
    assert evidence[0]["ref"].startswith("confluence:page:5002")


def test_T9_A1_una_pagina_fuori_dal_perimetro_non_viene_letta(stack, confluence, pg):
    _linked_page(stack, confluence)
    confluence.add_page("5003", "Unrelated page", OLD_BODY, BEFORE_TIME_ZERO)
    stack.activate()
    facts = pg.count("events")
    confluence.add_version("5003", ADOPT_BODY)

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert pg.count("events") == facts
    assert _events(pg, "transition_proposed") == []
    assert _page_versions(pg, "5003") == []
    assert confluence.requests_for("5003") == []


def test_T9_A1_versioni_paginate_e_corpo_letto_per_versione_senza_cql(stack, confluence, pg):
    _linked_page(stack, confluence)
    stack.activate()
    confluence.page_size = 1
    confluence.add_version(PAGE, "<p>Still collecting options.</p>")
    confluence.add_version(PAGE, ADOPT_BODY)

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert {row["version"] for row in _page_versions(pg, PAGE)} >= {"2", "3"}
    listings = [r for r in confluence.requests if r.url.path.endswith(f"/pages/{PAGE}/versions")]
    assert len(listings) >= 2
    reads = [
        r
        for r in confluence.requests
        if r.url.path.endswith(f"/pages/{PAGE}") and r.url.params.get("version") == "3"
    ]
    assert reads
    assert all(r.url.params.get("body-format") == "storage" for r in reads)
    assert all("cql" not in str(r.url).lower() for r in confluence.requests)
    assert len(_only_proposal(pg)["payload"]["evidence"]) == 1


def test_T9_A1_la_data_simulata_della_versione_viene_dall_elenco_delle_date(stack, confluence, pg):
    _linked_page(stack, confluence)
    stack.activate()
    confluence.add_version(PAGE, ADOPT_BODY)
    confluence.set_version_dates(PAGE, ["2025-02-01T09:00:00Z", "2025-02-05T09:00:00Z"])

    stack.run_refresh()

    second = [row for row in _page_versions(pg, PAGE) if row["version"] == "2"]
    simulated = dt.datetime(2025, 2, 5, 9, 0, tzinfo=dt.UTC)
    assert [row["occurred_at"] for row in second] == [simulated]
    assert _only_proposal(pg)["occurred_at"] == simulated
    assert _only_proposal(pg)["payload"]["evidence"][0]["occurred_at"].startswith("2025-02-05")


def test_T9_A1_il_testo_per_il_giudice_contiene_solo_i_paragrafi_nuovi(stack, confluence, pg):
    confluence.add_page(
        PAGE,
        "Data layer working notes",
        "<p>Weekly sync attendance sheet.</p><p>Dashboard colours stay unchanged.</p>",
        BEFORE_TIME_ZERO,
    )
    stack.jira.add_issue("HELM-1", "Data layer notes")
    stack.jira.link_page("HELM-1", PAGE)
    stack.activate()
    calls = len(stack.models.judge_calls)
    confluence.add_version(
        PAGE,
        "<p>Weekly sync attendance sheet.</p><p>Dashboard colours stay unchanged.</p>"
        "<p>We adopt MongoDB as the primary database.</p>",
    )

    stack.run_refresh()

    prompts = "\n".join(stack.models.judge_calls[calls:])
    assert "We adopt MongoDB" in prompts
    assert "Weekly sync attendance sheet" not in prompts
    assert "Dashboard colours stay unchanged" not in prompts


def test_T9_A1_un_secondo_aggiorna_non_ripete_la_transizione(stack, confluence, pg):
    _linked_page(stack, confluence)
    stack.activate()
    confluence.add_version(PAGE, ADOPT_BODY)
    stack.run_refresh()
    facts = pg.count("events")
    rows = pg.count("raw_events")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert pg.count("events") == facts
    assert pg.count("raw_events") == rows
    assert len(_events(pg, "transition_proposed")) == 1


def test_T9_A2_modifica_umana_alla_pagina_di_specifica_non_produce_drift(
    spec_stack, confluence, pg
):
    first, *later = [dt.datetime.fromisoformat(d.replace("Z", "+00:00")) for d in SPEC_DATES]
    confluence.add_page(PAGE_ID, "Architecture decisions", OLD_BODY, first)
    for moment in later:
        confluence.add_version(PAGE_ID, OLD_BODY, moment)
    spec_stack.jira.add_issue("HELM-1", "Spec upkeep")
    spec_stack.jira.link_page("HELM-1", PAGE_ID)
    spec_stack.activate()
    facts = pg.count("events")
    calls = len(spec_stack.models.judge_calls)
    confluence.add_version(PAGE_ID, ADOPT_BODY)

    job = spec_stack.run_refresh()

    assert job["status"] == "done", job
    assert pg.count("events") == facts
    assert _events(pg, "transition_proposed") == []
    assert spec_stack.board()["pending_count"] == 0
    assert spec_stack.postgres()["state"] == "confirmed"
    assert len(spec_stack.models.judge_calls) == calls
    assert _page_versions(pg, PAGE_ID) == []


def test_T9_A2_la_stessa_frase_su_una_pagina_di_lavoro_collegata_produce_drift(
    spec_stack, confluence, pg
):
    confluence.add_page(
        PAGE_ID, "Architecture decisions", OLD_BODY, dt.datetime(2026, 3, 1, 10, tzinfo=dt.UTC)
    )
    confluence.add_page(PAGE, "Data layer working notes", OLD_BODY, BEFORE_TIME_ZERO)
    spec_stack.jira.add_issue("HELM-1", "Spec upkeep")
    spec_stack.jira.link_page("HELM-1", PAGE_ID)
    spec_stack.jira.link_page("HELM-1", PAGE)
    spec_stack.activate()
    confluence.add_version(PAGE_ID, ADOPT_BODY)
    confluence.add_version(PAGE, ADOPT_BODY)

    spec_stack.run_refresh()

    evidence = _only_proposal(pg)["payload"]["evidence"]
    assert [item["ref"].startswith(f"confluence:page:{PAGE}") for item in evidence] == [True]
    assert not evidence[0]["ref"].startswith(f"confluence:page:{PAGE_ID}")
    assert _page_versions(pg, PAGE_ID) == []


def test_T9_A2_la_versione_della_pagina_di_specifica_non_viene_nemmeno_letta(
    spec_stack, confluence, jira
):
    confluence.add_page(
        PAGE_ID, "Architecture decisions", OLD_BODY, dt.datetime(2026, 3, 1, 10, tzinfo=dt.UTC)
    )
    jira.add_issue("HELM-1", "Spec upkeep")
    jira.link_page("HELM-1", PAGE_ID)
    spec_stack.activate()
    confluence.add_version(PAGE_ID, ADOPT_BODY)

    spec_stack.run_refresh()

    reads = [r for r in confluence.requests_for(PAGE_ID) if r.url.params.get("version") == "2"]
    assert reads == []
