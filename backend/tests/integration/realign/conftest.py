import json
from typing import Any

import httpx
import pytest

from ..replay import conftest as replay_conftest
from ..replay.conftest import JIRA_PREFIX, FakeJira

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
