import logging
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from helmuth.config import get_settings
from helmuth.ingest.atlassian import ATLASSIAN_API

TWG_URL = f"{ATLASSIAN_API}/graphql/twg"
logger = logging.getLogger(__name__)
TIMEOUT_SECONDS = 20.0
PAGE_SIZE = 50
MAX_ISSUES = 100
MAX_FAILURES_IN_A_ROW = 3

Edge = tuple[str, str, str, datetime]

PR_URL = re.compile(r"bitbucket\.org/([^/]+)/([^/]+)/pull-requests/(\d+)")
COMMIT_URL = re.compile(r"bitbucket\.org/([^/]+)/([^/]+)/commits?/([0-9a-f]{7,40})")
PAGE_URL = re.compile(r"/wiki/.*?(?:/pages/|pageId=)(\d+)")
ISSUE_ARI = re.compile(r"^ari:cloud:jira:[^:]*:issue/(\d+)$")
USER_ARI = re.compile(r"^ari:cloud:identity::user/(.+)$")

ISSUE_PULL_REQUESTS = """
query helmuth_issuePullRequests($id: ID!, $first: Int) {
  jiraWorkItemLinkedExternalPullRequests(id: $id, first: $first) {
    edges { node { id data { __typename ... on ExternalPullRequest { url } } } }
  }
}
"""

ISSUE_DEVELOPMENT = """
query helmuth_issueDevelopment($id: ID!, $first: Int) {
  jiraWorkItemDevelopmentArtifacts(id: $id, first: $first) {
    edges {
      node {
        id
        data {
          __typename
          ... on ExternalPullRequest { url }
          ... on ExternalCommit { url }
        }
      }
    }
  }
}
"""

PERSISTED = """
query helmuth_persisted($queryKey: String!, $queryParams: CypherRequestParams, $first: Int) {
  customQuery(queryKey: $queryKey, queryParams: $queryParams, first: $first) {
    edges {
      node {
        columns {
          key
          value {
            __typename
            ... on CypherQueryResultNode {
              id
              data {
                __typename
                ... on ConfluencePage { webUrl }
                ... on ExternalPullRequest { url }
              }
            }
          }
        }
      }
    }
  }
}
"""

REPO_PULL_REQUESTS_CYPHER = (
    "MATCH (repo:ExternalRepository)-[:external_repository_has_external_pull_request]->(pr) "
    "WHERE repo.url = $repositoryUrl RETURN repo, pr"
)
ISSUE_PAGES_CYPHER = (
    "MATCH (issue:JiraWorkItem)-[:content_entity_links_entity]->(page:ConfluencePage) "
    "WHERE issue.ari IN $issueAris RETURN issue, page"
)
ISSUE_PEOPLE_CYPHER = (
    "MATCH (user:AtlassianUser)-[:atlassian_user_assigned_jira_work_item]->(issue:JiraWorkItem) "
    "WHERE issue.ari IN $issueAris RETURN issue, user"
)


class TeamworkGraphUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Graph:
    token: str
    cloud_id: str
    workspace: str | None = None
    slug: str | None = None
    timeout: float = TIMEOUT_SECONDS

    @property
    def context_ari(self) -> str:
        return f"ari:cloud:jira::site/{self.cloud_id}"

    def issue_ari(self, issue_id: str) -> str:
        return f"ari:cloud:jira:{self.cloud_id}:issue/{issue_id}"

    def in_repository(self, workspace: str, slug: str) -> bool:
        if not self.workspace or not self.slug:
            return True
        return (workspace.lower(), slug.lower()) == (self.workspace.lower(), self.slug.lower())


async def _query(graph: Graph, query: str, variables: dict[str, Any]) -> Any:
    headers = {
        "authorization": f"Bearer {graph.token}",
        "accept": "application/json",
        "x-query-context": graph.context_ari,
    }
    async with httpx.AsyncClient(timeout=graph.timeout) as client:
        response = await client.post(
            TWG_URL, headers=headers, json={"query": query, "variables": variables}
        )
    if response.status_code >= 400:
        raise TeamworkGraphUnavailable(f"{response.status_code} from the Teamwork Graph")
    body = response.json() or {}
    if body.get("errors") and not body.get("data"):
        raise TeamworkGraphUnavailable(str(body["errors"])[:300])
    return body.get("data") or {}


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, Mapping):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _code_ref(graph: Graph, url: str) -> tuple[str, str] | None:
    pr = PR_URL.search(url)
    if pr and graph.in_repository(pr.group(1), pr.group(2)):
        return f"bitbucket:pr:{pr.group(3)}", "issue_pr"
    commit = COMMIT_URL.search(url)
    if commit and graph.in_repository(commit.group(1), commit.group(2)):
        return f"bitbucket:commit:{commit.group(3)}", "issue_commit"
    return None


async def _issue_code_edges(graph: Graph, issues: Mapping[str, str], query: str) -> list[Edge]:
    now = datetime.now(UTC)
    edges: list[Edge] = []
    asked = list(issues.items())[:MAX_ISSUES]
    if len(issues) > MAX_ISSUES:
        logger.warning("Teamwork Graph asked for %s of %s issues", MAX_ISSUES, len(issues))
    failures = 0
    in_a_row = 0
    for key, issue_id in asked:
        try:
            data = await _query(graph, query, {"id": graph.issue_ari(issue_id), "first": PAGE_SIZE})
        except httpx.TimeoutException as error:
            raise TeamworkGraphUnavailable("the Teamwork Graph timed out") from error
        except (TeamworkGraphUnavailable, httpx.HTTPError, ValueError) as error:
            failures += 1
            in_a_row += 1
            if in_a_row >= MAX_FAILURES_IN_A_ROW or failures == len(asked):
                raise TeamworkGraphUnavailable(str(error)) from error
            continue
        in_a_row = 0
        for url in _strings(data):
            found = _code_ref(graph, url)
            if found:
                edge = (f"jira:issue:{key}", found[0], found[1], now)
                if edge not in edges:
                    edges.append(edge)
    return edges


def _rows(data: Any) -> Iterator[list[dict[str, Any]]]:
    for edge in ((data or {}).get("customQuery") or {}).get("edges") or []:
        columns = ((edge or {}).get("node") or {}).get("columns") or []
        yield [(column or {}).get("value") or {} for column in columns]


async def _persisted(graph: Graph, query_key: str, params: dict[str, Any]) -> Any:
    if not query_key:
        return {}
    return await _query(
        graph,
        PERSISTED,
        {"queryKey": query_key, "queryParams": params, "first": PAGE_SIZE},
    )


def _issue_key_of(value: Mapping[str, Any], keys_by_id: Mapping[str, str]) -> str | None:
    match = ISSUE_ARI.match(str(value.get("id") or ""))
    return keys_by_id.get(match.group(1)) if match else None


async def repo_pull_requests(graph: Graph, repository_url: str) -> list[Edge]:
    if not graph.workspace or not graph.slug:
        return []
    data = await _persisted(
        graph,
        get_settings().twg_repo_pull_requests_query,
        {"repositoryUrl": repository_url},
    )
    now = datetime.now(UTC)
    repo_ref = f"bitbucket:repo:{graph.workspace}/{graph.slug}"
    edges: list[Edge] = []
    for url in _strings(data):
        found = _code_ref(graph, url)
        if found and found[1] == "issue_pr":
            edge = (repo_ref, found[0], "repo_pr", now)
            if edge not in edges:
                edges.append(edge)
    return edges


async def pr_issues(graph: Graph, issues: Mapping[str, str]) -> list[Edge]:
    return [
        edge
        for edge in await _issue_code_edges(graph, issues, ISSUE_PULL_REQUESTS)
        if edge[2] == "issue_pr"
    ]


async def issue_dev_links(graph: Graph, issues: Mapping[str, str]) -> list[Edge]:
    return await _issue_code_edges(graph, issues, ISSUE_DEVELOPMENT)


async def issue_pages(graph: Graph, issues: Mapping[str, str]) -> list[Edge]:
    if not issues:
        return []
    keys_by_id = {issue_id: key for key, issue_id in issues.items()}
    data = await _persisted(
        graph,
        get_settings().twg_issue_pages_query,
        {"issueAris": [graph.issue_ari(issue_id) for issue_id in issues.values()]},
    )
    now = datetime.now(UTC)
    edges: list[Edge] = []
    for values in _rows(data):
        key = next((k for v in values if (k := _issue_key_of(v, keys_by_id))), None)
        if not key:
            continue
        for url in _strings(values):
            page = PAGE_URL.search(url)
            if page:
                edge = (f"jira:issue:{key}", f"confluence:page:{page.group(1)}", "issue_page", now)
                if edge not in edges:
                    edges.append(edge)
    return edges


async def issue_people(graph: Graph, issues: Mapping[str, str]) -> list[Edge]:
    if not issues:
        return []
    keys_by_id = {issue_id: key for key, issue_id in issues.items()}
    data = await _persisted(
        graph,
        get_settings().twg_issue_people_query,
        {"issueAris": [graph.issue_ari(issue_id) for issue_id in issues.values()]},
    )
    now = datetime.now(UTC)
    edges: list[Edge] = []
    for values in _rows(data):
        key = next((k for v in values if (k := _issue_key_of(v, keys_by_id))), None)
        users = [
            match.group(1)
            for value in values
            if (match := USER_ARI.match(str(value.get("id") or "")))
        ]
        for account in users:
            if key:
                edge = (f"jira:issue:{key}", f"atlassian:user:{account}", "issue_person", now)
                if edge not in edges:
                    edges.append(edge)
    return edges


PERSISTED_QUERIES = {
    "twg_repo_pull_requests_query": ("helmuth_repo_pull_requests", REPO_PULL_REQUESTS_CYPHER),
    "twg_issue_pages_query": ("helmuth_issue_pages", ISSUE_PAGES_CYPHER),
    "twg_issue_people_query": ("helmuth_issue_people", ISSUE_PEOPLE_CYPHER),
}


async def register_persisted_queries(
    site_url: str, authorization: str, app_id: str
) -> dict[str, str]:
    url = f"{site_url.rstrip('/')}/gateway/api/twg/cypher-queries"
    keys: dict[str, str] = {}
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        for setting, (name, cypher) in PERSISTED_QUERIES.items():
            response = await client.post(
                url,
                headers={"authorization": authorization, "accept": "application/json"},
                json={"appId": app_id, "name": name, "cypher": cypher},
            )
            if response.status_code >= 400:
                raise TeamworkGraphUnavailable(
                    f"{name}: {response.status_code} {response.text[:300]}"
                )
            keys[setting] = str((response.json() or {}).get("queryKey") or "")
    return keys
