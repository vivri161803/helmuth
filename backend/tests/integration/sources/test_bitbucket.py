import datetime as dt
import json
from typing import Any

import pytest

SHA = "9f2c1d7a5b3e4c6d8a0b1c2d3e4f5a6b7c8d9e0f"
OTHER_SHA = "1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d"
PACKAGE_DIFF = (
    "diff --git a/package.json b/package.json\n"
    "--- a/package.json\n"
    "+++ b/package.json\n"
    "@@ -8,5 +8,5 @@\n"
    '-    "pg": "^8.11.0",\n'
    '+    "mongoose": "^8.0.3",\n'
    '-    "express": "4.18.2"\n'
    '+    "express": "4.19.2"\n'
)
CONFIG_DIFF = (
    "diff --git a/.env.example b/.env.example\n"
    "--- a/.env.example\n"
    "+++ b/.env.example\n"
    "@@ -1,2 +1,2 @@\n"
    "-LEGACY_FLAG=true\n"
    "+DATABASE_URL=postgres://app:s3cret-value@db.internal/app\n"
)
SOURCE_DIFF = "diff --git a/src/server.js b/src/server.js\n+const SOURCE_ONLY_MARKER = 1;\n"
FILES = {"package.json": PACKAGE_DIFF, ".env.example": CONFIG_DIFF, "src/server.js": SOURCE_DIFF}
ADOPT = "We adopt MongoDB as the primary database."
FORBIDDEN = [
    "^8.0.3",
    "^8.11.0",
    "4.18.2",
    "4.19.2",
    "s3cret-value",
    "SOURCE_ONLY_MARKER",
    "diff --git",
    "@@",
]


def _events(pg: Any, event_type: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, seq, type, decision_id, occurred_at, payload FROM events "
        "WHERE type = :t ORDER BY seq",
        t=event_type,
    )


def _raw(pg: Any, source: str) -> list[dict[str, Any]]:
    return pg.rows(
        "SELECT id, kind, external_id, version, occurred_at, processed_at, payload::text AS text "
        "FROM raw_events WHERE source = :s ORDER BY occurred_at, external_id",
        s=source,
    )


def _only_proposal(pg: Any) -> dict[str, Any]:
    proposed = _events(pg, "transition_proposed")
    assert len(proposed) == 1
    return proposed[0]


def _discussed_issue(stack: Any) -> None:
    stack.jira.add_issue("HELM-1", "Database driver", "Which driver should we use for storage?")
    stack.jira.comment("HELM-1", "We should decide this week.")


def _dependency_pull_request(
    activity: Any,
    state: str,
    title: str = "HELM-1 Switch the database driver",
    description: str = ADOPT,
    branch: str = "feature/driver",
) -> None:
    activity.add_commit(SHA, "HELM-1 swap pg for mongoose", FILES)
    activity.add_pull_request(7, title, description, state, branch=branch, merge_commit=SHA)


def _prompts(stack: Any, since: int) -> str:
    return "\n".join(stack.models.judge_calls[since:])


def test_T9_A3_pr_mergiata_e_issue_formano_un_solo_cambiamento_impegnato(stack, activity, pg):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(activity, "MERGED")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    proposed = _only_proposal(pg)
    payload = proposed["payload"]
    assert payload["from_state"] == "confirmed"
    assert payload["to_state"] == "superseded"
    evidence = payload["evidence"]
    assert len(evidence) == 1
    assert evidence[0]["committed"] is True
    assert evidence[0]["nli"] == "contradict"
    by_id = {str(row["id"]): row for source in ("jira", "bitbucket") for row in _raw(pg, source)}
    cited = [by_id[raw_id] for raw_id in evidence[0]["raw_event_ids"]]
    kinds = {row["kind"] for row in cited}
    assert {"issue", "pull_request"} <= kinds
    assert "comment" in kinds
    assert all(row["processed_at"] is not None for row in by_id.values())


def test_T9_A3_la_prova_riporta_solo_i_nomi_dei_pacchetti_e_mai_valori_o_diff(stack, activity, pg):
    stack.activate()
    calls = len(stack.models.judge_calls)
    _discussed_issue(stack)
    _dependency_pull_request(activity, "MERGED")

    stack.run_refresh()

    prompts = _prompts(stack, calls)
    assert "mongoose" in prompts
    assert "DATABASE_URL" in prompts
    for text in FORBIDDEN:
        assert text not in prompts, text
    stored = json.dumps(_only_proposal(pg)["payload"]["evidence"])
    for text in FORBIDDEN:
        assert text not in stored, text


def test_T9_A3_il_diff_grezzo_resta_solo_in_raw_events_e_solo_per_i_file_della_lista(
    stack, activity, pg
):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(activity, "MERGED")

    stack.run_refresh()

    diffs = {
        row["external_id"]: row for row in _raw(pg, "bitbucket") if row["kind"] == "dependency_diff"
    }
    assert set(diffs) == {f"{SHA}:package.json", f"{SHA}:.env.example"}
    assert "mongoose" in diffs[f"{SHA}:package.json"]["text"]
    assert all("SOURCE_ONLY_MARKER" not in row["text"] for row in _raw(pg, "bitbucket"))
    requested = [r.url.params.get("path") for r in activity.diff_requests()]
    assert sorted(requested) == [".env.example", "package.json"]


def test_T9_A3_pr_rifiutata_conta_come_proposta(stack, activity, pg):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(activity, "DECLINED")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    payload = _only_proposal(pg)["payload"]
    assert payload["to_state"] == "challenged"
    assert payload["relation"] == "challenges"
    assert payload["evidence"][0]["committed"] is False
    assert stack.postgres()["pending_state"] == "challenged"


@pytest.mark.parametrize("state", ["OPEN", "SUPERSEDED"])
def test_T9_A3_pr_aperta_o_sostituita_conta_come_proposta(stack, activity, pg, state):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(activity, state)

    stack.run_refresh()

    payload = _only_proposal(pg)["payload"]
    assert payload["to_state"] == "challenged"
    assert payload["evidence"][0]["committed"] is False


def test_T9_A3_il_commento_della_pr_entra_nel_cambiamento_della_issue(stack, activity, pg):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(
        activity, "OPEN", title="HELM-1 Draft driver change", description="Draft of the change."
    )
    activity.comment(7, "Reviewer: I think we should move to MongoDB")

    stack.run_refresh()

    payload = _only_proposal(pg)["payload"]
    assert payload["to_state"] == "challenged"
    comments = [row for row in _raw(pg, "bitbucket") if row["kind"] == "pr_comment"]
    assert len(comments) == 1
    assert str(comments[0]["id"]) in payload["evidence"][0]["raw_event_ids"]
    assert "move to MongoDB" in comments[0]["text"]


def test_T9_A3_gli_endpoint_bitbucket_usati_dal_replay(stack, activity, pg):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(activity, "MERGED")
    activity.requests.clear()

    stack.run_refresh()

    paths = activity.paths()
    base = "/2.0/repositories/acme/widgets"
    assert f"{base}/pullrequests" in paths
    assert f"{base}/pullrequests/7/comments" in paths
    assert f"{base}/commits" in paths
    assert f"{base}/diffstat/{SHA}" in paths
    assert f"{base}/diff/{SHA}" in paths
    listing = next(r for r in activity.requests if r.url.path == f"{base}/pullrequests")
    assert set(listing.url.params.get_list("state")) == {
        "OPEN",
        "MERGED",
        "DECLINED",
        "SUPERSEDED",
    }
    assert "updated_on" in listing.url.params.get("q", "")
    assert listing.url.params.get("sort") == "updated_on"


def test_T9_A3_pr_e_commit_si_leggono_pagina_dopo_pagina(stack, activity, pg):
    stack.activate()
    activity.page_size = 1
    activity.add_commit(OTHER_SHA, "Tidy the readme wording", {"README.md": "+ typo fix\n"})
    activity.add_commit(SHA, "Tidy the changelog wording", {"CHANGELOG.md": "+ typo fix\n"})
    activity.add_pull_request(7, "Fix a typo", "Typo only.", "MERGED", merge_commit=SHA)
    activity.add_pull_request(8, "Fix another typo", "Typo only.", "OPEN", merge_commit=OTHER_SHA)

    job = stack.run_refresh()

    assert job["status"] == "done", job
    rows = _raw(pg, "bitbucket")
    assert {r["external_id"] for r in rows if r["kind"] == "pull_request"} == {"7", "8"}
    assert {r["external_id"] for r in rows if r["kind"] == "commit"} == {SHA, OTHER_SHA}
    assert all(row["processed_at"] is not None for row in rows)


def test_T9_A3_un_secondo_aggiorna_non_ripete_la_transizione(stack, activity, pg):
    stack.activate()
    _discussed_issue(stack)
    _dependency_pull_request(activity, "MERGED")
    stack.run_refresh()
    facts = pg.count("events")
    rows = pg.count("raw_events")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert pg.count("events") == facts
    assert pg.count("raw_events") == rows
    assert len(_events(pg, "transition_proposed")) == 1


def test_T9_A3_la_chiave_nel_titolo_nel_ramo_e_nel_commit_crea_archi_payload(stack, activity, pg):
    stack.activate()
    stack.jira.add_issue("HELM-1", "Database driver")
    stack.jira.add_issue("HELM-2", "Cleanup")
    activity.add_commit(SHA, "HELM-1 swap the driver", {"package.json": PACKAGE_DIFF})
    activity.add_commit(OTHER_SHA, "Tidy things", {"README.md": "+ x\n"})
    activity.add_pull_request(
        7, "HELM-1 Switch the driver", "Neutral text.", "MERGED", merge_commit=SHA
    )
    activity.add_pull_request(
        9,
        "Cleanup",
        "Neutral text.",
        "MERGED",
        branch="feature/HELM-2-cleanup",
        merge_commit=OTHER_SHA,
    )

    stack.run_refresh()

    edges = {
        (row["from_ref"], row["to_ref"], row["relation"], row["source"])
        for row in pg.rows("SELECT from_ref, to_ref, relation, source FROM link_map")
    }
    assert ("jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr", "payload") in edges
    assert ("jira:issue:HELM-2", "bitbucket:pr:9", "issue_pr", "payload") in edges
    assert ("jira:issue:HELM-1", f"bitbucket:commit:{SHA}", "issue_commit", "payload") in edges


def test_T9_A3_la_riga_demo_date_diventa_la_data_e_si_toglie_dal_testo(stack, activity, pg):
    stack.activate()
    stamp = "demo_date: 2025-03-10T09:00:00Z"
    activity.add_commit(SHA, f"HELM-1 swap the driver\n{stamp}", {"package.json": PACKAGE_DIFF})
    activity.add_pull_request(
        7, "HELM-1 Switch the driver", f"Neutral text.\n{stamp}", "MERGED", merge_commit=SHA
    )
    activity.comment(7, "Looks fine\ndemo_date: 2025-03-11T09:00:00Z")

    stack.run_refresh()

    rows = _raw(pg, "bitbucket")
    by_kind = {row["kind"]: row for row in rows}
    assert by_kind["pull_request"]["occurred_at"] == dt.datetime(2025, 3, 10, 9, tzinfo=dt.UTC)
    assert by_kind["commit"]["occurred_at"] == dt.datetime(2025, 3, 10, 9, tzinfo=dt.UTC)
    assert by_kind["pr_comment"]["occurred_at"] == dt.datetime(2025, 3, 11, 9, tzinfo=dt.UTC)
    assert all("demo_date" not in row["text"] for row in rows)
