import datetime as dt
from typing import Any

import httpx
import pytest

SHA = "9f2c1d7a5b3e4c6d8a0b1c2d3e4f5a6b7c8d9e0f"
OTHER_SHA = "1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d"
SEEN = dt.datetime(2025, 3, 1, tzinfo=dt.UTC)
TWG_PR_EDGE = ("jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr", SEEN)
TWG_PAGE_EDGE = ("jira:issue:HELM-1", "confluence:page:555", "issue_page", SEEN)
TWG_REPO_EDGE = ("bitbucket:repo:acme/widgets", "bitbucket:pr:7", "repo_pr", SEEN)


def _fake_twg(
    monkeypatch: pytest.MonkeyPatch,
    *,
    repo_pull_requests: Any = (),
    pr_issues: Any = (),
    issue_pages: Any = (),
    issue_people: Any = (),
    issue_dev_links: Any = (),
) -> None:
    def answer(value: Any) -> Any:
        async def call(*args: Any, **kwargs: Any) -> Any:
            if isinstance(value, BaseException):
                raise value
            return list(value)

        return call

    for name, value in {
        "repo_pull_requests": repo_pull_requests,
        "pr_issues": pr_issues,
        "issue_pages": issue_pages,
        "issue_people": issue_people,
        "issue_dev_links": issue_dev_links,
    }.items():
        monkeypatch.setattr(f"helmuth.ingest.twg.{name}", answer(value))


def _edges(pg: Any) -> set[tuple[str, str, str, str]]:
    return {
        (row["from_ref"], row["to_ref"], row["relation"], row["source"])
        for row in pg.rows("SELECT from_ref, to_ref, relation, source FROM link_map")
    }


def _pull_requests_without_keys(stack: Any, activity: Any) -> None:
    stack.jira.add_issue("HELM-1", "Database driver")
    activity.add_commit(SHA, "Swap the driver", {"README.md": "+ x\n"})
    activity.add_pull_request(7, "Switch the driver", "Neutral text.", "MERGED", merge_commit=SHA)


def _pull_request_with_key(activity: Any) -> None:
    activity.add_commit(OTHER_SHA, "HELM-2 tidy", {"README.md": "+ y\n"})
    activity.add_pull_request(
        9, "HELM-2 Cleanup", "Neutral text.", "MERGED", merge_commit=OTHER_SHA
    )


def test_T20_A4_gli_archi_issue_pr_del_teamwork_graph_entrano_in_link_map_con_source_twg(
    stack, activity, pg, monkeypatch
):
    stack.activate()
    _pull_requests_without_keys(stack, activity)
    _fake_twg(monkeypatch, repo_pull_requests=[TWG_REPO_EDGE], pr_issues=[TWG_PR_EDGE])

    job = stack.run_refresh()

    assert job["status"] == "done", job
    edges = _edges(pg)
    assert ("jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr", "twg") in edges
    assert ("bitbucket:repo:acme/widgets", "bitbucket:pr:7", "repo_pr", "twg") in edges


def test_T20_A4_gli_archi_issue_pagina_del_teamwork_graph_entrano_in_link_map_con_source_twg(
    stack, activity, pg, monkeypatch
):
    stack.activate()
    _pull_requests_without_keys(stack, activity)
    _fake_twg(monkeypatch, pr_issues=[TWG_PR_EDGE], issue_pages=[TWG_PAGE_EDGE])

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert ("jira:issue:HELM-1", "confluence:page:555", "issue_page", "twg") in _edges(pg)


def test_T20_A4_gli_archi_dagli_identificativi_restano_con_source_payload_accanto_a_quelli_twg(
    stack, activity, pg, monkeypatch
):
    stack.activate()
    _pull_requests_without_keys(stack, activity)
    _pull_request_with_key(activity)
    stack.jira.add_issue("HELM-2", "Cleanup")
    _fake_twg(monkeypatch, repo_pull_requests=[TWG_REPO_EDGE], pr_issues=[TWG_PR_EDGE])

    stack.run_refresh()

    edges = _edges(pg)
    assert ("jira:issue:HELM-2", "bitbucket:pr:9", "issue_pr", "payload") in edges
    assert ("jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr", "twg") in edges


def test_T20_A4_il_teamwork_graph_senza_archi_lascia_intatti_quelli_dagli_identificativi(
    stack, activity, pg, monkeypatch
):
    stack.activate()
    _pull_request_with_key(activity)
    stack.jira.add_issue("HELM-2", "Cleanup")
    _fake_twg(monkeypatch)

    job = stack.run_refresh()

    assert job["status"] == "done", job
    edges = _edges(pg)
    assert ("jira:issue:HELM-2", "bitbucket:pr:9", "issue_pr", "payload") in edges
    assert {edge[3] for edge in edges} == {"payload"}


def test_T20_A4_il_teamwork_graph_che_non_risponde_non_ferma_il_replay_e_lascia_gli_archi_payload(
    stack, activity, pg, monkeypatch
):
    stack.activate()
    _pull_request_with_key(activity)
    stack.jira.add_issue("HELM-2", "Cleanup")
    failure = httpx.ConnectError("graph unreachable")
    _fake_twg(
        monkeypatch,
        repo_pull_requests=failure,
        pr_issues=failure,
        issue_pages=failure,
        issue_people=failure,
        issue_dev_links=failure,
    )

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert ("jira:issue:HELM-2", "bitbucket:pr:9", "issue_pr", "payload") in _edges(pg)


def test_T20_A4_un_secondo_aggiorna_non_duplica_gli_archi_del_teamwork_graph(
    stack, activity, pg, monkeypatch
):
    stack.activate()
    _pull_requests_without_keys(stack, activity)
    _fake_twg(monkeypatch, pr_issues=[TWG_PR_EDGE], issue_pages=[TWG_PAGE_EDGE])
    stack.run_refresh()
    before = pg.count("link_map")

    job = stack.run_refresh()

    assert job["status"] == "done", job
    assert pg.count("link_map") == before
    assert before >= 2
