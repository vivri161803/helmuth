import asyncio
import hashlib
import time
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from ..data import VALID_TOKEN

SYSTEM_TOKEN = "system-token-1"
CLOUD_ID = "cloud-id-1"
PAGE_ID = "12345"
EMBEDDING_DIMENSIONS = 1536

KAFKA_QUOTE = "All inter-service communication will use Kafka topics"
KAFKA_STATEMENT = "Inter-service events go through Kafka"
POSTGRES_QUOTE = "Customer records are stored in Postgres"
POSTGRES_STATEMENT = "Customer records live in Postgres"
LICENSE_QUOTE = "We ship under the MIT license"
LICENSE_STATEMENT = "Code is released under the MIT license"
FABRICATED_QUOTE = "We will definitely use RabbitMQ for every queue"
FABRICATED_STATEMENT = "Queues are served by RabbitMQ"

CONFLUENCE_HTML = (
    "<h1>Architecture</h1>"
    "<h2>Messaging</h2>"
    f"<p>Services must stay decoupled. {KAFKA_QUOTE}. Retries are idempotent.</p>"
)
README_TEXT = (
    "# Widgets\n\n"
    "## Storage\n\n"
    f"{POSTGRES_QUOTE}, see the schema folder.\n\n"
    "## Licensing\n\n"
    f"{LICENSE_QUOTE}.\n"
)

SPEC_DOCUMENTS = [
    {"kind": "confluence", "ref": PAGE_ID},
    {"kind": "repo_file", "ref": "README.md"},
]


def decision_payload(statement: str, quote: str) -> dict[str, Any]:
    return {
        "statement": statement,
        "rationale": "Stated in the specification",
        "alternatives": [],
        "entities": [],
        "quote": quote,
    }


def _vector(text: str) -> list[float]:
    low = text.lower()
    axis = None
    for markers, index in ((("kafka", "architecture"), 0), (("postgres", "data model"), 1)):
        if any(marker in low for marker in markers):
            axis = index
            break
    unique = 10 + int(hashlib.sha256(text.encode()).hexdigest(), 16) % 1500
    vector = [0.0] * EMBEDDING_DIMENSIONS
    if axis is None:
        vector[unique] = 1.0
    else:
        vector[axis] = 0.8
        vector[unique] = 0.6
    return vector


@dataclass
class FakeModels:
    extractions: list[tuple[str, list[dict[str, Any]]]] = field(default_factory=list)
    judge_calls: list[str] = field(default_factory=list)
    embed_calls: list[list[str]] = field(default_factory=list)
    fail_from_call: int | None = None
    fail_with: BaseException | None = None
    delay_seconds: float = 0.0

    async def call(self, schema: Any, prompt: str) -> Any:
        self.judge_calls.append(prompt)
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        if (
            self.fail_from_call is not None
            and self.fail_with is not None
            and len(self.judge_calls) >= self.fail_from_call
        ):
            raise self.fail_with
        if "decisions" not in schema.model_fields:
            raise AssertionError(f"unexpected judge schema {schema.__name__}")
        found: list[dict[str, Any]] = []
        for marker, decisions in self.extractions:
            if marker in prompt:
                found.extend(decisions)
        return schema.model_validate({"decisions": found})

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.embed_calls.append(list(texts))
        return [_vector(text) for text in texts]

    def reset(self) -> None:
        self.judge_calls.clear()
        self.embed_calls.clear()


@dataclass
class FakeSpecSources:
    confluence_calls: list[httpx.Request] = field(default_factory=list)
    repository_file_calls: list[httpx.Request] = field(default_factory=list)
    page_properties: dict[str, Any] = field(default_factory=dict)
    file_history: dict[str, dict[str, str]] = field(default_factory=dict)


@pytest.fixture
def fake_models(monkeypatch: pytest.MonkeyPatch) -> FakeModels:
    fake = FakeModels(
        extractions=[
            ("Kafka topics", [decision_payload(KAFKA_STATEMENT, KAFKA_QUOTE)]),
            ("Postgres", [decision_payload(POSTGRES_STATEMENT, POSTGRES_QUOTE)]),
            ("MIT license", [decision_payload(LICENSE_STATEMENT, LICENSE_QUOTE)]),
        ]
    )
    monkeypatch.setattr("helmuth.models.judge.call", fake.call)
    monkeypatch.setattr("helmuth.models.embeddings.embed", fake.embed)
    return fake


@pytest.fixture
def fake_specs(fake_bitbucket: Any) -> FakeSpecSources:
    sources = FakeSpecSources()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        if host == "api.atlassian.com" and path.startswith(f"/ex/confluence/{CLOUD_ID}/"):
            sources.confluence_calls.append(request)
            if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
                return httpx.Response(401, json={"message": "unauthorized"}, request=request)
            if path.rstrip("/").endswith(f"/pages/{PAGE_ID}/properties"):
                key = request.url.params.get("key")
                results = [
                    {"key": name, "value": value}
                    for name, value in sources.page_properties.items()
                    if name == key
                ]
                return httpx.Response(200, json={"results": results}, request=request)
            if path.rstrip("/").endswith(f"/pages/{PAGE_ID}"):
                return httpx.Response(
                    200,
                    json={
                        "id": PAGE_ID,
                        "status": "current",
                        "title": "Architecture decisions",
                        "version": {"number": 3, "createdAt": "2026-03-01T10:00:00.000Z"},
                        "body": {
                            "storage": {"representation": "storage", "value": CONFLUENCE_HTML}
                        },
                    },
                    request=request,
                )
            return httpx.Response(404, json={"message": "not found"}, request=request)
        parts = path.strip("/").split("/")
        if host == "api.bitbucket.org" and len(parts) >= 5 and parts[4] == "filehistory":
            commit = sources.file_history.get("/".join(parts[6:]))
            values = [{"commit": commit}] if commit else []
            return httpx.Response(200, json={"values": values}, request=request)
        if host == "api.bitbucket.org" and len(parts) >= 5 and parts[4] == "src":
            sources.repository_file_calls.append(request)
            auth = request.headers.get("authorization", "")
            if auth != f"Bearer {VALID_TOKEN}":
                return httpx.Response(401, json={"type": "error"}, request=request)
            relative = "/".join(parts[6:])
            if relative == "README.md":
                return httpx.Response(200, text=README_TEXT, request=request)
            if relative == "":
                listing = [
                    {"path": "README.md", "type": "commit_file"},
                    {"path": "docs", "type": "commit_directory"},
                ]
                return httpx.Response(200, json={"values": listing}, request=request)
            if relative == "docs":
                return httpx.Response(200, json={"values": []}, request=request)
            return httpx.Response(404, json={"type": "error"}, request=request)
        return original(request, jwks)

    fake_bitbucket.route = route
    return sources


@pytest.fixture
def system_headers(headers_a: dict[str, str]) -> dict[str, str]:
    return {**headers_a, "x-forge-oauth-system": SYSTEM_TOKEN}


@dataclass
class Baseline:
    client: Any
    headers: dict[str, str]
    system_headers: dict[str, str]

    def start(self) -> Any:
        return self.client.post("/api/baseline/extract", headers=self.system_headers)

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

    def run(self) -> dict[str, Any]:
        response = self.start()
        assert response.status_code == 200, response.text
        return self.wait(response.json()["job_id"])

    def draft(self) -> list[dict[str, Any]]:
        response = self.client.get("/api/baseline/draft", headers=self.headers)
        assert response.status_code == 200, response.text
        return response.json()["items"]

    def board(self) -> dict[str, Any]:
        response = self.client.get(
            "/api/board", params={"projectKey": "HELM"}, headers=self.headers
        )
        assert response.status_code == 200
        return response.json()


@pytest.fixture
def baseline(
    client: Any,
    headers_a: dict[str, str],
    system_headers: dict[str, str],
    board_body: Any,
    fake_models: FakeModels,
    fake_specs: FakeSpecSources,
) -> Baseline:
    body = board_body()
    body["spec_documents"] = SPEC_DOCUMENTS
    response = client.post("/api/setup/board", json=body, headers=headers_a)
    assert response.status_code in (200, 201), response.text
    return Baseline(client=client, headers=headers_a, system_headers=system_headers)
