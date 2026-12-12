import json
from typing import Any

import httpx
import pytest

from ..replay import conftest as replay_conftest
from ..replay.conftest import JIRA_PREFIX, POSTGRES_QUOTE, TIME_ZERO, FakeJira, ReplayModels
from ..sources.conftest import (
    CONFLUENCE_PAGES,
    FakeConfluence,
    LinkedJira,
    _wrap,
    build_stack,
    iso,
)

fake_specs = replay_conftest.fake_specs
system_headers = replay_conftest.system_headers
models = replay_conftest.models
stack = replay_conftest.stack
repository = replay_conftest.repository

USER_TOKEN = "user-token-1"
BROWSE_URL = "https://site.example.net/browse"


class WritableJira(FakeJira):
    def __init__(self) -> None:
        super().__init__()
        self.deny_create = False
        self.created: list[dict[str, Any]] = []
        self.user_requests: list[httpx.Request] = []
        self._next_key = 100

    def properties_of(self, key: str) -> dict[str, Any]:
        for item in self.created:
            if item["key"] == key:
                return item["properties"]
        raise AssertionError(f"issue {key} was not created")

    def route(self, request: httpx.Request) -> httpx.Response | None:
        if request.url.host != "api.atlassian.com" or not request.url.path.startswith(JIRA_PREFIX):
            return None
        if request.headers.get("authorization") == f"Bearer {USER_TOKEN}":
            self.user_requests.append(request)
            return self._as_user(request)
        return super().route(request)

    def _as_user(self, request: httpx.Request) -> httpx.Response:
        rest = request.url.path[len(JIRA_PREFIX) :].rstrip("/")
        parts = rest.strip("/").split("/")
        params = dict(request.url.params)
        body: Any = json.loads(request.content) if request.content else None
        if request.method == "GET" and rest == "/mypermissions":
            wanted = [name for name in params.get("permissions", "").split(",") if name]
            granted = {name: {"havePermission": True} for name in wanted}
            return httpx.Response(200, json={"permissions": granted}, request=request)
        if request.method == "GET" and rest == "/user/assignable/search":
            people = [{"accountId": "acc-1", "displayName": "Dev", "active": True}]
            return httpx.Response(200, json=people, request=request)
        if request.method == "GET" and parts[:2] == ["issue", "createmeta"]:
            kinds = [{"id": "10001", "name": "Task", "subtask": False}]
            return httpx.Response(200, json={"issueTypes": kinds}, request=request)
        if request.method == "POST" and rest == "/issue":
            if self.deny_create:
                payload = {"errorMessages": ["You do not have permission to create issues"]}
                return httpx.Response(403, json=payload, request=request)
            self._next_key += 1
            key = f"HELM-{self._next_key}"
            properties = {
                str(item["key"]): item.get("value") for item in (body or {}).get("properties") or []
            }
            self.created.append(
                {"key": key, "fields": (body or {}).get("fields", {}), "properties": properties}
            )
            payload = {"id": str(20000 + self._next_key), "key": key, "self": f"{BROWSE_URL}/{key}"}
            return httpx.Response(201, json=payload, request=request)
        if len(parts) == 4 and parts[0] == "issue" and parts[2] == "properties":
            key, name = parts[1], parts[3]
            known = {item["key"] for item in self.created}
            if key not in known:
                return httpx.Response(404, json={"errorMessages": ["no issue"]}, request=request)
            if request.method == "PUT":
                self.properties_of(key)[name] = body
                return httpx.Response(200, request=request)
            if request.method == "GET":
                properties = self.properties_of(key)
                if name in properties:
                    value = {"key": name, "value": properties[name]}
                    return httpx.Response(200, json=value, request=request)
                return httpx.Response(404, json={"errorMessages": ["no property"]}, request=request)
        return httpx.Response(404, json={"errorMessages": [f"no route {rest}"]}, request=request)


@pytest.fixture
def jira(fake_bitbucket: Any) -> WritableJira:
    fake = WritableJira()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        handled = fake.route(request)
        if handled is not None:
            return handled
        return original(request, jwks)

    fake_bitbucket.route = route
    return fake


@pytest.fixture
def user_headers(headers_a: dict[str, str]) -> dict[str, str]:
    return {**headers_a, "x-forge-oauth-user": USER_TOKEN}


PAGE = "7001"
PAGE_TITLE = "Data layer decisions"
INTRO_BLOCK = "<p>Intro paragraph that stays.</p>"
DECISION_BLOCK = f"<p>{POSTGRES_QUOTE} for all customer records, see the schema folder.</p>"
TAIL_BLOCK = "<ul><li>Unrelated item stays.</li></ul>"
PAGE_BODY = f"<h1>Data</h1>{INTRO_BLOCK}{DECISION_BLOCK}{TAIL_BLOCK}"
EDITED_INTRO = "<p>Intro paragraph edited by a colleague.</p>"
EDITED_BODY = f"<h1>Data</h1>{EDITED_INTRO}{DECISION_BLOCK}{TAIL_BLOCK}"
NEW_TEXT = "MongoDB is the primary database for all customer records."
SECOND_TEXT = "CockroachDB is the primary database for all customer records."
COCKROACH_STATEMENT = "CockroachDB is the primary database"


class WritableConfluence(FakeConfluence):
    def __init__(self) -> None:
        super().__init__()
        self.writes: list[dict[str, Any]] = []
        self.rejected: list[httpx.Request] = []
        self.deny_write = False

    def route(self, request: httpx.Request) -> httpx.Response | None:
        path = request.url.path
        if request.url.host != "api.atlassian.com" or not path.startswith(CONFLUENCE_PAGES):
            return None
        rest = path[len(CONFLUENCE_PAGES) :].strip("/").split("/")
        page_id, tail = rest[0], rest[1:]
        if page_id not in self.pages or tail:
            return super().route(request)
        auth = request.headers.get("authorization")
        if request.method == "PUT":
            return self._write(request, page_id, auth)
        if auth == f"Bearer {USER_TOKEN}":
            return self._read(request, page_id)
        return super().route(request)

    def _read(self, request: httpx.Request, page_id: str) -> httpx.Response:
        self.requests.append(request)
        versions = self.pages[page_id]
        number = int(request.url.params.get("version") or len(versions))
        found = [v for v in versions if v.number == number]
        if not found:
            return httpx.Response(404, json={"message": "no version"}, request=request)
        payload = {
            "id": page_id,
            "status": "current",
            "title": self.titles.get(page_id, ""),
            "version": {"number": number, "createdAt": iso(found[0].created_at)},
            "body": {"storage": {"representation": "storage", "value": found[0].body}},
        }
        return httpx.Response(200, json=payload, request=request)

    def _write(self, request: httpx.Request, page_id: str, auth: str | None) -> httpx.Response:
        self.requests.append(request)
        if auth != f"Bearer {USER_TOKEN}":
            self.rejected.append(request)
            return httpx.Response(403, json={"message": "forbidden"}, request=request)
        if self.deny_write:
            return httpx.Response(403, json={"message": "no edit permission"}, request=request)
        body = json.loads(request.content)
        expected = len(self.pages[page_id]) + 1
        if body["version"]["number"] != expected:
            return httpx.Response(409, json={"message": "version conflict"}, request=request)
        self.add_version(page_id, body["body"]["value"])
        self.writes.append(
            {
                "authorization": auth,
                "page_id": page_id,
                "title": body.get("title"),
                "body": body["body"]["value"],
                "version": expected,
            }
        )
        payload = {"id": page_id, "version": {"number": expected}}
        return httpx.Response(200, json=payload, request=request)

    def latest(self, page_id: str = PAGE) -> str:
        return self.pages[page_id][-1].body


class PageJira(LinkedJira, WritableJira):
    pass


class RewriteJudge:
    def __init__(self, models: ReplayModels) -> None:
        self.models = models
        self.text = NEW_TEXT
        self.calls: list[str] = []
        self.contradictions: dict[str, str] = {}

    async def call(self, schema: Any, prompt: str) -> Any:
        fields = schema.model_fields
        if "verdicts" in fields:
            result = await self.models.call(schema, prompt)
            for marker, statement in self.contradictions.items():
                if marker in prompt:
                    data = result.model_dump()
                    for verdict in data["verdicts"]:
                        verdict.update(
                            nli="contradict",
                            adds_detail=False,
                            proposes_alternative=True,
                            new_statement=statement,
                        )
                    return schema.model_validate(data)
            return result
        if "same" in fields:
            return schema.model_validate({"same": True})
        if "decisions" in fields or "area" in fields:
            return await self.models.call(schema, prompt)
        self.calls.append(prompt)
        data: dict[str, Any] = {}
        for name, field in fields.items():
            if field.annotation is str:
                data[name] = self.text
            elif field.annotation is bool:
                data[name] = False
            elif field.annotation in (int, float):
                data[name] = 1
            elif field.is_required():
                data[name] = []
        return schema.model_validate(data)


@pytest.fixture
def judge(models: ReplayModels, monkeypatch: pytest.MonkeyPatch) -> RewriteJudge:
    fake = RewriteJudge(models)
    monkeypatch.setattr("helmuth.models.judge.call", fake.call)
    return fake


@pytest.fixture
def wiki(fake_bitbucket: Any, fake_specs: Any) -> WritableConfluence:
    fake = WritableConfluence()
    _wrap(fake_bitbucket, fake.route)
    fake.add_page(PAGE, PAGE_TITLE, PAGE_BODY, TIME_ZERO)
    return fake


@pytest.fixture
def page_jira(fake_bitbucket: Any) -> PageJira:
    fake = PageJira()
    _wrap(fake_bitbucket, fake.route)
    return fake


@pytest.fixture
def page_stack(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    board_body: Any,
    judge: RewriteJudge,
    repository: None,
    page_jira: PageJira,
    wiki: WritableConfluence,
) -> Any:
    documents = [{"kind": "confluence", "ref": PAGE}]
    return build_stack(
        client, headers_a, system_headers, board_body, judge.models, page_jira, documents
    )
