import asyncio
import datetime as dt
import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from helmuth.ingest.adf import text_to_adf

from ..baseline import conftest as baseline_conftest
from ..baseline.conftest import (
    CLOUD_ID,
    EMBEDDING_DIMENSIONS,
    SYSTEM_TOKEN,
    FakeModels,
    decision_payload,
)

fake_specs = baseline_conftest.fake_specs
system_headers = baseline_conftest.system_headers

PROJECT_KEY = "HELM"
JIRA_PREFIX = f"/ex/jira/{CLOUD_ID}/rest/api/3"
TIME_ZERO = dt.datetime(2025, 1, 1, tzinfo=dt.UTC)
BEFORE_TIME_ZERO = dt.datetime(2024, 6, 1, tzinfo=dt.UTC)
MARKER_KEY = "helmuth:generated"

POSTGRES_STATEMENT = "PostgreSQL as primary database"
POSTGRES_QUOTE = "We use PostgreSQL as the primary database"
MONGO_STATEMENT = "Use MongoDB as the primary database"
MONGO_REPLACEMENT = "MongoDB is the primary database"
README_TEXT = (
    f"# Widgets\n\n## Data\n\n{POSTGRES_QUOTE} for all customer records, see the schema folder.\n"
)
STATUS_CATEGORIES = {"To Do": "new", "In Progress": "indeterminate", "Done": "done"}


def jira_time(moment: dt.datetime) -> str:
    return moment.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "+0000"


@dataclass
class JiraIssue:
    key: str
    summary: str
    description: str
    created: dt.datetime
    updated: dt.datetime
    status: str = "To Do"
    resolution: str | None = None
    labels: list[str] = field(default_factory=list)
    properties: dict[str, Any] = field(default_factory=dict)
    comments: list[dict[str, Any]] = field(default_factory=list)
    changelog: list[dict[str, Any]] = field(default_factory=list)


class FakeJira:
    def __init__(self) -> None:
        self.issues: dict[str, JiraIssue] = {}
        self.requests: list[httpx.Request] = []
        self.searches: list[str] = []
        self.page_size = 100
        self.comment_page_size = 100
        self._last: dt.datetime | None = None
        self._counter = 40000

    def tick(self) -> dt.datetime:
        moment = dt.datetime.now(dt.UTC)
        if self._last is not None and moment <= self._last:
            moment = self._last + dt.timedelta(milliseconds=2)
        self._last = moment
        return moment

    def add_issue(
        self,
        key: str,
        summary: str,
        description: str = "",
        *,
        created: dt.datetime | None = None,
        status: str = "To Do",
        resolution: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> JiraIssue:
        moment = created or self.tick()
        issue = JiraIssue(
            key=key,
            summary=summary,
            description=description,
            created=moment,
            updated=moment,
            status=status,
            resolution=resolution,
            properties=dict(properties or {}),
        )
        self.issues[key] = issue
        return issue

    def comment(self, key: str, text: str, at: dt.datetime | None = None) -> None:
        issue = self.issues[key]
        moment = at or self.tick()
        self._counter += 1
        issue.comments.append(
            {
                "id": str(self._counter),
                "author": {"accountId": "acc-1", "displayName": "Dev"},
                "body": text_to_adf(text),
                "created": jira_time(moment),
                "updated": jira_time(moment),
            }
        )
        issue.updated = max(issue.updated, moment)

    def close(self, key: str, resolution: str, at: dt.datetime | None = None) -> None:
        issue = self.issues[key]
        moment = at or self.tick()
        self._counter += 1
        issue.changelog.append(
            {
                "id": str(self._counter),
                "author": {"accountId": "acc-1", "displayName": "Dev"},
                "created": jira_time(moment),
                "items": [
                    {
                        "field": "status",
                        "fieldtype": "jira",
                        "fromString": issue.status,
                        "toString": "Done",
                    },
                    {
                        "field": "resolution",
                        "fieldtype": "jira",
                        "fromString": issue.resolution,
                        "toString": resolution,
                    },
                ],
            }
        )
        issue.status = "Done"
        issue.resolution = resolution
        issue.updated = max(issue.updated, moment)

    def touch(self, key: str, at: dt.datetime | None = None) -> None:
        issue = self.issues[key]
        issue.updated = max(issue.updated, at or self.tick())

    def route(self, request: httpx.Request) -> httpx.Response | None:
        if request.url.host != "api.atlassian.com" or not request.url.path.startswith(JIRA_PREFIX):
            return None
        self.requests.append(request)
        if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
            return httpx.Response(401, json={"message": "unauthorized"}, request=request)
        rest = request.url.path[len(JIRA_PREFIX) :].rstrip("/")
        parts = rest.strip("/").split("/")
        params = dict(request.url.params)
        body: Any = None
        if request.content:
            body = json.loads(request.content)
        if request.method in ("GET", "POST") and rest == "/search/jql":
            return self._search(request, {**params, **(body or {})})
        if len(parts) >= 2 and parts[0] == "issue" and parts[1] in self.issues:
            issue = self.issues[parts[1]]
            tail = parts[2:]
            if request.method == "GET" and tail == ["comment"]:
                return self._page(
                    request, issue.comments, "comments", params, self.comment_page_size
                )
            if request.method == "GET" and tail == ["changelog"]:
                return self._page(request, issue.changelog, "values", params, 100)
            if request.method == "GET" and len(tail) == 2 and tail[0] == "properties":
                if tail[1] in issue.properties:
                    value = {"key": tail[1], "value": issue.properties[tail[1]]}
                    return httpx.Response(200, json=value, request=request)
                return httpx.Response(404, json={"errorMessages": ["no property"]}, request=request)
        return httpx.Response(404, json={"errorMessages": [f"no route {rest}"]}, request=request)

    def _issue_json(self, issue: JiraIssue, wanted: set[str]) -> dict[str, Any]:
        person = {"accountId": "acc-1", "displayName": "Dev"}
        properties = {
            name: value for name, value in issue.properties.items() if not wanted or name in wanted
        }
        return {
            "id": str(10000 + int(issue.key.rsplit("-", 1)[1])),
            "key": issue.key,
            "fields": {
                "summary": issue.summary,
                "description": text_to_adf(issue.description) if issue.description else None,
                "status": {
                    "name": issue.status,
                    "statusCategory": {"key": STATUS_CATEGORIES[issue.status]},
                },
                "resolution": {"name": issue.resolution} if issue.resolution else None,
                "labels": list(issue.labels),
                "issuetype": {"name": "Task"},
                "created": jira_time(issue.created),
                "updated": jira_time(issue.updated),
                "creator": person,
                "reporter": person,
            },
            "properties": properties,
        }

    def _search(self, request: httpx.Request, args: dict[str, Any]) -> httpx.Response:
        jql = str(args.get("jql", ""))
        self.searches.append(jql)
        found = re.search(r'updated\s*>=\s*"(\d{4}-\d{2}-\d{2} \d{2}:\d{2})"', jql)
        threshold = (
            dt.datetime.strptime(found.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=dt.UTC)
            if found
            else None
        )
        rows = sorted(self.issues.values(), key=lambda issue: (issue.updated, issue.key))
        if threshold is not None:
            rows = [issue for issue in rows if issue.updated >= threshold]
        raw_properties = args.get("properties") or []
        if isinstance(raw_properties, str):
            raw_properties = raw_properties.split(",")
        wanted = {str(name) for name in raw_properties if name}
        size = min(int(args.get("maxResults") or 100), self.page_size)
        start = int(args.get("nextPageToken") or 0)
        window = rows[start : start + size]
        payload: dict[str, Any] = {"issues": [self._issue_json(i, wanted) for i in window]}
        if start + size < len(rows):
            payload["nextPageToken"] = str(start + size)
            payload["isLast"] = False
        else:
            payload["isLast"] = True
        return httpx.Response(200, json=payload, request=request)

    def _page(
        self,
        request: httpx.Request,
        items: list[dict[str, Any]],
        key: str,
        params: dict[str, str],
        cap: int,
    ) -> httpx.Response:
        start = int(params.get("startAt", 0))
        size = min(int(params.get("maxResults", 100)), cap)
        window = items[start : start + size]
        payload = {
            "startAt": start,
            "maxResults": size,
            "total": len(items),
            "isLast": start + size >= len(items),
            key: window,
        }
        return httpx.Response(200, json=payload, request=request)


@pytest.fixture
def jira(fake_bitbucket: Any) -> FakeJira:
    fake = FakeJira()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        handled = fake.route(request)
        if handled is not None:
            return handled
        return original(request, jwks)

    fake_bitbucket.route = route
    return fake


@pytest.fixture
def repository(fake_specs: Any, fake_bitbucket: Any) -> None:
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        if request.url.host == "api.bitbucket.org":
            parts = request.url.path.strip("/").split("/")
            if parts[:2] == ["2.0", "repositories"]:
                if len(parts) == 4:
                    answer = original(request, jwks)
                    data = answer.json()
                    data["mainbranch"] = {"name": "main"}
                    return httpx.Response(200, json=data, request=request)
                if parts[4:7] == ["refs", "branches", "main"]:
                    target = {"hash": "abc123", "date": TIME_ZERO.isoformat()}
                    return httpx.Response(200, json={"target": target}, request=request)
                if len(parts) == 7 and parts[4] == "src" and parts[6] == "README.md":
                    return httpx.Response(200, text=README_TEXT, request=request)
        return original(request, jwks)

    fake_bitbucket.route = route


def _vector(text: str) -> list[float]:
    low = text.lower()
    unique = 10 + int(hashlib.sha256(text.encode()).hexdigest(), 16) % 1500
    vector = [0.0] * EMBEDDING_DIMENSIONS
    if any(marker in low for marker in ("postgres", "mongodb", "database", "data model")):
        vector[1] = 0.8
        vector[unique] = 0.6
    else:
        vector[unique] = 1.0
    return vector


def _verdict(prompt: str) -> dict[str, Any]:
    if "Won't Do" in prompt:
        return {"nli": "entail", "adds_detail": False, "proposes_alternative": False}
    if "We adopt MongoDB" in prompt:
        return {
            "nli": "contradict",
            "adds_detail": False,
            "proposes_alternative": True,
            "new_statement": MONGO_REPLACEMENT,
        }
    if "move to MongoDB" in prompt:
        return {"nli": "contradict", "adds_detail": False, "proposes_alternative": False}
    return {"nli": "neutral", "adds_detail": False, "proposes_alternative": False}


@dataclass
class ReplayModels(FakeModels):
    known_statements: list[str] = field(default_factory=lambda: [POSTGRES_STATEMENT])
    fail_classification_on: dict[str, BaseException] = field(default_factory=dict)
    classification_prompts: list[str] = field(default_factory=list)

    async def call(self, schema: Any, prompt: str) -> Any:
        self.judge_calls.append(prompt)
        if "decisions" in schema.model_fields:
            if self.delay_seconds:
                await asyncio.sleep(self.delay_seconds)
            found: list[dict[str, Any]] = []
            for marker, decisions in self.extractions:
                if marker in prompt:
                    found.extend(decisions)
            return schema.model_validate({"decisions": found})
        if "verdicts" in schema.model_fields:
            self.classification_prompts.append(prompt)
            if self.delay_seconds:
                await asyncio.sleep(self.delay_seconds)
            for marker, failure in self.fail_classification_on.items():
                if marker in prompt:
                    raise failure
            listed = sorted(
                (prompt.index(statement), statement)
                for statement in self.known_statements
                if statement in prompt
            )
            verdicts = [
                {
                    "candidate": position,
                    "rationale": "Judged from the change text",
                    "confidence": 0.9,
                    "new_statement": None,
                    **_verdict(prompt),
                }
                for position, _ in enumerate(listed)
            ]
            return schema.model_validate({"verdicts": verdicts})
        if "area" in schema.model_fields:
            return schema.model_validate({"area": -1})
        raise AssertionError(f"unexpected judge schema {schema.__name__}")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.embed_calls.append(list(texts))
        return [_vector(text) for text in texts]


@pytest.fixture
def models(monkeypatch: pytest.MonkeyPatch) -> ReplayModels:
    fake = ReplayModels(
        extractions=[
            (
                "PostgreSQL as the primary database",
                [decision_payload(POSTGRES_STATEMENT, POSTGRES_QUOTE)],
            ),
            ("MongoDB", [decision_payload(MONGO_STATEMENT, "MongoDB")]),
        ]
    )
    monkeypatch.setattr("helmuth.models.judge.call", fake.call)
    monkeypatch.setattr("helmuth.models.embeddings.embed", fake.embed)
    return fake


@dataclass
class Stack:
    client: Any
    headers: dict[str, str]
    system_headers: dict[str, str]
    jira: FakeJira
    models: ReplayModels

    def wait(self, job_id: str, timeout: float = 40.0) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        last: dict[str, Any] = {}
        while time.monotonic() < deadline:
            response = self.client.get(f"/api/jobs/{job_id}", headers=self.headers)
            assert response.status_code == 200
            last = response.json()
            if last["status"] in ("done", "failed"):
                return last
            time.sleep(0.2)
        raise AssertionError(f"job {job_id} did not finish: {last}")

    def extract_baseline(self) -> None:
        response = self.client.post("/api/baseline/extract", headers=self.system_headers)
        assert response.status_code == 200, response.text
        assert self.wait(response.json()["job_id"])["status"] == "done"

    def confirm(self) -> dict[str, Any]:
        response = self.client.post(
            "/api/baseline/review",
            json={"items": [], "confirm": True},
            headers=self.system_headers,
        )
        assert response.status_code == 200, response.text
        return response.json()

    def activate(self) -> None:
        self.extract_baseline()
        job_id = self.confirm()["job_id"]
        assert job_id is not None
        assert self.wait(job_id)["status"] == "done"

    def refresh(self) -> Any:
        return self.client.post("/api/refresh", headers=self.system_headers)

    def run_refresh(self) -> dict[str, Any]:
        response = self.refresh()
        assert response.status_code == 200, response.text
        return self.wait(response.json()["job_id"])

    def board(self) -> dict[str, Any]:
        response = self.client.get(
            "/api/board", params={"projectKey": PROJECT_KEY}, headers=self.headers
        )
        assert response.status_code == 200
        return response.json()

    def postgres(self) -> dict[str, Any]:
        found = [d for d in self.board()["decisions"] if d["statement"] == POSTGRES_STATEMENT]
        assert len(found) == 1
        return found[0]


@pytest.fixture
def stack(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    board_body: Any,
    models: ReplayModels,
    repository: None,
    jira: FakeJira,
) -> Stack:
    body = board_body()
    body["spec_documents"] = [{"kind": "repo_file", "ref": "README.md"}]
    response = client.post("/api/setup/board", json=body, headers=headers_a)
    assert response.status_code in (200, 201), response.text
    return Stack(
        client=client,
        headers=headers_a,
        system_headers=system_headers,
        jira=jira,
        models=models,
    )
