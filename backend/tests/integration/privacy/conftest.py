import asyncio
import datetime as dt
import json
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from helmuth.db.tables import metadata

from ..realign import conftest as realign_conftest
from ..realign.conftest import USER_TOKEN, WritableJira
from ..replay import conftest as replay_conftest

fake_specs = replay_conftest.fake_specs
system_headers = replay_conftest.system_headers
models = replay_conftest.models
stack = replay_conftest.stack
repository = replay_conftest.repository
user_headers = realign_conftest.user_headers

REPORT_URL = "https://api.atlassian.com/app/report-accounts/"
CLOSED_ID = "acc-closed-1"
OPEN_ID = "acc-open-1"
TENANT_ONLY_TABLES = {"tenants", "spend_global"}


class PrivacyJira(WritableJira):
    def __init__(self) -> None:
        super().__init__()
        self.admin = True
        self.jira_admin = False
        self.permission_queries: list[httpx.Request] = []

    def _as_user(self, request: httpx.Request) -> httpx.Response:
        rest = request.url.path.rsplit("/rest/api/3", 1)[-1].rstrip("/")
        if request.method == "GET" and rest == "/mypermissions":
            self.permission_queries.append(request)
            wanted = [n for n in request.url.params.get("permissions", "").split(",") if n]
            granted = {
                name: {"havePermission": self.admin or (name == "ADMINISTER" and self.jira_admin)}
                for name in wanted
            }
            return httpx.Response(200, json={"permissions": granted}, request=request)
        return super()._as_user(request)


@pytest.fixture
def jira(fake_bitbucket: Any) -> PrivacyJira:
    fake = PrivacyJira()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        handled = fake.route(request)
        if handled is not None:
            return handled
        return original(request, jwks)

    fake_bitbucket.route = route
    return fake


@dataclass
class Traffic:
    requests: list[httpx.Request] = field(default_factory=list)

    def mark(self) -> int:
        return len(self.requests)

    def writes_since(self, mark: int) -> list[str]:
        found = []
        for request in self.requests[mark:]:
            path = request.url.path
            if request.url.host != "api.atlassian.com":
                continue
            if not (path.startswith("/ex/jira/") or path.startswith("/ex/confluence/")):
                continue
            if request.method != "GET":
                found.append(f"{request.method} {path}")
        return found


@pytest.fixture
def traffic(fake_bitbucket: Any) -> Traffic:
    seen = Traffic()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        seen.requests.append(request)
        return original(request, jwks)

    fake_bitbucket.route = route
    return seen


@dataclass
class Reporting:
    calls: list[httpx.Request] = field(default_factory=list)
    closed: set[str] = field(default_factory=set)

    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(call.content) for call in self.calls]

    def reported_ids(self) -> list[str]:
        return [item["accountId"] for body in self.bodies() for item in body["accounts"]]

    def answer(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != f"Bearer {USER_TOKEN}":
            return httpx.Response(401, json={"message": "unauthorized"}, request=request)
        body = json.loads(request.content)
        assert len(body["accounts"]) <= 90
        hits = [item["accountId"] for item in body["accounts"] if item["accountId"] in self.closed]
        if not hits:
            return httpx.Response(204, request=request)
        payload = {"accounts": [{"accountId": account, "status": "closed"} for account in hits]}
        return httpx.Response(200, json=payload, request=request)


@pytest.fixture
def reporting(fake_bitbucket: Any) -> Reporting:
    fake = Reporting()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        if request.url.host == "api.atlassian.com" and str(request.url).startswith(REPORT_URL):
            fake.calls.append(request)
            return fake.answer(request)
        return original(request, jwks)

    fake_bitbucket.route = route
    return fake


def tenant_tables() -> list[str]:
    return sorted(
        name
        for name, table in metadata.tables.items()
        if "tenant_id" in table.c and name not in TENANT_ONLY_TABLES
    )


def board_tables() -> list[str]:
    return sorted(name for name, table in metadata.tables.items() if "board_id" in table.c)


def tenant_rows(pg: Any, tenant_id: Any) -> dict[str, int]:
    counts = {}
    for name in tenant_tables():
        counts[name] = int(
            pg.rows(f"SELECT count(*) AS n FROM {name} WHERE tenant_id = :t", t=tenant_id)[0]["n"]
        )
    counts["tenants"] = int(
        pg.rows("SELECT count(*) AS n FROM tenants WHERE id = :t", t=tenant_id)[0]["n"]
    )
    return counts


def board_rows(pg: Any, board_id: Any) -> dict[str, int]:
    counts = {}
    for name in board_tables():
        counts[name] = int(
            pg.rows(f"SELECT count(*) AS n FROM {name} WHERE board_id = :b", b=board_id)[0]["n"]
        )
    counts["boards"] = int(
        pg.rows("SELECT count(*) AS n FROM boards WHERE id = :b", b=board_id)[0]["n"]
    )
    return counts


def tenant_of(pg: Any, installation_suffix: str) -> Any:
    rows = pg.rows(
        "SELECT id FROM tenants WHERE installation_id LIKE :s", s=f"%{installation_suffix}"
    )
    assert len(rows) == 1
    return rows[0]["id"]


def seed_tenant_extras(pg: Any, tenant_id: Any) -> None:
    board = pg.rows("SELECT id FROM boards WHERE tenant_id = :t", t=tenant_id)[0]["id"]
    pg.rows(
        "INSERT INTO mcp_tokens (tenant_id, board_id, token_hash, label) "
        "VALUES (:t, :b, :h, 'rovo') RETURNING id",
        t=tenant_id,
        b=board,
        h=f"hash-{tenant_id}",
    )
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) VALUES (:t, current_date, 0.5) RETURNING id",
        t=tenant_id,
    )
    pg.rows(
        "INSERT INTO labeled_examples (tenant_id, board_id, kind, input, label, actor) "
        "VALUES (:t, :b, 'k', CAST('{}' AS jsonb), CAST('{}' AS jsonb), 'a') RETURNING id",
        t=tenant_id,
        b=board,
    )
    pg.rows(
        "INSERT INTO link_map (tenant_id, board_id, from_ref, to_ref, relation, source) "
        "VALUES (:t, :b, 'jira:HELM-1', 'jira:HELM-2', 'blocks', 'payload') RETURNING id",
        t=tenant_id,
        b=board,
    )


def run_async(pg: Any, call: Any) -> Any:
    async def run() -> Any:
        engine = create_async_engine(pg.url)
        try:
            return await call(engine)
        finally:
            await engine.dispose()

    return asyncio.run(run())


def seed_accounts(pg: Any, tenant_id: Any) -> None:
    board = pg.rows("SELECT id FROM boards WHERE tenant_id = :t", t=tenant_id)[0]["id"]
    for account in (CLOSED_ID, OPEN_ID):
        pg.rows(
            "INSERT INTO account_refs (tenant_id, account_id, last_seen_at) "
            "VALUES (:t, :a, now()) ON CONFLICT DO NOTHING RETURNING id",
            t=tenant_id,
            a=account,
        )
    ordered = pg.rows("SELECT id, type FROM events WHERE board_id = :b ORDER BY seq", b=board)
    proposed = [row for row in ordered if row["type"] == "transition_proposed"]
    others = [row for row in ordered if row["type"] != "transition_proposed"]
    assert proposed and len(others) >= 2
    pg.rows(
        "UPDATE events SET actor = :a WHERE id = :i RETURNING id", a=CLOSED_ID, i=others[0]["id"]
    )
    pg.rows("UPDATE events SET actor = :a WHERE id = :i RETURNING id", a=OPEN_ID, i=others[1]["id"])
    pg.rows(
        "UPDATE events SET payload = payload || CAST(:p AS jsonb) WHERE id = :i RETURNING id",
        p=json.dumps({"seeded_by": CLOSED_ID, "seeded_other": OPEN_ID}),
        i=proposed[0]["id"],
    )
    for external, author in (("seed-closed", CLOSED_ID), ("seed-open", OPEN_ID)):
        pg.rows(
            "INSERT INTO raw_events (tenant_id, board_id, source, external_id, version, kind, "
            "occurred_at, payload, processed_at) VALUES (:t, :b, 'jira', :e, '1', 'comment', "
            "now(), CAST(:p AS jsonb), now()) RETURNING id",
            t=tenant_id,
            b=board,
            e=external,
            p=json.dumps({"author": author, "text": "hello"}),
        )
    for account in (CLOSED_ID, OPEN_ID):
        pg.rows(
            "INSERT INTO link_map (tenant_id, board_id, from_ref, to_ref, relation, source) "
            "VALUES (:t, :b, :f, 'jira:HELM-1', 'authored', 'payload') RETURNING id",
            t=tenant_id,
            b=board,
            f=f"atlassian:user:{account}",
        )


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


@dataclass
class Populated:
    stack: Any
    tenant_a: Any
    tenant_b: Any
    board_a: Any
    board_b: Any
    before_a: dict[str, int]
    before_b: dict[str, int]


@pytest.fixture
def populated(
    stack: Any,
    jira: PrivacyJira,
    pg: Any,
    client: Any,
    headers_b: dict[str, str],
    board_body: Any,
) -> Populated:
    from ..data import OTHER_REPO_URL, OTHER_VALID_TOKEN

    jira.add_issue("HELM-1", "Migrate to MongoDB")
    jira.comment("HELM-1", "Let's move to MongoDB")
    stack.activate()
    created = client.post(
        "/api/setup/board",
        json=board_body(token=OTHER_VALID_TOKEN, repository_url=OTHER_REPO_URL),
        headers=headers_b,
    )
    assert created.status_code in (200, 201), created.text
    tenant_a = tenant_of(pg, "installation/abc")
    tenant_b = tenant_of(pg, "installation/other-site")
    seed_tenant_extras(pg, tenant_a)
    seed_tenant_extras(pg, tenant_b)
    board_a = pg.rows("SELECT id FROM boards WHERE tenant_id = :t", t=tenant_a)[0]["id"]
    board_b = pg.rows("SELECT id FROM boards WHERE tenant_id = :t", t=tenant_b)[0]["id"]
    return Populated(
        stack=stack,
        tenant_a=tenant_a,
        tenant_b=tenant_b,
        board_a=board_a,
        board_b=board_b,
        before_a=tenant_rows(pg, tenant_a),
        before_b=tenant_rows(pg, tenant_b),
    )
