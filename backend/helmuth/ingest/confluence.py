from dataclasses import dataclass
from datetime import datetime
from typing import Any

from helmuth.ingest.atlassian import confluence_base_url, get_json, request_json


@dataclass(frozen=True)
class ConfluencePage:
    id: str
    title: str
    version: int
    version_date: datetime | None
    storage_html: str


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def get_page(cloud_id: str, page_id: str, token: str) -> ConfluencePage:
    url = f"{confluence_base_url(cloud_id)}/wiki/api/v2/pages/{page_id}"
    body = await get_json(url, token, params={"body-format": "storage"})
    version = body.get("version") or {}
    storage = (body.get("body") or {}).get("storage") or {}
    return ConfluencePage(
        id=str(body.get("id") or page_id),
        title=body.get("title") or "",
        version=int(version.get("number") or 0),
        version_date=_parse_date(version.get("createdAt")),
        storage_html=storage.get("value") or "",
    )


class ConfluenceClient:
    def __init__(self, cloud_id: str, token: str) -> None:
        self.base = f"{confluence_base_url(cloud_id)}/wiki/api/v2"
        self.token = token

    async def _call(
        self, method: str, path: str, params: dict[str, Any] | None = None, body: Any = None
    ) -> Any:
        return await request_json(method, f"{self.base}{path}", self.token, params, body)

    async def spaces(self) -> list[dict[str, str]]:
        found: list[dict[str, str]] = []
        params: dict[str, Any] | None = {"limit": 250}
        path: str | None = "/spaces"
        while path:
            result = await self._call("GET", path, params=params) or {}
            found.extend(
                {"id": str(space["id"]), "key": space["key"], "name": space.get("name") or ""}
                for space in result.get("results") or []
            )
            next_link = (result.get("_links") or {}).get("next")
            path = next_link.split("/wiki/api/v2", 1)[-1] if next_link else None
            params = None
        return found

    async def space_id(self, space_key: str) -> str | None:
        result = await self._call("GET", "/spaces", params={"keys": space_key}) or {}
        for space in result.get("results") or []:
            if space.get("key") == space_key:
                return str(space["id"])
        return None

    async def create_page(self, space_id: str, title: str, storage: str) -> str:
        result = await self._call(
            "POST",
            "/pages",
            body={
                "spaceId": space_id,
                "status": "current",
                "title": title,
                "body": {"representation": "storage", "value": storage},
            },
        )
        return str(result["id"])

    async def update_page(self, page_id: str, title: str, storage: str) -> None:
        current = await self._call("GET", f"/pages/{page_id}")
        version = int(((current or {}).get("version") or {}).get("number") or 0) + 1
        await self.write_version(page_id, title, storage, version)

    async def read_page(self, page_id: str) -> ConfluencePage:
        body = await self._call("GET", f"/pages/{page_id}", params={"body-format": "storage"})
        body = body or {}
        version = body.get("version") or {}
        storage = (body.get("body") or {}).get("storage") or {}
        return ConfluencePage(
            id=str(body.get("id") or page_id),
            title=body.get("title") or "",
            version=int(version.get("number") or 0),
            version_date=_parse_date(version.get("createdAt")),
            storage_html=storage.get("value") or "",
        )

    async def write_version(self, page_id: str, title: str, storage: str, version: int) -> None:
        await self._call(
            "PUT",
            f"/pages/{page_id}",
            body={
                "id": page_id,
                "status": "current",
                "title": title,
                "body": {"representation": "storage", "value": storage},
                "version": {"number": version},
            },
        )

    async def set_property(self, page_id: str, key: str, value: Any) -> None:
        await self._call("POST", f"/pages/{page_id}/properties", body={"key": key, "value": value})

    async def get_property(self, page_id: str, key: str) -> Any:
        result = await self._call("GET", f"/pages/{page_id}/properties", params={"key": key})
        for item in (result or {}).get("results") or []:
            if item.get("key") == key:
                return item.get("value")
        return None


async def page_versions(cloud_id: str, page_id: str, token: str) -> list[dict[str, Any]]:
    base = confluence_base_url(cloud_id)
    found: list[dict[str, Any]] = []
    url: str | None = f"{base}/wiki/api/v2/pages/{page_id}/versions"
    params: dict[str, Any] | None = {"limit": 50, "sort": "modified-date"}
    while url:
        body = await request_json("GET", url, token, params=params) or {}
        params = None
        found.extend(body.get("results") or [])
        next_link = (body.get("_links") or {}).get("next")
        url = f"{base}{next_link}" if next_link else None
    return sorted(found, key=lambda item: int(item.get("number") or 0))


async def page_at_version(cloud_id: str, page_id: str, version: int, token: str) -> ConfluencePage:
    url = f"{confluence_base_url(cloud_id)}/wiki/api/v2/pages/{page_id}"
    body = await request_json(
        "GET", url, token, params={"version": version, "body-format": "storage"}
    )
    body = body or {}
    meta = body.get("version") or {}
    storage = (body.get("body") or {}).get("storage") or {}
    return ConfluencePage(
        id=str(body.get("id") or page_id),
        title=body.get("title") or "",
        version=int(meta.get("number") or version),
        version_date=_parse_date(meta.get("createdAt")),
        storage_html=storage.get("value") or "",
    )
