import datetime as dt
import re
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from ..baseline.conftest import CLOUD_ID, PAGE_ID, SYSTEM_TOKEN
from ..data import VALID_TOKEN
from ..demo import conftest as demo_conftest
from ..replay import conftest as replay_conftest
from ..replay.conftest import JIRA_PREFIX, FakeJira, ReplayModels, Stack

fake_specs = replay_conftest.fake_specs
system_headers = replay_conftest.system_headers
models = replay_conftest.models
stack = replay_conftest.stack
repository = replay_conftest.repository
fake_models = demo_conftest.fake_models
scenario = demo_conftest.scenario
atlassian = demo_conftest.atlassian
demo_models = demo_conftest.demo_models
demo = demo_conftest.demo

WORKSPACE = "acme"
SLUG = "widgets"
BITBUCKET_PREFIX = f"/2.0/repositories/{WORKSPACE}/{SLUG}"
CONFLUENCE_PAGES = f"/ex/confluence/{CLOUD_ID}/wiki/api/v2/pages/"
SITE_URL = "https://site.example.net"
VERSION_DATES_PROPERTY = "helmuth.demo_version_dates"
ISO_UPDATED = re.compile(r'updated_on\s*>\s*"([^"]+)"')


def iso(moment: dt.datetime) -> str:
    return moment.astimezone(dt.UTC).isoformat().replace("+00:00", "Z")


def now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class LinkedJira(FakeJira):
    def __init__(self) -> None:
        super().__init__()
        self.remote_links: dict[str, list[str]] = {}

    def link_page(self, key: str, page_id: str) -> None:
        self.remote_links.setdefault(key, []).append(page_id)

    def route(self, request: httpx.Request) -> httpx.Response | None:
        path = request.url.path
        if request.url.host == "api.atlassian.com" and path.startswith(JIRA_PREFIX):
            parts = path[len(JIRA_PREFIX) :].strip("/").split("/")
            if (
                request.method == "GET"
                and len(parts) == 3
                and parts[0] == "issue"
                and parts[2] == "remotelink"
                and parts[1] in self.issues
            ):
                self.requests.append(request)
                if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
                    return httpx.Response(401, json={"message": "unauthorized"}, request=request)
                links = [
                    {
                        "id": 30000 + number,
                        "object": {
                            "url": f"{SITE_URL}/wiki/pages/viewpage.action?pageId={page_id}",
                            "title": f"Page {page_id}",
                        },
                    }
                    for number, page_id in enumerate(self.remote_links.get(parts[1], []), start=1)
                ]
                return httpx.Response(200, json=links, request=request)
        return super().route(request)


@dataclass
class PageVersion:
    number: int
    created_at: dt.datetime
    body: str


class FakeConfluence:
    def __init__(self) -> None:
        self.pages: dict[str, list[PageVersion]] = {}
        self.titles: dict[str, str] = {}
        self.properties: dict[str, dict[str, Any]] = {}
        self.page_size = 50
        self.serve_properties = True
        self.requests: list[httpx.Request] = []

    def add_page(
        self, page_id: str, title: str, body: str, created_at: dt.datetime | None = None
    ) -> None:
        self.titles[page_id] = title
        self.pages[page_id] = [PageVersion(1, created_at or now(), body)]

    def add_version(self, page_id: str, body: str, at: dt.datetime | None = None) -> int:
        versions = self.pages[page_id]
        number = len(versions) + 1
        versions.append(PageVersion(number, at or now(), body))
        return number

    def set_version_dates(self, page_id: str, dates: list[str]) -> None:
        self.properties.setdefault(page_id, {})[VERSION_DATES_PROPERTY] = dates

    def requests_for(self, page_id: str) -> list[httpx.Request]:
        return [r for r in self.requests if f"/pages/{page_id}" in r.url.path]

    def route(self, request: httpx.Request) -> httpx.Response | None:
        path = request.url.path
        if request.url.host != "api.atlassian.com" or not path.startswith(CONFLUENCE_PAGES):
            return None
        rest = path[len(CONFLUENCE_PAGES) :].strip("/").split("/")
        page_id, tail = rest[0], rest[1:]
        if page_id not in self.pages:
            return None
        params = request.url.params
        if tail == ["properties"] and not self.serve_properties:
            return None
        if tail == [] and "version" not in params and page_id == PAGE_ID:
            return None
        self.requests.append(request)
        if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
            return httpx.Response(401, json={"message": "unauthorized"}, request=request)
        versions = self.pages[page_id]
        if tail == ["versions"]:
            return self._versions(request, page_id, versions)
        if tail == ["properties"]:
            wanted = params.get("key")
            results = [
                {"id": f"prop-{page_id}-{index}", "key": key, "value": value}
                for index, (key, value) in enumerate(self.properties.get(page_id, {}).items())
                if wanted is None or key == wanted
            ]
            return httpx.Response(200, json={"results": results}, request=request)
        if tail == []:
            number = int(params.get("version") or len(versions))
            found = [v for v in versions if v.number == number]
            if not found:
                return httpx.Response(404, json={"message": "no version"}, request=request)
            return httpx.Response(
                200,
                json={
                    "id": page_id,
                    "status": "current",
                    "title": self.titles.get(page_id, ""),
                    "version": {"number": number, "createdAt": iso(found[0].created_at)},
                    "body": {"storage": {"representation": "storage", "value": found[0].body}},
                },
                request=request,
            )
        return httpx.Response(404, json={"message": "no route"}, request=request)

    def _versions(
        self, request: httpx.Request, page_id: str, versions: list[PageVersion]
    ) -> httpx.Response:
        start = int(request.url.params.get("cursor") or 0)
        window = versions[start : start + self.page_size]
        payload: dict[str, Any] = {
            "results": [
                {
                    "number": version.number,
                    "createdAt": iso(version.created_at),
                    "authorId": "acc-1",
                    "message": "",
                }
                for version in window
            ],
            "_links": {},
        }
        if start + self.page_size < len(versions):
            payload["_links"]["next"] = (
                f"/wiki/api/v2/pages/{page_id}/versions?cursor={start + self.page_size}"
            )
        return httpx.Response(200, json=payload, request=request)


@dataclass
class FakePullRequest:
    id: int
    title: str
    description: str
    state: str
    created_on: dt.datetime
    updated_on: dt.datetime
    branch: str
    merge_commit: str | None
    comments: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class FakeCommit:
    hash: str
    message: str
    date: dt.datetime
    files: dict[str, str]


class FakeRepoActivity:
    def __init__(self) -> None:
        self.pull_requests: dict[int, FakePullRequest] = {}
        self.commits: list[FakeCommit] = []
        self.page_size = 100
        self.requests: list[httpx.Request] = []
        self._comment_counter = 700

    def add_commit(
        self, sha: str, message: str, files: dict[str, str], at: dt.datetime | None = None
    ) -> FakeCommit:
        commit = FakeCommit(sha, message, at or now(), dict(files))
        self.commits.insert(0, commit)
        return commit

    def add_pull_request(
        self,
        number: int,
        title: str,
        description: str,
        state: str,
        *,
        branch: str = "feature/work",
        merge_commit: str | None = None,
        at: dt.datetime | None = None,
    ) -> FakePullRequest:
        moment = at or now()
        pr = FakePullRequest(
            number, title, description, state, moment, moment, branch, merge_commit
        )
        self.pull_requests[number] = pr
        return pr

    def comment(self, number: int, text: str, at: dt.datetime | None = None) -> None:
        self._comment_counter += 1
        moment = at or now()
        self.pull_requests[number].comments.append(
            {
                "id": self._comment_counter,
                "content": {"raw": text},
                "created_on": iso(moment),
                "updated_on": iso(moment),
                "user": {"account_id": "acc-2", "display_name": "Reviewer"},
            }
        )

    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]

    def diff_requests(self) -> list[httpx.Request]:
        return [r for r in self.requests if "/diff/" in r.url.path]

    def route(self, request: httpx.Request) -> httpx.Response | None:
        path = request.url.path
        if request.url.host != "api.bitbucket.org" or not path.startswith(BITBUCKET_PREFIX + "/"):
            return None
        rest = path[len(BITBUCKET_PREFIX) :].strip("/").split("/")
        known = rest[0] in ("pullrequests", "commits", "diffstat", "diff")
        if not known:
            return None
        self.requests.append(request)
        if request.headers.get("authorization") != f"Bearer {VALID_TOKEN}":
            return httpx.Response(401, json={"type": "error"}, request=request)
        if rest[0] == "pullrequests":
            if len(rest) == 1:
                return self._paged(request, self._pull_request_rows(request))
            number = int(rest[1])
            if number not in self.pull_requests:
                return httpx.Response(404, json={"type": "error"}, request=request)
            pr = self.pull_requests[number]
            if rest[2:] == ["comments"]:
                return self._paged(request, list(pr.comments))
            if rest[2:] == ["commits"]:
                shas = [c for c in self.commits if c.hash == pr.merge_commit]
                return self._paged(request, [self._commit_json(c) for c in shas])
            if rest[2:] == ["diffstat"] and pr.merge_commit:
                return self._diffstat(request, pr.merge_commit)
        if rest[0] == "commits" and len(rest) == 1:
            return self._paged(request, [self._commit_json(c) for c in self.commits])
        if rest[0] == "diffstat" and len(rest) >= 2:
            return self._diffstat(request, rest[1])
        if rest[0] == "diff" and len(rest) >= 2:
            commit = next((c for c in self.commits if c.hash == rest[1]), None)
            file_path = request.url.params.get("path")
            if commit is None or file_path not in commit.files:
                return httpx.Response(404, json={"type": "error"}, request=request)
            return httpx.Response(200, text=commit.files[file_path], request=request)
        return httpx.Response(404, json={"type": "error"}, request=request)

    def _pull_request_rows(self, request: httpx.Request) -> list[dict[str, Any]]:
        query = request.url.params.get("q") or ""
        match = ISO_UPDATED.search(query)
        threshold = (
            dt.datetime.fromisoformat(match.group(1).replace("Z", "+00:00")) if match else None
        )
        rows = sorted(self.pull_requests.values(), key=lambda pr: pr.updated_on)
        if threshold is not None:
            rows = [pr for pr in rows if pr.updated_on >= threshold]
        return [self._pull_request_json(pr) for pr in rows]

    def _pull_request_json(self, pr: FakePullRequest) -> dict[str, Any]:
        base = f"https://bitbucket.org/{WORKSPACE}/{SLUG}"
        return {
            "id": pr.id,
            "title": pr.title,
            "description": pr.description,
            "state": pr.state,
            "created_on": iso(pr.created_on),
            "updated_on": iso(pr.updated_on),
            "author": {"account_id": "acc-1", "display_name": "Dev"},
            "source": {"branch": {"name": pr.branch}},
            "destination": {"branch": {"name": "main"}},
            "merge_commit": {"hash": pr.merge_commit} if pr.merge_commit else None,
            "links": {"html": {"href": f"{base}/pull-requests/{pr.id}"}},
        }

    def _commit_json(self, commit: FakeCommit) -> dict[str, Any]:
        return {
            "hash": commit.hash,
            "message": commit.message,
            "date": iso(commit.date),
            "author": {
                "raw": "Dev <dev@example.net>",
                "user": {"account_id": "acc-1", "display_name": "Dev"},
            },
        }

    def _diffstat(self, request: httpx.Request, sha: str) -> httpx.Response:
        commit = next((c for c in self.commits if c.hash == sha), None)
        if commit is None:
            return httpx.Response(404, json={"type": "error"}, request=request)
        values = [
            {"status": "modified", "old": {"path": name}, "new": {"path": name}}
            for name in commit.files
        ]
        return self._paged(request, values)

    def _paged(self, request: httpx.Request, rows: list[dict[str, Any]]) -> httpx.Response:
        page = int(request.url.params.get("page") or 1)
        start = (page - 1) * self.page_size
        payload: dict[str, Any] = {
            "page": page,
            "pagelen": self.page_size,
            "values": rows[start : start + self.page_size],
        }
        if start + self.page_size < len(rows):
            payload["next"] = str(request.url.copy_merge_params({"page": str(page + 1)}))
        return httpx.Response(200, json=payload, request=request)


def _wrap(fake_bitbucket: Any, handler: Any) -> None:
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        handled = handler(request)
        if handled is not None:
            return handled
        return original(request, jwks)

    fake_bitbucket.route = route


@pytest.fixture
def jira(fake_bitbucket: Any) -> LinkedJira:
    fake = LinkedJira()
    _wrap(fake_bitbucket, fake.route)
    return fake


@pytest.fixture
def confluence(fake_bitbucket: Any, fake_specs: Any) -> FakeConfluence:
    fake = FakeConfluence()
    _wrap(fake_bitbucket, fake.route)
    return fake


@pytest.fixture
def activity(fake_bitbucket: Any) -> FakeRepoActivity:
    fake = FakeRepoActivity()
    _wrap(fake_bitbucket, fake.route)
    return fake


def build_stack(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    board_body: Any,
    models: ReplayModels,
    jira: LinkedJira,
    spec_documents: list[dict[str, str]],
    tile_pages: list[str] | None = None,
) -> Stack:
    body = board_body()
    body["spec_documents"] = spec_documents
    if tile_pages:
        body["tiles"][0]["sources"]["confluence_pages"] = list(tile_pages)
    response = client.post("/api/setup/board", json=body, headers=headers_a)
    assert response.status_code in (200, 201), response.text
    return Stack(
        client=client,
        headers=headers_a,
        system_headers=system_headers,
        jira=jira,
        models=models,
    )


@pytest.fixture
def spec_stack(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    board_body: Any,
    models: ReplayModels,
    repository: None,
    jira: LinkedJira,
) -> Stack:
    documents = [
        {"kind": "confluence", "ref": PAGE_ID},
        {"kind": "repo_file", "ref": "README.md"},
    ]
    return build_stack(client, headers_a, system_headers, board_body, models, jira, documents)


@pytest.fixture
def tile_stack(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    board_body: Any,
    models: ReplayModels,
    repository: None,
    jira: LinkedJira,
) -> Stack:
    documents = [{"kind": "repo_file", "ref": "README.md"}]
    return build_stack(
        client, headers_a, system_headers, board_body, models, jira, documents, ["5002"]
    )


@pytest.fixture
def demo_sources(atlassian: Any, fake_bitbucket: Any) -> FakeConfluence:
    fake = FakeConfluence()
    fake.serve_properties = False
    searches: list[httpx.Request] = []
    fake.searches = searches  # type: ignore[attr-defined]

    def sync() -> None:
        for page_id, page in atlassian.pages.items():
            known = fake.pages.setdefault(page_id, [])
            fake.titles[page_id] = page.title
            for number, body in enumerate(page.versions, start=1):
                if number > len(known):
                    known.append(PageVersion(number, now(), body))

    def handler(request: httpx.Request) -> httpx.Response | None:
        sync()
        handled = fake.route(request)
        if handled is not None:
            return handled
        if request.url.host == "api.atlassian.com" and request.url.path == (
            f"{JIRA_PREFIX}/search/jql"
        ):
            searches.append(request)
            return httpx.Response(200, json={"issues": [], "isLast": True}, request=request)
        return None

    _wrap(fake_bitbucket, handler)
    return fake


@pytest.fixture
def demo_judge(demo_models: Any, scenario: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> Any:
    known = [d["statement"] for d in scenario["decisions"] if d["id"] == "D1"]
    original = demo_models.call

    async def call(schema: Any, prompt: str) -> Any:
        if "verdicts" in schema.model_fields:
            listed = sorted(
                (prompt.index(statement), statement) for statement in known if statement in prompt
            )
            verdicts = [
                {
                    "candidate": position,
                    "rationale": "Judged from the change text",
                    "confidence": 0.9,
                    "new_statement": None,
                    **replay_conftest._verdict(prompt),
                }
                for position, _ in enumerate(listed)
            ]
            return schema.model_validate({"verdicts": verdicts})
        return await original(schema, prompt)

    monkeypatch.setattr("helmuth.models.judge.call", call)
    return demo_models
