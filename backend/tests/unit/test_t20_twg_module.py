import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from helmuth.config import Settings
from helmuth.ingest import twg

CLOUD = "cloud-1"
GRAPH = twg.Graph("user-token", CLOUD, "acme", "widgets")
ISSUES = {"HELM-1": "10001", "HELM-2": "10002"}


def _serve(monkeypatch: pytest.MonkeyPatch, answer: Callable[[dict[str, Any]], httpx.Response]):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return answer(json.loads(request.content))

    real = httpx.AsyncClient

    def client(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        return real(*args, transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(twg.httpx, "AsyncClient", client)
    return seen


def _urls(*urls: str) -> dict[str, Any]:
    return {
        "data": {
            "result": {
                "edges": [
                    {"node": {"__typename": "ExternalPullRequest", "url": url}} for url in urls
                ]
            }
        }
    }


def test_T20_A4_pr_issues_legge_le_pr_del_repository_della_board(monkeypatch):
    def answer(body: dict[str, Any]) -> httpx.Response:
        if body["variables"]["id"].endswith("/10001"):
            return httpx.Response(
                200,
                json=_urls(
                    "https://bitbucket.org/acme/widgets/pull-requests/7",
                    "https://bitbucket.org/other/repo/pull-requests/9",
                ),
            )
        return httpx.Response(200, json=_urls())

    seen = _serve(monkeypatch, answer)

    edges = asyncio.run(twg.pr_issues(GRAPH, ISSUES))

    assert [(a, b, c) for a, b, c, _ in edges] == [
        ("jira:issue:HELM-1", "bitbucket:pr:7", "issue_pr")
    ]
    assert seen[0].url == httpx.URL(twg.TWG_URL)
    assert seen[0].headers["authorization"] == "Bearer user-token"
    assert seen[0].headers["x-query-context"] == f"ari:cloud:jira::site/{CLOUD}"
    assert json.loads(seen[0].content)["variables"]["id"] == f"ari:cloud:jira:{CLOUD}:issue/10001"


def test_T20_A4_issue_dev_links_legge_pr_e_commit(monkeypatch):
    sha = "9f2c1d7a5b3e4c6d8a0b1c2d3e4f5a6b7c8d9e0f"
    _serve(
        monkeypatch,
        lambda body: httpx.Response(
            200,
            json=_urls(
                "https://bitbucket.org/acme/widgets/pull-requests/3",
                f"https://bitbucket.org/acme/widgets/commits/{sha}",
            ),
        ),
    )

    edges = asyncio.run(twg.issue_dev_links(GRAPH, {"HELM-1": "10001"}))

    assert {(a, b, c) for a, b, c, _ in edges} == {
        ("jira:issue:HELM-1", "bitbucket:pr:3", "issue_pr"),
        ("jira:issue:HELM-1", f"bitbucket:commit:{sha}", "issue_commit"),
    }


def test_T20_A4_una_issue_che_fallisce_non_toglie_gli_archi_delle_altre(monkeypatch):
    def answer(body: dict[str, Any]) -> httpx.Response:
        if body["variables"]["id"].endswith("/10001"):
            return httpx.Response(500, json={})
        return httpx.Response(200, json=_urls("https://bitbucket.org/acme/widgets/pull-requests/8"))

    _serve(monkeypatch, answer)

    edges = asyncio.run(twg.pr_issues(GRAPH, ISSUES))

    assert [(a, b) for a, b, _, _ in edges] == [("jira:issue:HELM-2", "bitbucket:pr:8")]


def test_T20_A4_se_tutte_le_issue_falliscono_il_teamwork_graph_non_risponde(monkeypatch):
    _serve(monkeypatch, lambda body: httpx.Response(403, json={}))

    with pytest.raises(twg.TeamworkGraphUnavailable):
        asyncio.run(twg.pr_issues(GRAPH, ISSUES))


def test_T20_A4_errori_graphql_senza_dati_sono_teamwork_graph_non_disponibile(monkeypatch):
    _serve(monkeypatch, lambda body: httpx.Response(200, json={"errors": [{"message": "no"}]}))

    with pytest.raises(twg.TeamworkGraphUnavailable):
        asyncio.run(twg.pr_issues(GRAPH, {"HELM-1": "10001"}))


def _remote_link_row(key: str, issue_id: str, url: str) -> dict[str, Any]:
    return {
        "node": {
            "columns": [
                {
                    "key": "issue",
                    "value": {
                        "id": f"ari:cloud:jira:{CLOUD}:issue/{issue_id}",
                        "data": {"__typename": "JiraWorkItem", "key": key},
                    },
                },
                {
                    "key": "link",
                    "value": {
                        "id": "ari:remote-link",
                        "data": {"__typename": "JiraWorkItemRemoteLink", "webUrl": url},
                    },
                },
            ]
        }
    }


def test_T20_A1_issue_pages_legge_i_link_remoti_verso_confluence(monkeypatch):
    monkeypatch.setattr(twg, "get_settings", lambda: Settings(twg_issue_pages_query="key-pages"))
    rows = [
        _remote_link_row(
            "HELM-2",
            "10002",
            "https://site.atlassian.net/wiki/pages/viewpage.action?pageId=2654209",
        ),
        _remote_link_row("HELM-1", "10001", "https://www.loom.com/share/9d9ea1f5a90c"),
    ]
    seen = _serve(
        monkeypatch,
        lambda body: httpx.Response(200, json={"data": {"customQuery": {"edges": rows}}}),
    )

    edges = asyncio.run(twg.issue_pages(GRAPH, ISSUES))

    assert [(a, b, c) for a, b, c, _ in edges] == [
        ("jira:issue:HELM-2", "confluence:page:2654209", "issue_page")
    ]
    variables = json.loads(seen[0].content)["variables"]
    assert variables["queryKey"] == "key-pages"
    assert variables["queryParams"] == {
        "issueAris": [f"ari:cloud:jira:{CLOUD}:issue/10001", f"ari:cloud:jira:{CLOUD}:issue/10002"]
    }


def test_T20_A1_senza_chiave_della_query_persistita_non_chiama_il_teamwork_graph(monkeypatch):
    monkeypatch.setattr(twg, "get_settings", lambda: Settings(twg_issue_pages_query=""))
    seen = _serve(monkeypatch, lambda body: httpx.Response(500, json={}))

    assert asyncio.run(twg.issue_pages(GRAPH, ISSUES)) == []
    assert seen == []


def test_T20_A4_al_primo_timeout_il_teamwork_graph_smette_di_chiamare(monkeypatch):
    def answer(body: dict[str, Any]) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    seen = _serve(monkeypatch, answer)
    many = {f"HELM-{n}": str(10000 + n) for n in range(1, 20)}

    with pytest.raises(twg.TeamworkGraphUnavailable):
        asyncio.run(twg.pr_issues(GRAPH, many))
    assert len(seen) == 1


def test_T20_A4_dopo_tre_errori_di_fila_il_teamwork_graph_smette_di_chiamare(monkeypatch):
    seen = _serve(monkeypatch, lambda body: httpx.Response(502, json={}))
    many = {f"HELM-{n}": str(10000 + n) for n in range(1, 20)}

    with pytest.raises(twg.TeamworkGraphUnavailable):
        asyncio.run(twg.pr_issues(GRAPH, many))
    assert len(seen) == 3


def test_T20_A4_riconosce_le_pr_con_gli_identificativi_interni_di_bitbucket(monkeypatch):
    repo = "{d750eab8-c7ec-4457-aff6-f104a15e6d51}"
    workspace = "{b968ca2c-bf7d-4ced-abd8-9420d15d53d1}"
    graph = twg.Graph("user-token", CLOUD, "gr161803", "ledgerly", repository_uuid=repo)
    _serve(
        monkeypatch,
        lambda body: httpx.Response(
            200,
            json=_urls(
                f"https://bitbucket.org/{workspace}/{repo}/pull-requests/2",
                f"https://bitbucket.org/{workspace}/{{0000}}/pull-requests/5",
            ),
        ),
    )

    edges = asyncio.run(twg.pr_issues(graph, {"LEDG-5": "10005"}))

    assert [(a, b) for a, b, _, _ in edges] == [("jira:issue:LEDG-5", "bitbucket:pr:2")]


def test_T20_A4_le_query_curate_chiedono_al_massimo_25_elementi_senza_campi_inesistenti():
    for query in (twg.ISSUE_PULL_REQUESTS, twg.ISSUE_DEVELOPMENT):
        assert " id " not in query.replace("(id:", "")
        assert "data {" not in query
    assert twg.PAGE_SIZE <= 25
