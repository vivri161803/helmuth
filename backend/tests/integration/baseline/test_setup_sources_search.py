from typing import Any

import httpx
import pytest

from ..data import REPO_URL, VALID_TOKEN
from .conftest import CLOUD_ID, SYSTEM_TOKEN
from .test_sources_search import world  # noqa: F401

USER_TOKEN = "user-token-setup-search"
PERMISSIONS = f"/ex/jira/{CLOUD_ID}/rest/api/3/mypermissions"


@pytest.fixture
def browsable(fake_bitbucket: Any, world: Any) -> dict[str, bool]:  # noqa: F811
    state = {"browse": True}
    inner = fake_bitbucket.route

    def route(request: httpx.Request, jwks: dict) -> httpx.Response:
        if request.url.path.rstrip("/") == PERMISSIONS:
            if request.headers.get("authorization") != f"Bearer {USER_TOKEN}":
                return httpx.Response(401, json={"message": "unauthorized"}, request=request)
            wanted = request.url.params.get("permissions", "").split(",")
            granted = {name: {"havePermission": state["browse"]} for name in wanted if name}
            return httpx.Response(200, json={"permissions": granted}, request=request)
        return inner(request, jwks)

    fake_bitbucket.route = route
    return state


@pytest.fixture
def wizard_headers(headers_a: dict[str, str]) -> dict[str, str]:
    return {**headers_a, "x-forge-oauth-system": SYSTEM_TOKEN, "x-forge-oauth-user": USER_TOKEN}


def _search(client: Any, headers: dict[str, str], kind: str, q: str = "", **extra: Any) -> Any:
    body = {
        "kind": kind,
        "q": q,
        "jira_project_key": "HELM",
        "repository_url": REPO_URL,
        "token": VALID_TOKEN,
        **extra,
    }
    return client.post("/api/setup/sources/search", json=body, headers=headers)


def test_T20_wizard_cerca_le_pagine_confluence_senza_board(client, browsable, wizard_headers):
    response = _search(client, wizard_headers, "confluence_pages", "payments")

    assert response.status_code == 200, response.text
    items = response.json()["items"]
    assert len(items) == 1
    assert "Payments runbook" in items[0]["label"]


def test_T20_wizard_cerca_le_epiche_del_progetto_senza_board(client, browsable, wizard_headers):
    response = _search(client, wizard_headers, "jira_epics")

    assert response.status_code == 200, response.text
    assert response.json()["items"]
    assert all(item["group"] == "jira_epics" for item in response.json()["items"])


def test_T20_wizard_cerca_i_percorsi_con_il_token_appena_verificato(
    client, browsable, wizard_headers
):
    response = _search(client, wizard_headers, "repo_paths", "payments")

    assert response.status_code == 200, response.text
    values = {item["value"].rstrip("/*") for item in response.json()["items"]}
    assert "src/payments" in values


def test_T20_wizard_con_un_token_del_repository_sbagliato_la_ricerca_fallisce(
    client, browsable, wizard_headers
):
    response = _search(client, wizard_headers, "repo_paths", "payments", token="wrong")

    assert response.status_code == 502
    assert response.json()["error"] == "upstream_error"


def test_T20_wizard_un_progetto_che_l_utente_non_vede_e_rifiutato(
    client, browsable, wizard_headers
):
    browsable["browse"] = False

    response = _search(client, wizard_headers, "confluence_pages", "payments")

    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_T20_wizard_senza_token_dell_utente_e_rifiutato(client, browsable, headers_a):
    headers = {**headers_a, "x-forge-oauth-system": SYSTEM_TOKEN}

    response = _search(client, headers, "confluence_pages", "payments")

    assert response.status_code == 403


def test_T20_wizard_url_del_repository_non_valido_risponde_422(client, browsable, wizard_headers):
    response = _search(client, wizard_headers, "repo_paths", repository_url="https://example.com/x")

    assert response.status_code == 422
