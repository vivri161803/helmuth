from typing import Any

import pytest

from helmuth.ingest import confluence as confluence_module
from helmuth.ingest.atlassian import AtlassianError
from helmuth.ingest.confluence import ConfluenceClient


class ConfluenceWithAutoVersions:
    def __init__(self, current_version: int) -> None:
        self.current_version = current_version
        self.bodies: list[str] = []

    async def __call__(
        self,
        method: str,
        url: str,
        token: str,
        params: dict[str, Any] | None = None,
        body: Any = None,
    ) -> Any:
        path = url.split("/wiki/api/v2", 1)[1]
        if method == "GET" and path == "/pages/4947969":
            return {
                "id": "4947969",
                "title": "Payments",
                "version": {"number": self.current_version},
            }
        if method == "PUT" and path == "/pages/4947969":
            if body["version"]["number"] != self.current_version + 1:
                raise AtlassianError("409 from Atlassian", 409)
            self.current_version += 1
            self.bodies.append(body["body"]["value"])
            return {"id": "4947969", "version": {"number": self.current_version}}
        raise AssertionError(f"unexpected call {method} {path}")


@pytest.fixture
def confluence_at_version_3(monkeypatch: pytest.MonkeyPatch) -> ConfluenceWithAutoVersions:
    fake = ConfluenceWithAutoVersions(current_version=3)
    monkeypatch.setattr(confluence_module, "request_json", fake)
    return fake


async def test_update_page_usa_la_versione_successiva_a_quella_attuale_della_pagina(
    confluence_at_version_3: ConfluenceWithAutoVersions,
) -> None:
    client = ConfluenceClient("cloud", "token")

    await client.update_page("4947969", "Payments", "<p>second</p>")
    await client.update_page("4947969", "Payments", "<p>third</p>")

    assert confluence_at_version_3.current_version == 5
    assert confluence_at_version_3.bodies == ["<p>second</p>", "<p>third</p>"]
