from dataclasses import dataclass
from datetime import datetime

from helmuth.ingest.atlassian import confluence_base_url, get_json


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
