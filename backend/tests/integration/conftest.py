from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from cryptography.fernet import Fernet
from sqlalchemy import text

from .data import (
    BITBUCKET_HOST,
    DEFAULT_TILES,
    JWKS_URL,
    OTHER_VALID_TOKEN,
    REPO_URL,
    VALID_TOKEN,
)

NO_TESTS_COLLECTED = 5
BACKEND_DIR = Path(__file__).resolve().parents[2]


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if exitstatus == NO_TESTS_COLLECTED:
        session.exitstatus = pytest.ExitCode.OK


@pytest.fixture(scope="session")
def _pg_url() -> Iterator[str]:
    from alembic import command
    from alembic.config import Config
    from testcontainers.postgres import PostgresContainer

    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as container:
        url = container.get_connection_url()
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("DATABASE_URL", url)
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
            config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
            command.upgrade(config, "head")
        yield url


class PgHandle:
    def __init__(self, url: str):
        from sqlalchemy import create_engine

        self.url = url
        self.engine = create_engine(url)

    def rows(self, sql: str, **params: Any) -> list[dict[str, Any]]:
        from sqlalchemy import text

        with self.engine.begin() as conn:
            return [dict(row) for row in conn.execute(text(sql), params).mappings()]

    def count(self, table: str) -> int:
        return int(self.rows(f"SELECT count(*) AS n FROM {table}")[0]["n"])

    def dump_text(self) -> str:
        parts: list[str] = []
        for table in ("tenants", "boards", "tiles", "events"):
            parts.append(repr(self.rows(f"SELECT * FROM {table}")))
        return "\n".join(parts)


@pytest.fixture
def pg(_pg_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[PgHandle]:
    monkeypatch.setenv("DATABASE_URL", _pg_url)
    handle = PgHandle(_pg_url)
    with handle.engine.begin() as conn:
        conn.execute(text("TRUNCATE tenants, spend_global CASCADE"))
    yield handle
    handle.engine.dispose()


class FakeBitbucket:
    def __init__(self) -> None:
        self.valid_tokens = {VALID_TOKEN, OTHER_VALID_TOKEN}
        self.calls: list[httpx.Request] = []

    def route(self, request: httpx.Request, jwks: dict) -> httpx.Response:
        url = str(request.url)
        if url.split("?")[0] == JWKS_URL:
            return httpx.Response(200, json=jwks, request=request)
        if request.url.host != BITBUCKET_HOST:
            raise AssertionError(f"unexpected outbound call: {url}")
        self.calls.append(request)
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer ") or auth[7:] not in self.valid_tokens:
            return httpx.Response(401, json={"type": "error"}, request=request)
        parts = request.url.path.strip("/").split("/")
        if len(parts) == 4 and parts[:2] == ["2.0", "repositories"]:
            workspace, slug = parts[2], parts[3]
            return httpx.Response(
                200,
                json={
                    "slug": slug,
                    "name": slug.capitalize(),
                    "full_name": f"{workspace}/{slug}",
                    "workspace": {"slug": workspace},
                },
                request=request,
            )
        return httpx.Response(200, json={"values": []}, request=request)


@pytest.fixture
def fake_bitbucket(fit_keys: Any, monkeypatch: pytest.MonkeyPatch) -> FakeBitbucket:
    fake = FakeBitbucket()
    jwks = fit_keys.jwks

    def build(method: str, url: Any, kwargs: dict) -> httpx.Request:
        return httpx.Request(
            method,
            url,
            params=kwargs.get("params"),
            headers=kwargs.get("headers"),
            json=kwargs.get("json"),
            content=kwargs.get("content"),
            data=kwargs.get("data"),
        )

    async def a_send(
        self: Any, request: httpx.Request, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        return fake.route(request, jwks)

    async def a_request(self: Any, method: str, url: Any, **kwargs: Any) -> httpx.Response:
        return fake.route(build(method, url, kwargs), jwks)

    async def a_get(self: Any, url: Any, **kwargs: Any) -> httpx.Response:
        return fake.route(build("GET", url, kwargs), jwks)

    monkeypatch.setattr(httpx.AsyncClient, "send", a_send)
    monkeypatch.setattr(httpx.AsyncClient, "request", a_request)
    monkeypatch.setattr(httpx.AsyncClient, "get", a_get)
    return fake


@pytest.fixture
def client(
    pg: PgHandle, fake_bitbucket: FakeBitbucket, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Any]:
    from fastapi.testclient import TestClient

    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    from helmuth.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def headers_a(fit_keys: Any) -> dict[str, str]:
    return {"authorization": f"Bearer {fit_keys.make_token()}"}


@pytest.fixture
def headers_b(fit_keys: Any) -> dict[str, str]:
    claims = {
        "app": {
            "installationId": "ari:cloud:ecosystem::installation/other-site",
            "apiBaseUrl": "https://api.atlassian.com/ex/jira/cloud-id-2",
            "id": "ari:cloud:ecosystem::app/11111111-2222-3333-4444-555555555555",
            "environment": {"id": "env-1", "type": "DEVELOPMENT"},
        },
        "context": {"cloudId": "cloud-id-2"},
        "principal": "account-2",
    }
    return {"authorization": f"Bearer {fit_keys.make_token(claims=claims)}"}


@pytest.fixture
def board_body() -> Any:
    def build(
        token: str = VALID_TOKEN, project_key: str = "HELM", repository_url: str = REPO_URL
    ) -> dict[str, Any]:
        return {
            "jira_project_key": project_key,
            "repository_url": repository_url,
            "token": token,
            "tiles": [
                {
                    "title": title,
                    "description": description,
                    "biome": biome,
                    "pawn_set": pawn_set,
                    "color": color,
                    "q": q,
                    "r": r,
                    "sources": {
                        "confluence_pages": [],
                        "jira_epics": [],
                        "jira_components": [],
                        "jira_labels": [],
                        "repo_paths": [],
                    },
                }
                for title, description, biome, pawn_set, color, q, r in DEFAULT_TILES
            ],
            "spec_documents": [],
        }

    return build
