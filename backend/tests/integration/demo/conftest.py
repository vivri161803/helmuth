import datetime as dt
import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

import helmuth

from ..baseline import conftest as baseline_conftest
from ..baseline.conftest import CLOUD_ID, SYSTEM_TOKEN, decision_payload

fake_models = baseline_conftest.fake_models
system_headers = baseline_conftest.system_headers

PROJECT_KEY = "HELM"
SPACE_KEY = "ENG"
JIRA_PREFIX = f"/ex/jira/{CLOUD_ID}/rest/api/3"
CONFLUENCE_PREFIX = f"/ex/confluence/{CLOUD_ID}/wiki/api/v2"
SCENARIO_PATH = Path(helmuth.__file__).parent / "demo" / "scenario.yaml"
ALL_PERMISSIONS = {"CREATE_ISSUES", "TRANSITION_ISSUES", "ADD_COMMENTS", "EDIT_ISSUES"}
STATUSES = {
    "To Do": ("1", "new"),
    "In Progress": ("3", "indeterminate"),
    "Done": ("5", "done"),
}
RESOLUTIONS = {"Done": "10000", "Won't Do": "10001"}
TASK_TYPE = {"id": "10002", "name": "Task", "subtask": False}


def to_dt(value: Any) -> dt.datetime:
    if isinstance(value, dt.datetime):
        parsed = value
    elif isinstance(value, dt.date):
        parsed = dt.datetime(value.year, value.month, value.day)
    else:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.UTC)
    return parsed


@dataclass
class Write:
    seq: int
    service: str
    method: str
    path: str
    body: Any


@dataclass
class FakeIssue:
    key: str
    seq: int
    fields: dict[str, Any]
    status: str = "To Do"
    resolution: str | None = None
    labels: list[str] = field(default_factory=list)
    properties: dict[str, Any] = field(default_factory=dict)
    comments: list[dict[str, Any]] = field(default_factory=list)
    remote_links: list[dict[str, Any]] = field(default_factory=list)
    transitions_done: list[str] = field(default_factory=list)

    @property
    def category(self) -> str:
        return STATUSES[self.status][1]


@dataclass
class FakePage:
    id: str
    seq: int
    space_id: str
    title: str
    versions: list[str] = field(default_factory=list)
    properties: dict[str, Any] = field(default_factory=dict)
    property_ids: dict[str, str] = field(default_factory=dict)


class FakeAtlassian:
    def __init__(self) -> None:
        self.writes: list[Write] = []
        self.requests: list[httpx.Request] = []
        self.granted = set(ALL_PERMISSIONS)
        self.done_available = True
        self.wont_do_resolution = True
        self.fail_page_creation = False
        self.spaces = {SPACE_KEY: ("101", "Engineering"), "OPS": ("102", "Operations")}
        self.issues: dict[str, FakeIssue] = {}
        self.pages: dict[str, FakePage] = {}
        self.permission_queries: list[dict[str, str]] = []
        self._counter = 0
        self._comment_counter = 20000

    def _tick(self) -> int:
        self._counter += 1
        return self._counter

    def _record(self, service: str, request: httpx.Request, rest: str, body: Any) -> None:
        self.writes.append(Write(self._tick(), service, request.method, rest, body))

    def writes_for(self, service: str) -> list[Write]:
        return [write for write in self.writes if write.service == service]

    def issue_by_summary(self, summary: str) -> FakeIssue:
        found = [i for i in self.issues.values() if i.fields.get("summary") == summary]
        assert len(found) == 1, f"issue {summary!r} created {len(found)} times"
        return found[0]

    def page_by_title(self, title: str) -> FakePage:
        found = [p for p in self.pages.values() if p.title == title]
        assert len(found) == 1, f"page {title!r} created {len(found)} times"
        return found[0]

    def route(self, request: httpx.Request) -> httpx.Response | None:
        host = request.url.host
        path = request.url.path
        if host != "api.atlassian.com":
            return None
        if path.startswith(JIRA_PREFIX):
            service, rest = "jira", path[len(JIRA_PREFIX) :]
        elif path.startswith(CONFLUENCE_PREFIX):
            service, rest = "confluence", path[len(CONFLUENCE_PREFIX) :]
        else:
            return None
        self.requests.append(request)
        if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
            return httpx.Response(401, json={"message": "unauthorized"}, request=request)
        body = json.loads(request.content) if request.content else None
        if request.method != "GET":
            self._record(service, request, rest, body)
        handler = self._jira if service == "jira" else self._confluence
        status, payload = handler(request, rest.rstrip("/"), body)
        if payload is None:
            return httpx.Response(status, request=request)
        return httpx.Response(status, json=payload, request=request)

    def _jira(self, request: httpx.Request, rest: str, body: Any) -> tuple[int, Any]:
        method = request.method
        params = dict(request.url.params)
        parts = rest.strip("/").split("/")
        if method == "GET" and rest == "/mypermissions":
            self.permission_queries.append(params)
            asked = [p for p in params.get("permissions", "").split(",") if p]
            permissions = {
                name: {"key": name, "havePermission": name in self.granted} for name in asked
            }
            return 200, {"permissions": permissions}
        if method == "GET" and rest.startswith("/issue/createmeta"):
            return 200, {"issueTypes": [TASK_TYPE], "values": [TASK_TYPE]}
        if method == "POST" and rest == "/issue":
            return self._create_issue(body)
        if len(parts) >= 2 and parts[0] == "issue" and parts[1] in self.issues:
            return self._issue_call(method, parts, params, body)
        return 404, {"errorMessages": [f"no route {method} {rest}"]}

    def _create_issue(self, body: Any) -> tuple[int, Any]:
        fields = (body or {}).get("fields", {})
        if (fields.get("project") or {}).get("key") != PROJECT_KEY:
            return 400, {"errors": {"project": "unknown project"}}
        kind = fields.get("issuetype") or {}
        if kind.get("name") != "Task" and kind.get("id") != TASK_TYPE["id"]:
            return 400, {"errors": {"issuetype": "unknown issue type"}}
        number = len(self.issues) + 1
        key = f"{PROJECT_KEY}-{number}"
        self.issues[key] = FakeIssue(key=key, seq=self._tick(), fields=fields)
        return 201, {"id": str(10000 + number), "key": key}

    def _transitions(self, issue: FakeIssue) -> list[dict[str, Any]]:
        listed = []
        for name, (status_id, category) in STATUSES.items():
            if name == issue.status or (category == "done" and not self.done_available):
                continue
            transition: dict[str, Any] = {
                "id": f"t-{status_id}",
                "name": name,
                "to": {"id": status_id, "name": name, "statusCategory": {"key": category}},
                "fields": {},
            }
            if category == "done":
                allowed = [
                    {"id": RESOLUTIONS[label], "name": label}
                    for label in RESOLUTIONS
                    if label != "Won't Do" or self.wont_do_resolution
                ]
                transition["fields"] = {"resolution": {"required": False, "allowedValues": allowed}}
            listed.append(transition)
        return listed

    def _issue_call(
        self, method: str, parts: list[str], params: dict[str, str], body: Any
    ) -> tuple[int, Any]:
        issue = self.issues[parts[1]]
        tail = parts[2:]
        if method == "PUT" and tail[:1] == ["properties"] and len(tail) == 2:
            issue.properties[tail[1]] = body
            return 200, None
        if method == "POST" and tail == ["comment"]:
            self._comment_counter += 1
            comment = {"id": str(self._comment_counter), "body": (body or {}).get("body")}
            issue.comments.append(comment)
            return 201, {"id": comment["id"]}
        if method == "GET" and tail == ["transitions"]:
            return 200, {"transitions": self._transitions(issue)}
        if method == "POST" and tail == ["transitions"]:
            return self._transition(issue, body)
        if method == "PUT" and tail == []:
            self._apply_labels(issue, body)
            return 204, None
        if method == "POST" and tail == ["remotelink"]:
            issue.remote_links.append((body or {}).get("object", {}))
            return 201, {"id": 30000 + len(issue.remote_links)}
        return 404, {"errorMessages": ["no route"]}

    def _apply_labels(self, issue: FakeIssue, body: Any) -> None:
        body = body or {}
        for entry in (body.get("update") or {}).get("labels", []):
            if "add" in entry and entry["add"] not in issue.labels:
                issue.labels.append(entry["add"])
        labels = (body.get("fields") or {}).get("labels")
        if labels is not None:
            for label in labels:
                if label not in issue.labels:
                    issue.labels.append(label)

    def _transition(self, issue: FakeIssue, body: Any) -> tuple[int, Any]:
        chosen = ((body or {}).get("transition") or {}).get("id")
        available = {t["id"]: t for t in self._transitions(issue)}
        if chosen not in available:
            return 400, {"errorMessages": ["transition not available"]}
        transition = available[chosen]
        resolution = ((body or {}).get("fields") or {}).get("resolution")
        if resolution:
            allowed = transition["fields"].get("resolution", {}).get("allowedValues", [])
            names = {a["name"] for a in allowed} | {a["id"] for a in allowed}
            if (resolution.get("name") or resolution.get("id")) not in names:
                return 400, {"errors": {"resolution": "invalid resolution"}}
            by_id = {a["id"]: a["name"] for a in allowed}
            issue.resolution = resolution.get("name") or by_id[resolution["id"]]
        self._apply_labels(issue, body)
        issue.status = transition["name"]
        issue.transitions_done.append(transition["name"])
        return 204, None

    def _confluence(self, request: httpx.Request, rest: str, body: Any) -> tuple[int, Any]:
        method = request.method
        params = dict(request.url.params)
        parts = rest.strip("/").split("/")
        if method == "GET" and rest == "/spaces":
            wanted = [k for k in params.get("keys", "").split(",") if k]
            results = [
                {"id": space_id, "key": key, "name": name}
                for key, (space_id, name) in self.spaces.items()
                if not wanted or key in wanted
            ]
            return 200, {"results": results, "_links": {}}
        if method == "POST" and rest == "/pages":
            return self._create_page(body)
        if parts[0] == "pages" and len(parts) >= 2 and parts[1] in self.pages:
            return self._page_call(method, parts, params, body)
        return 404, {"message": f"no route {method} {rest}"}

    def _create_page(self, body: Any) -> tuple[int, Any]:
        body = body or {}
        if self.fail_page_creation:
            return 400, {"message": "cannot create page"}
        if body.get("spaceId") not in {space_id for space_id, _ in self.spaces.values()}:
            return 400, {"message": "unknown space"}
        page_id = str(5000 + len(self.pages) + 1)
        value = (body.get("body") or {}).get("value", "")
        self.pages[page_id] = FakePage(
            id=page_id,
            seq=self._tick(),
            space_id=body["spaceId"],
            title=body.get("title", ""),
            versions=[value],
        )
        return 200, {
            "id": page_id,
            "title": body.get("title"),
            "spaceId": body["spaceId"],
            "version": {"number": 1},
        }

    def _page_call(
        self, method: str, parts: list[str], params: dict[str, str], body: Any
    ) -> tuple[int, Any]:
        page = self.pages[parts[1]]
        tail = parts[2:]
        if method == "GET" and tail == []:
            return 200, {
                "id": page.id,
                "status": "current",
                "title": page.title,
                "version": {
                    "number": len(page.versions),
                    "createdAt": dt.datetime.now(dt.UTC).isoformat(),
                },
                "body": {"storage": {"representation": "storage", "value": page.versions[-1]}},
            }
        if method == "PUT" and tail == []:
            number = ((body or {}).get("version") or {}).get("number")
            if number != len(page.versions) + 1:
                return 409, {"message": "version conflict"}
            page.versions.append(((body or {}).get("body") or {}).get("value", ""))
            return 200, {"id": page.id, "version": {"number": number}}
        if tail[:1] == ["properties"]:
            return self._page_property(page, method, tail[1:], params, body)
        return 404, {"message": "no route"}

    def _page_property(
        self, page: FakePage, method: str, tail: list[str], params: dict[str, str], body: Any
    ) -> tuple[int, Any]:
        body = body or {}
        if method == "GET" and tail == []:
            key = params.get("key")
            results = [
                {"id": page.property_ids[k], "key": k, "value": v, "version": {"number": 1}}
                for k, v in page.properties.items()
                if key is None or k == key
            ]
            return 200, {"results": results}
        if method == "POST" and tail == []:
            if body.get("key") in page.properties:
                return 409, {"message": "property exists"}
            page.properties[body["key"]] = body.get("value")
            page.property_ids[body["key"]] = f"prop-{page.id}-{len(page.properties)}"
            return 200, {"id": page.property_ids[body["key"]], "key": body["key"]}
        if method == "PUT" and len(tail) == 1:
            for key, property_id in page.property_ids.items():
                if property_id == tail[0]:
                    page.properties[key] = body.get("value")
                    return 200, {"id": property_id, "key": key}
        return 404, {"message": "no route"}


@pytest.fixture
def scenario() -> dict[str, Any]:
    from helmuth.demo.scenario import shifted_to

    raw = yaml.safe_load(SCENARIO_PATH.read_text(encoding="utf-8"))
    return shifted_to(raw, dt.datetime.now(dt.UTC).date())


@pytest.fixture
def atlassian(fake_bitbucket: Any) -> FakeAtlassian:
    fake = FakeAtlassian()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        handled = fake.route(request)
        if handled is not None:
            return handled
        return original(request, jwks)

    fake_bitbucket.route = route
    return fake


@pytest.fixture
def demo_models(fake_models: Any, scenario: dict[str, Any]) -> Any:
    by_id = {decision["id"]: decision for decision in scenario["decisions"]}
    fake_models.extractions = [
        (
            "Kafka topics",
            [decision_payload(by_id["D1"]["statement"], by_id["D1"]["quote"])],
        ),
        (
            "Apache 2.0",
            [decision_payload(by_id["D29"]["statement"], by_id["D29"]["quote"])],
        ),
    ]
    return fake_models


@dataclass
class Demo:
    client: Any
    headers: dict[str, str]
    system_headers: dict[str, str]
    scenario: dict[str, Any]

    def start(self, project_key: str = PROJECT_KEY, space_key: str = SPACE_KEY) -> Any:
        return self.client.post(
            "/api/setup/demo",
            json={"jira_project_key": project_key, "confluence_space_key": space_key},
            headers=self.system_headers,
        )

    def job(self, job_id: str) -> dict[str, Any]:
        response = self.client.get(f"/api/jobs/{job_id}", headers=self.headers)
        assert response.status_code == 200
        return response.json()

    def wait(self, job_id: str, timeout: float = 60.0) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        last: dict[str, Any] = {}
        while time.monotonic() < deadline:
            last = self.job(job_id)
            if last["status"] in ("done", "failed"):
                return last
            time.sleep(0.2)
        raise AssertionError(f"job {job_id} did not finish: {last}")

    def board(self, project_key: str = PROJECT_KEY) -> dict[str, Any]:
        response = self.client.get(
            "/api/board", params={"projectKey": project_key}, headers=self.headers
        )
        assert response.status_code == 200, response.text
        return response.json()

    def run(self) -> dict[str, Any]:
        response = self.start()
        assert response.status_code in (200, 201, 202), response.text
        return self.wait(response.json()["job_id"])

    def wait_extraction(self, timeout: float = 60.0) -> dict[str, Any]:
        deadline = time.monotonic() + timeout
        job: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            job = self.board()["job"]
            if job and job["type"] == "build_baseline" and job["status"] in ("done", "failed"):
                return self.job(job["id"])
            time.sleep(0.2)
        raise AssertionError(f"build_baseline did not finish: {job}")

    def run_all(self) -> dict[str, Any]:
        loaded = self.run()
        assert loaded["status"] == "done", loaded
        extraction = self.wait_extraction()
        assert extraction["status"] == "done", extraction
        return loaded


@pytest.fixture
def demo(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    scenario: dict[str, Any],
    atlassian: FakeAtlassian,
    demo_models: Any,
) -> Demo:
    return Demo(client=client, headers=headers_a, system_headers=system_headers, scenario=scenario)
