from typing import Any

import httpx
import pytest

from .data import REPO_URL

PARAMS = {"jira_project_key": "HELM", "repository_url": REPO_URL}
TWG_FUNCTIONS = (
    "repo_pull_requests",
    "pr_issues",
    "issue_pages",
    "issue_people",
    "issue_dev_links",
)


def _twg_answers(monkeypatch: pytest.MonkeyPatch, outcome: Any) -> None:
    for name in TWG_FUNCTIONS:

        async def call(*args: Any, _outcome: Any = outcome, **kwargs: Any) -> Any:
            if isinstance(_outcome, BaseException):
                raise _outcome
            return list(_outcome)

        monkeypatch.setattr(f"helmuth.ingest.twg.{name}", call)


def test_T20_A1_suggested_docs_requires_forge_token(client):
    response = client.get("/api/setup/suggested-docs", params=PARAMS)
    assert response.status_code == 401


def test_T20_A1_when_teamwork_graph_has_no_edges_list_is_empty(client, headers_a, monkeypatch):
    _twg_answers(monkeypatch, [])

    response = client.get("/api/setup/suggested-docs", params=PARAMS, headers=headers_a)

    assert response.status_code == 200, response.text
    assert response.json() == {"pages": []}


def test_T20_A1_when_teamwork_graph_does_not_answer_list_is_empty_and_not_an_error(
    client, headers_a, monkeypatch
):
    _twg_answers(monkeypatch, httpx.ConnectError("graph unreachable"))

    response = client.get("/api/setup/suggested-docs", params=PARAMS, headers=headers_a)

    assert response.status_code == 200, response.text
    assert response.json() == {"pages": []}
