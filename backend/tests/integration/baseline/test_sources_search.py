import json
import re
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from ..data import REPO_URL, VALID_TOKEN
from .conftest import CLOUD_ID, SYSTEM_TOKEN

SITE = "https://site.example.net"
JIRA = f"/ex/jira/{CLOUD_ID}/rest/api/3"
WIKI = f"/ex/confluence/{CLOUD_ID}/wiki"
REPO_PREFIX = "/2.0/repositories/acme/widgets"
GROUPS = {"confluence_pages", "jira_epics", "jira_components", "jira_labels", "repo_paths"}

PAGES = {
    "9001": ("Architecture decisions", "ENG"),
    "9002": ("Payments runbook", "ENG"),
    "9003": ("Onboarding guide", "OPS"),
}
ISSUES = {
    "HELM-1": ("Checkout redesign", "Epic"),
    "HELM-2": ("Billing migration", "Epic"),
    "HELM-3": ("Search relevance", "Epic"),
    "HELM-7": ("Fix rounding bug", "Task"),
}
COMPONENTS = ["checkout-core", "billing-api", "search-index"]
LABELS = ["payments", "pii", "perf"]
TREE = {
    "README.md": "commit_file",
    "docs": "commit_directory",
    "docs/architecture.md": "commit_file",
    "docs/api": "commit_directory",
    "docs/api/openapi.yaml": "commit_file",
    "src": "commit_directory",
    "src/main.py": "commit_file",
    "src/payments": "commit_directory",
    "src/payments/charge.py": "commit_file",
    "src/payments/refund.py": "commit_file",
}


def _terms(raw: str) -> list[str]:
    return [t.strip("*% ").lower() for t in re.findall(r'"([^"]*)"', raw) if t.strip("*% ")]


@dataclass
class World:
    failing: set[str] = field(default_factory=set)
    extra_pages: dict[str, tuple[str, str]] = field(default_factory=dict)
    extra_issues: dict[str, tuple[str, str]] = field(default_factory=dict)

    def pages(self) -> dict[str, tuple[str, str]]:
        return {**PAGES, **self.extra_pages}

    def issues(self) -> dict[str, tuple[str, str]]:
        return {**ISSUES, **self.extra_issues}

    def confluence(self, request: httpx.Request) -> httpx.Response:
        if "confluence" in self.failing:
            return httpx.Response(500, json={"message": "boom"}, request=request)
        if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
            return httpx.Response(401, json={"message": "unauthorized"}, request=request)
        rest = request.url.path.split("/wiki", 1)[1].rstrip("/")
        params = dict(request.url.params)
        pages = self.pages()
        page = re.search(r"/(?:pages|content)/(\d+)$", rest)
        if page and page.group(1) in pages:
            title, space = pages[page.group(1)]
            return httpx.Response(
                200,
                json={
                    "id": page.group(1),
                    "title": title,
                    "type": "page",
                    "status": "current",
                    "spaceId": "1",
                    "space": {"key": space},
                    "version": {"number": 1, "createdAt": "2026-03-01T10:00:00.000Z"},
                },
                request=request,
            )
        if rest.endswith("/spaces") or "/spaces/" in rest:
            return httpx.Response(
                200,
                json={"results": [{"id": "1", "key": "ENG", "name": "Engineering"}]},
                request=request,
            )
        cql = params.get("cql", "")
        terms = _terms(cql) or _terms(params.get("title", ""))
        if params.get("title"):
            terms = [params["title"].strip("*").lower()]
        rows = [
            (pid, title, space)
            for pid, (title, space) in pages.items()
            if not terms or any(t in title.lower() for t in terms)
        ]
        results = [
            {
                "id": pid,
                "title": title,
                "type": "page",
                "spaceId": "1",
                "space": {"key": space},
                "content": {
                    "id": pid,
                    "title": title,
                    "type": "page",
                    "space": {"key": space},
                },
                "url": f"/spaces/{space}/pages/{pid}",
            }
            for pid, title, space in rows
        ]
        return httpx.Response(
            200,
            json={"results": results, "size": len(results), "_links": {}},
            request=request,
        )

    def jira(self, request: httpx.Request) -> httpx.Response:
        if "jira" in self.failing:
            return httpx.Response(500, json={"errorMessages": ["boom"]}, request=request)
        if request.headers.get("authorization") != f"Bearer {SYSTEM_TOKEN}":
            return httpx.Response(401, json={"message": "unauthorized"}, request=request)
        rest = request.url.path[len(JIRA) :].rstrip("/")
        params = dict(request.url.params)
        if request.content:
            params.update(json.loads(request.content))
        if rest == "/search/jql":
            jql = str(params.get("jql", ""))
            terms = [t for t in _terms(jql) if t != "helm"]
            rows = [
                (key, summary, kind)
                for key, (summary, kind) in self.issues().items()
                if ("epic" not in jql.lower() or kind == "Epic")
                and (not terms or any(t in summary.lower() or t in key.lower() for t in terms))
            ]
            payload = {
                "issues": [
                    {
                        "id": str(10000 + int(key.rsplit("-", 1)[1])),
                        "key": key,
                        "fields": {"summary": summary, "issuetype": {"name": kind}},
                    }
                    for key, summary, kind in rows
                ],
                "isLast": True,
            }
            return httpx.Response(200, json=payload, request=request)
        if rest == "/project/HELM/components":
            return httpx.Response(
                200,
                json=[{"id": str(i), "name": name} for i, name in enumerate(COMPONENTS, 1)],
                request=request,
            )
        if rest == "/project/HELM/component":
            values = [{"id": str(i), "name": name} for i, name in enumerate(COMPONENTS, 1)]
            return httpx.Response(
                200,
                json={"values": values, "isLast": True, "total": len(values)},
                request=request,
            )
        if rest == "/label":
            return httpx.Response(
                200,
                json={"values": LABELS, "isLast": True, "total": len(LABELS), "maxResults": 1000},
                request=request,
            )
        if rest.startswith("/jql/autocompletedata/suggestions"):
            typed = str(params.get("fieldValue", "")).lower()
            results = [
                {"value": name, "displayName": name} for name in LABELS if typed in name.lower()
            ]
            return httpx.Response(200, json={"results": results}, request=request)
        found = re.fullmatch(r"/issue/([A-Z]+-\d+)", rest)
        if found and found.group(1) in self.issues():
            key = found.group(1)
            summary, kind = self.issues()[key]
            return httpx.Response(
                200,
                json={
                    "key": key,
                    "fields": {"summary": summary, "issuetype": {"name": kind}},
                },
                request=request,
            )
        return httpx.Response(404, json={"errorMessages": [f"no route {rest}"]}, request=request)

    def bitbucket(self, request: httpx.Request, original: Any, jwks: dict) -> httpx.Response:
        parts = request.url.path.strip("/").split("/")
        if "bitbucket" in self.failing and len(parts) >= 5 and parts[4] != "":
            return httpx.Response(500, json={"type": "error"}, request=request)
        if request.url.path.rstrip("/") == REPO_PREFIX:
            answer = original(request, jwks)
            data = answer.json()
            data["mainbranch"] = {"name": "main"}
            return httpx.Response(answer.status_code, json=data, request=request)
        if request.url.path.startswith(f"{REPO_PREFIX}/refs/branches/main"):
            target = {"hash": "abc123", "date": "2025-01-01T00:00:00+00:00"}
            return httpx.Response(200, json={"target": target}, request=request)
        if request.url.path.startswith(f"{REPO_PREFIX}/src/"):
            if request.headers.get("authorization") != f"Bearer {VALID_TOKEN}":
                return httpx.Response(401, json={"type": "error"}, request=request)
            relative = "/".join(parts[6:]).strip("/")
            params = dict(request.url.params)
            if relative in TREE and TREE[relative] == "commit_file":
                return httpx.Response(200, text="content", request=request)
            if relative and relative not in TREE:
                return httpx.Response(404, json={"type": "error"}, request=request)
            prefix = f"{relative}/" if relative else ""
            below = [p for p in TREE if p.startswith(prefix) and p != relative]
            if "q" in params:
                terms = _terms(params["q"])
                chosen = [p for p in below if not terms or any(t in p.lower() for t in terms)]
            elif int(params.get("max_depth", 1)) > 1:
                chosen = below
            else:
                chosen = [p for p in below if "/" not in p[len(prefix) :]]
            values = [{"path": p, "type": TREE[p]} for p in chosen]
            return httpx.Response(200, json={"values": values}, request=request)
        return original(request, jwks)


@pytest.fixture
def world(fake_bitbucket: Any) -> World:
    state = World()
    original = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        if host == "api.atlassian.com" and path.startswith(JIRA):
            return state.jira(request)
        if host == "api.atlassian.com" and path.startswith(WIKI):
            return state.confluence(request)
        if host == "api.bitbucket.org":
            return state.bitbucket(request, original, jwks)
        return original(request, jwks)

    fake_bitbucket.route = route
    return state


@pytest.fixture
def board(client: Any, headers_a: dict[str, str], board_body: Any, world: World) -> dict[str, str]:
    response = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert response.status_code in (200, 201), response.text
    return {**headers_a, "x-forge-oauth-system": SYSTEM_TOKEN}


@pytest.fixture
def site_board(client: Any, fit_keys: Any, board_body: Any, world: World) -> dict[str, str]:
    claims = {
        "context": {"cloudId": CLOUD_ID, "siteUrl": SITE},
    }
    headers = {"authorization": f"Bearer {fit_keys.make_token(claims=claims)}"}
    response = client.post("/api/setup/board", json=board_body(), headers=headers)
    assert response.status_code in (200, 201), response.text
    return {**headers, "x-forge-oauth-system": SYSTEM_TOKEN}


def _search(client: Any, headers: dict[str, str], kind: str, q: str = "", path: str | None = None):
    params = {"kind": kind, "q": q}
    if path is not None:
        params["path"] = path
    return client.get("/api/sources/search", params=params, headers=headers)


def _items(client: Any, headers: dict[str, str], kind: str, q: str = "", path: str | None = None):
    response = _search(client, headers, kind, q, path)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) <= 10
    for item in items:
        assert item["group"] in GROUPS
        assert isinstance(item["value"], str) and item["value"]
        assert isinstance(item["label"], str) and item["label"]
    return items


def test_T27_A1_pagine_confluence_cercate_per_titolo(client, board):
    items = _items(client, board, "confluence_pages", "payments")
    assert len(items) == 1
    assert items[0]["group"] == "confluence_pages"
    assert "Payments runbook" in items[0]["label"]
    assert "Payments runbook" in items[0]["value"]


def test_T27_A1_ricerca_confluence_senza_corrispondenze_risponde_vuoto(client, board):
    assert _items(client, board, "confluence_pages", "zzzzqq") == []


def test_T27_A1_ricerca_confluence_al_massimo_dieci_risultati(client, board, world):
    world.extra_pages.update({str(9100 + n): (f"Spec chapter {n}", "ENG") for n in range(12)})
    items = _items(client, board, "confluence_pages", "Spec chapter")
    assert len(items) == 10
    assert all("spec chapter" in item["label"].lower() for item in items)


def test_T27_A1_epiche_del_progetto_cercate_per_testo(client, board):
    items = _items(client, board, "jira_epics", "checkout")
    assert [item["value"] for item in items] == ["HELM-1"]
    assert items[0]["group"] == "jira_epics"
    assert "Checkout redesign" in items[0]["label"]


def test_T27_A1_ricerca_epiche_non_restituisce_issue_che_non_sono_epiche(client, board):
    values = [item["value"] for item in _items(client, board, "jira_epics", "rounding")]
    assert "HELM-7" not in values


def test_T27_A1_ricerca_epiche_al_massimo_dieci_risultati(client, board, world):
    world.extra_issues.update({f"HELM-{20 + n}": (f"Wave {n}", "Epic") for n in range(12)})
    items = _items(client, board, "jira_epics", "Wave")
    assert len(items) == 10


def test_T27_A1_componenti_del_progetto_cercati(client, board):
    items = _items(client, board, "jira_components", "bill")
    assert [item["value"] for item in items] == ["billing-api"]
    assert items[0]["group"] == "jira_components"


def test_T27_A1_label_del_progetto_cercate(client, board):
    items = _items(client, board, "jira_labels", "pay")
    assert [item["value"] for item in items] == ["payments"]
    assert items[0]["group"] == "jira_labels"


def test_T27_A1_file_e_cartelle_del_repository_cercati(client, board):
    items = _items(client, board, "repo_paths", "payments")
    by_value = {item["value"].rstrip("/*"): item for item in items}
    assert "src/payments" in by_value
    assert by_value["src/payments"]["folder"] is True
    assert by_value["src/payments"]["group"] == "repo_paths"
    assert "src/payments/charge.py" in by_value
    assert by_value["src/payments/charge.py"]["folder"] is False
    assert all("payments" in item["value"].lower() for item in items)


def test_T27_A1_ricerca_repository_al_massimo_dieci_risultati(client, board):
    for n in range(12):
        TREE[f"src/bulk/part{n}.py"] = "commit_file"
    TREE["src/bulk"] = "commit_directory"
    try:
        items = _items(client, board, "repo_paths", "part")
    finally:
        for n in range(12):
            TREE.pop(f"src/bulk/part{n}.py")
        TREE.pop("src/bulk")
    assert len(items) == 10


def test_T27_A2_browse_confluence_elenca_le_pagine_senza_scrivere(client, board):
    items = _items(client, board, "confluence_pages")
    labels = " ".join(item["label"] for item in items)
    assert "Architecture decisions" in labels
    assert "Payments runbook" in labels
    assert "Onboarding guide" in labels
    assert {item["group"] for item in items} == {"confluence_pages"}


def test_T27_A2_browse_epiche_le_elenca_tutte(client, board):
    items = _items(client, board, "jira_epics")
    assert sorted(item["value"] for item in items) == ["HELM-1", "HELM-2", "HELM-3"]


def test_T27_A2_browse_componenti_li_elenca_tutti(client, board):
    items = _items(client, board, "jira_components")
    assert sorted(item["value"] for item in items) == sorted(COMPONENTS)


def test_T27_A2_browse_label_le_elenca_tutte(client, board):
    items = _items(client, board, "jira_labels")
    assert sorted(item["value"] for item in items) == sorted(LABELS)


def test_T27_A2_browse_repository_parte_dalla_radice_con_le_cartelle(client, board):
    items = _items(client, board, "repo_paths")
    folders = {item["value"].rstrip("/*") for item in items if item["folder"]}
    assert {"docs", "src"} <= folders
    assert "src/payments" not in {item["value"].rstrip("/*") for item in items}


def test_T27_A2_browse_repository_entra_nella_sottocartella(client, board):
    items = _items(client, board, "repo_paths", path="src")
    by_value = {item["value"].rstrip("/*"): item for item in items}
    assert by_value["src/payments"]["folder"] is True
    assert by_value["src/main.py"]["folder"] is False
    assert "docs" not in by_value
    assert "src/payments/charge.py" not in by_value


def test_T27_A3_link_pagina_confluence_aggiunge_la_pagina_col_titolo(client, site_board):
    link = f"{SITE}/wiki/spaces/ENG/pages/9001/Architecture+decisions"
    items = _items(client, site_board, "link", link)
    assert len(items) == 1
    assert items[0]["group"] == "confluence_pages"
    assert "Architecture decisions" in items[0]["label"]
    assert "Architecture decisions" in items[0]["value"]


def test_T27_A3_link_epica_jira_va_nel_gruppo_delle_epiche(client, site_board):
    items = _items(client, site_board, "link", f"{SITE}/browse/HELM-1")
    assert len(items) == 1
    assert items[0]["group"] == "jira_epics"
    assert items[0]["value"] == "HELM-1"
    assert "Checkout redesign" in items[0]["label"]


def test_T27_A3_link_issue_jira_riconosciuta(client, site_board):
    items = _items(client, site_board, "link", f"{SITE}/browse/HELM-7")
    assert len(items) == 1
    assert items[0]["group"] in GROUPS
    assert "HELM-7" in items[0]["value"]


def test_T27_A3_link_file_del_repository_va_nei_percorsi(client, site_board):
    link = f"{REPO_URL}/src/main/src/payments/charge.py"
    items = _items(client, site_board, "link", link)
    assert len(items) == 1
    assert items[0]["group"] == "repo_paths"
    assert items[0]["value"] == "src/payments/charge.py"
    assert items[0]["folder"] is False


def test_T27_A3_link_cartella_del_repository_segnata_come_cartella(client, site_board):
    link = f"{REPO_URL}/src/main/src/payments/"
    items = _items(client, site_board, "link", link)
    assert len(items) == 1
    assert items[0]["group"] == "repo_paths"
    assert items[0]["value"].rstrip("/*") == "src/payments"
    assert items[0]["folder"] is True


def test_T27_A3_link_non_riconosciuto_risponde_senza_elementi(client, site_board):
    assert _items(client, site_board, "link", "https://example.com/some/page") == []
    assert _items(client, site_board, "link", "not a link at all") == []


def test_T27_A3_link_di_un_altro_repository_non_e_riconosciuto(client, site_board):
    link = "https://bitbucket.org/globex/gadgets/src/main/src/payments/charge.py"
    assert _items(client, site_board, "link", link) == []


def test_T27_A3_link_di_un_altro_sito_non_e_riconosciuto(client, site_board):
    link = "https://other.example.org/wiki/spaces/ENG/pages/9001/Architecture+decisions"
    assert _items(client, site_board, "link", link) == []


def test_T27_A4_tipo_non_valido_risponde_422_validation_error(client, board):
    response = _search(client, board, "bogus", "abc")
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert set(body) == {"error", "message", "detail"}


def test_T27_A4_tipo_mancante_risponde_422_validation_error(client, board):
    response = client.get("/api/sources/search", params={"q": "abc"}, headers=board)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


@pytest.mark.parametrize(
    ("failing", "kind", "q"),
    [
        ("confluence", "confluence_pages", "payments"),
        ("confluence", "confluence_pages", ""),
        ("jira", "jira_epics", "checkout"),
        ("jira", "jira_epics", ""),
        ("jira", "jira_components", "bill"),
        ("jira", "jira_labels", "pay"),
        ("bitbucket", "repo_paths", "payments"),
        ("bitbucket", "repo_paths", ""),
    ],
)
def test_T27_A4_fonte_che_risponde_con_errore_da_502_upstream_error(
    client, board, world, failing, kind, q
):
    world.failing.add(failing)
    response = _search(client, board, kind, q)
    assert response.status_code == 502
    body = response.json()
    assert body["error"] == "upstream_error"
    assert set(body) == {"error", "message", "detail"}
    assert VALID_TOKEN not in response.text
    assert SYSTEM_TOKEN not in response.text


def test_T27_A5_riferimenti_scelti_dalla_ricerca_finiscono_nelle_sources_della_tile(client, board):
    page = _items(client, board, "confluence_pages", "payments")[0]
    epic = _items(client, board, "jira_epics", "checkout")[0]
    label = _items(client, board, "jira_labels", "pay")[0]
    path = next(
        item
        for item in _items(client, board, "repo_paths", "payments")
        if item["value"].rstrip("/*") == "src/payments/charge.py"
    )
    taken = {
        (t["q"], t["r"])
        for t in client.get("/api/board", params={"projectKey": "HELM"}, headers=board).json()[
            "tiles"
        ]
    }
    q, r = next((q, r) for q in range(-5, 6) for r in range(-5, 6) if (q, r) not in taken)
    sources = {
        "confluence_pages": [page["value"]],
        "jira_epics": [epic["value"]],
        "jira_components": [],
        "jira_labels": [label["value"]],
        "repo_paths": [path["value"]],
    }
    body = {
        "title": "Payments",
        "description": "Payments and billing",
        "biome": "mare",
        "pawn_set": "barche",
        "color": "verde abete",
        "q": q,
        "r": r,
        "sources": sources,
    }
    response = client.post("/api/tiles", json=body, headers=board)
    assert response.status_code == 200, response.text
    assert response.json()["sources"] == sources
    tiles = client.get("/api/board", params={"projectKey": "HELM"}, headers=board).json()["tiles"]
    saved = next(t for t in tiles if t["title"] == "Payments")
    assert saved["sources"] == sources
