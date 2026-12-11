from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth.db.tables import boards, tenants

BITBUCKET_WEB = "https://bitbucket.org"


@dataclass(frozen=True)
class LinkContext:
    site_url: str | None
    repo_workspace: str | None
    repo_slug: str | None

    @property
    def site(self) -> str | None:
        if not self.site_url:
            return None
        site = self.site_url.rstrip("/")
        return site if "://" in site else f"https://{site}"

    @property
    def repository(self) -> str | None:
        if not self.repo_workspace or not self.repo_slug:
            return None
        return f"{BITBUCKET_WEB}/{self.repo_workspace}/{self.repo_slug}"


async def link_context(conn: AsyncConnection, tenant_id: UUID, board_id: UUID) -> LinkContext:
    site_url = (
        await conn.execute(select(tenants.c.site_url).where(tenants.c.id == tenant_id))
    ).scalar_one_or_none()
    repo = (
        await conn.execute(
            select(boards.c.repo_workspace, boards.c.repo_slug).where(
                boards.c.id == board_id, boards.c.tenant_id == tenant_id
            )
        )
    ).first()
    return LinkContext(
        site_url=site_url,
        repo_workspace=repo.repo_workspace if repo else None,
        repo_slug=repo.repo_slug if repo else None,
    )


def _confluence_page(site: str | None, page_id: str) -> str | None:
    if not site or not page_id.isdigit():
        return None
    return f"{site}/wiki/pages/viewpage.action?pageId={page_id}"


def source_url(ref: str, source: str | None, context: LinkContext) -> str | None:
    kind, _, rest = ref.partition(":")
    if kind == "jira" and rest.startswith("issue:"):
        key = rest.removeprefix("issue:")
        return f"{context.site}/browse/{quote(key)}" if context.site and key else None
    if kind == "confluence" and rest.startswith("page:"):
        return _confluence_page(context.site, rest.removeprefix("page:").split(":", 1)[0])
    if kind == "bitbucket" and context.repository:
        if rest.startswith("commit:"):
            return f"{context.repository}/commits/{quote(rest.removeprefix('commit:'))}"
        if rest.startswith("pr:"):
            return f"{context.repository}/pull-requests/{quote(rest.removeprefix('pr:'))}"
    if source == "confluence":
        return _confluence_page(context.site, ref)
    if source == "repo_file" and context.repository and ref:
        return f"{context.repository}/src/HEAD/{quote(ref)}"
    return None


def with_url(item: Mapping[str, Any], context: LinkContext) -> dict[str, Any]:
    linked = dict(item)
    if not linked.get("url") and linked.get("ref"):
        linked["url"] = source_url(str(linked["ref"]), linked.get("source"), context)
    return linked
