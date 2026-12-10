import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncEngine

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"

STATUS_INFO: dict[str, tuple[str, str, str | None, list[str]]] = {
    "todo": ("To Do", "new", None, []),
    "in_progress": ("In Progress", "indeterminate", None, []),
    "done": ("Done", "done", "Done", []),
    "wont_do": ("Done", "done", "Won't Do", ["wont-do"]),
}

DEPENDENCY_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "docker-compose.yml",
    "dockerfile",
}
CONFIG_SUFFIXES = (".yaml", ".yml", ".toml", ".json", ".ini", ".env")


@dataclass(frozen=True)
class IngestedScenario:
    tenant_id: UUID
    board_id: UUID
    project_key: str
    issue_keys: dict[str, str]
    page_ids: dict[str, str]
    tiles_by_title: dict[str, UUID]
    raw_event_count: int
    raw_refs: dict[UUID, str]


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        moment = value if value.tzinfo else value.replace(tzinfo=UTC)
        return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(value)


def _when(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _is_dependency_file(path: str) -> bool:
    lowered = path.lower()
    name = lowered.rsplit("/", 1)[-1]
    return (
        name in DEPENDENCY_FILES or lowered.startswith("config/") or name.endswith(CONFIG_SUFFIXES)
    )


@contextmanager
def postgres_database() -> Iterator[str]:
    from alembic import command
    from alembic.config import Config
    from testcontainers.postgres import PostgresContainer

    previous = os.environ.get("DATABASE_URL")
    with PostgresContainer("pgvector/pgvector:pg16", driver="psycopg") as container:
        url = container.get_connection_url()
        os.environ["DATABASE_URL"] = url
        try:
            config = Config(str(BACKEND_DIR / "alembic.ini"))
            config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
            config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
            command.upgrade(config, "head")
            yield url
        finally:
            if previous is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = previous


def _build_jira_rows(
    tenant_id: UUID,
    board_id: UUID,
    scenario: dict[str, Any],
    issue_keys: dict[str, str],
    site_url: str,
) -> tuple[list[dict[str, Any]], dict[UUID, str]]:
    from helmuth.demo.scenario import fill

    rows: list[dict[str, Any]] = []
    raw_refs: dict[UUID, str] = {}

    def add(
        kind: str,
        external_id: str,
        version: str,
        at: Any,
        payload: dict[str, Any],
        scenario_ref: str,
    ) -> None:
        raw_id = uuid4()
        raw_refs[raw_id] = scenario_ref
        rows.append(
            {
                "id": raw_id,
                "tenant_id": tenant_id,
                "board_id": board_id,
                "source": "jira",
                "kind": kind,
                "external_id": external_id,
                "version": version,
                "occurred_at": _when(at),
                "payload": payload,
            }
        )

    for item in scenario["issues"]:
        local_key = item["key"]
        key = issue_keys[local_key]
        changes = item.get("status_changes") or []
        final_status, final_category, final_resolution, final_labels = STATUS_INFO["todo"]
        for change in changes:
            final_status, final_category, final_resolution, final_labels = STATUS_INFO[
                change["status"]
            ]
        snapshot = {
            "key": key,
            "summary": item["title"],
            "status": final_status,
            "status_category": final_category,
            "resolution": final_resolution,
            "labels": list(final_labels),
            "url": f"{site_url}/browse/{key}",
        }
        add(
            "issue",
            key,
            _iso(item["created_at"]),
            item["created_at"],
            {
                "issue": snapshot,
                "description": fill(item["description"], issue_keys),
                "author": "eval",
                "generated": False,
            },
            f"issue:{local_key}",
        )
        for comment in item.get("comments") or []:
            add(
                "comment",
                f"{key}:{comment['id']}",
                _iso(comment["at"]),
                comment["at"],
                {
                    "issue": snapshot,
                    "body": fill(comment["body"], issue_keys),
                    "author": "eval",
                    "generated": False,
                },
                f"comment:{local_key}:{comment['id']}",
            )
        prev_status, _, prev_resolution, _ = STATUS_INFO["todo"]
        for index, change in enumerate(changes, start=1):
            next_status, _, next_resolution, _ = STATUS_INFO[change["status"]]
            change_items: list[dict[str, Any]] = [
                {"field": "status", "fromString": prev_status, "toString": next_status}
            ]
            if next_resolution != prev_resolution:
                change_items.append(
                    {
                        "field": "resolution",
                        "fromString": prev_resolution,
                        "toString": next_resolution,
                    }
                )
            entry_id = f"{key}:status:{index}"
            add(
                "issue_change",
                entry_id,
                entry_id,
                change["at"],
                {
                    "issue": snapshot,
                    "items": change_items,
                    "author": "eval",
                    "generated": False,
                },
                f"status:{local_key}:{index}",
            )
            prev_status = next_status
            prev_resolution = next_resolution
    return rows, raw_refs


def _build_confluence_rows(
    tenant_id: UUID,
    board_id: UUID,
    scenario: dict[str, Any],
    issue_keys: dict[str, str],
    site_url: str,
) -> tuple[list[dict[str, Any]], dict[UUID, str]]:
    from helmuth.demo.scenario import fill
    from helmuth.ingest import storage

    rows: list[dict[str, Any]] = []
    raw_refs: dict[UUID, str] = {}

    for page in scenario["pages"]:
        page_id = str(page["id"])
        previous: list[str] = []
        for number, version in enumerate(page["versions"], start=1):
            rendered = storage.text_to_storage(fill(version["body"], issue_keys))
            blocks = storage.storage_blocks(rendered)
            added = storage.added_blocks(previous, blocks)
            previous = blocks
            raw_id = uuid4()
            raw_refs[raw_id] = f"page:{page_id}:v{number}"
            rows.append(
                {
                    "id": raw_id,
                    "tenant_id": tenant_id,
                    "board_id": board_id,
                    "source": "confluence",
                    "kind": "page_version",
                    "external_id": page_id,
                    "version": str(number),
                    "occurred_at": _when(version["at"]),
                    "payload": {
                        "page_id": page_id,
                        "title": page["title"],
                        "version": number,
                        "blocks": blocks,
                        "added": added,
                        "url": (
                            f"{site_url}/wiki/pages/viewpage.action"
                            f"?pageId={page_id}&pageVersion={number}"
                        ),
                    },
                }
            )
    return rows, raw_refs


def _build_bitbucket_rows(
    tenant_id: UUID,
    board_id: UUID,
    scenario: dict[str, Any],
    issue_keys: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[UUID, str]]:
    from helmuth.demo.scenario import fill

    rows: list[dict[str, Any]] = []
    raw_refs: dict[UUID, str] = {}

    def add(
        kind: str,
        external_id: str,
        version: str,
        at: Any,
        payload: dict[str, Any],
        scenario_ref: str,
    ) -> None:
        raw_id = uuid4()
        raw_refs[raw_id] = scenario_ref
        rows.append(
            {
                "id": raw_id,
                "tenant_id": tenant_id,
                "board_id": board_id,
                "source": "bitbucket",
                "kind": kind,
                "external_id": external_id,
                "version": version,
                "occurred_at": _when(at),
                "payload": payload,
            }
        )

    for pr in scenario["pull_requests"]:
        add(
            "pull_request",
            pr["id"],
            _iso(pr["created_at"]),
            pr["created_at"],
            {
                "id": pr["id"],
                "title": fill(pr["title"], issue_keys),
                "description": fill(pr["description"], issue_keys),
                "state": pr["state"],
                "demo": True,
            },
            f"pr:{pr['id']}",
        )
        for comment in pr.get("comments") or []:
            add(
                "pr_comment",
                f"{pr['id']}:{comment['id']}",
                _iso(comment["at"]),
                comment["at"],
                {"pr": pr["id"], "body": fill(comment["body"], issue_keys)},
                f"pr_comment:{pr['id']}:{comment['id']}",
            )
        commits = pr.get("commits") or []
        for commit in commits:
            add(
                "commit",
                commit["hash"],
                commit["hash"],
                commit["at"],
                {
                    "pr": pr["id"],
                    "hash": commit["hash"],
                    "message": fill(commit["message"], issue_keys),
                },
                f"commit:{commit['hash']}",
            )
        if not commits:
            continue
        last = commits[-1]
        for diff in pr.get("diffs") or []:
            path, _, summary = diff.partition(":")
            clean_path = path.strip()
            if not _is_dependency_file(clean_path):
                continue
            add(
                "dependency_diff",
                f"{last['hash']}:{clean_path}",
                last["hash"],
                last["at"],
                {
                    "pr": pr["id"],
                    "commit": last["hash"],
                    "path": clean_path,
                    "summary": summary.strip(),
                },
                f"diff:{last['hash']}:{clean_path}",
            )
    return rows, raw_refs


def _build_links(
    tenant_id: UUID,
    board_id: UUID,
    scenario: dict[str, Any],
    issue_keys: dict[str, str],
) -> list[dict[str, Any]]:
    from helmuth.demo.scenario import referenced_keys

    edges: dict[tuple[str, str, str], datetime] = {}

    def add(from_ref: str, to_ref: str, relation: str, at: Any) -> None:
        moment = _when(at)
        key = (from_ref, to_ref, relation)
        if key not in edges or edges[key] < moment:
            edges[key] = moment

    for pr in scenario["pull_requests"]:
        for local in referenced_keys(f"{pr['title']} {pr['description']}"):
            if local in issue_keys:
                add(
                    f"jira:issue:{issue_keys[local]}",
                    f"bitbucket:pr:{pr['id']}",
                    "issue_pr",
                    pr["created_at"],
                )
        for commit in pr.get("commits") or []:
            add(
                f"bitbucket:pr:{pr['id']}",
                f"bitbucket:commit:{commit['hash']}",
                "pr_commit",
                commit["at"],
            )
            for local in referenced_keys(commit["message"]):
                if local in issue_keys:
                    add(
                        f"jira:issue:{issue_keys[local]}",
                        f"bitbucket:commit:{commit['hash']}",
                        "issue_commit",
                        commit["at"],
                    )
    for page in scenario["pages"]:
        add(
            f"jira:issue:{issue_keys[page['issue']]}",
            f"confluence:page:{page['id']}",
            "issue_page",
            page["versions"][0]["at"],
        )
    return [
        {
            "tenant_id": tenant_id,
            "board_id": board_id,
            "from_ref": from_ref,
            "to_ref": to_ref,
            "relation": relation,
            "source": "payload",
            "observed_at": observed,
        }
        for (from_ref, to_ref, relation), observed in edges.items()
    ]


async def ingest_scenario(
    engine: AsyncEngine,
    scenario: dict[str, Any] | None = None,
    project_key: str = "DEMO",
    space_key: str = "DEMO",
) -> IngestedScenario:
    from helmuth import eventstore
    from helmuth.db.engine import connect
    from helmuth.db.tables import boards, chunks, link_map, raw_events, spec_documents, tenants
    from helmuth.demo.scenario import fill, load_scenario
    from helmuth.domain.default_tiles import DEFAULT_TILES
    from helmuth.domain.models import BoardCreated, Fact, Tile, TileCreated
    from helmuth.ingest.storage import text_to_storage
    from helmuth.pipeline import chunking

    data = load_scenario() if scenario is None else scenario
    site_url = "https://eval.local"
    issue_keys = {
        item["key"]: f"{project_key}-{index}" for index, item in enumerate(data["issues"], start=1)
    }
    page_ids = {page["id"]: str(page["id"]) for page in data["pages"]}

    async with connect(engine) as conn:
        tenant_id: UUID = (
            await conn.execute(
                tenants.insert()
                .values(
                    installation_id=f"eval-{uuid4()}",
                    site_url=site_url,
                    api_base_url="https://api.atlassian.com/ex/jira/eval-cloud",
                    app_id="eval-app",
                )
                .returning(tenants.c.id)
            )
        ).scalar_one()
        board_id: UUID = (
            await conn.execute(
                boards.insert()
                .values(
                    tenant_id=tenant_id,
                    jira_project_key=project_key,
                    status="draft",
                    is_demo=True,
                    confluence_space_key=space_key,
                )
                .returning(boards.c.id)
            )
        ).scalar_one()

        tiles_by_title: dict[str, UUID] = {}
        facts: list[Fact] = [BoardCreated(jira_project_key=project_key, demo=True)]
        for spec in DEFAULT_TILES:
            tile_id = uuid4()
            tiles_by_title[spec.title] = tile_id
            facts.append(TileCreated(tile=Tile(id=tile_id, **spec.model_dump())))
        await eventstore.append(conn, tenant_id, board_id, facts, "system")

        spec_page = data["spec"]["page"]
        spec_page_date = _when(spec_page["date"])
        now = datetime.now(UTC)
        page_doc_id: UUID = (
            await conn.execute(
                spec_documents.insert()
                .values(
                    tenant_id=tenant_id,
                    board_id=board_id,
                    kind="confluence",
                    ref="spec-page",
                    title=spec_page["title"],
                    version="1",
                    version_date=spec_page_date,
                    fetched_at=now,
                )
                .returning(spec_documents.c.id)
            )
        ).scalar_one()
        page_html = text_to_storage(fill(spec_page["body"], issue_keys))
        for piece in chunking.chunk_storage_html(page_html, spec_page["title"]):
            await conn.execute(
                chunks.insert().values(
                    tenant_id=tenant_id,
                    document_id=page_doc_id,
                    section_path=piece.section_path,
                    text=piece.text,
                    version="1",
                )
            )

        readme = data["spec"]["readme"]
        readme_path = str(readme.get("path") or "README.md")
        readme_date = _when(readme["date"])
        readme_doc_id: UUID = (
            await conn.execute(
                spec_documents.insert()
                .values(
                    tenant_id=tenant_id,
                    board_id=board_id,
                    kind="repo_file",
                    ref=readme_path,
                    title=readme_path,
                    version="demo",
                    version_date=readme_date,
                    fetched_at=now,
                )
                .returning(spec_documents.c.id)
            )
        ).scalar_one()
        for piece in chunking.chunk_markdown(readme["body"], readme_path):
            await conn.execute(
                chunks.insert().values(
                    tenant_id=tenant_id,
                    document_id=readme_doc_id,
                    section_path=piece.section_path,
                    text=piece.text,
                    version="demo",
                )
            )

        time_zero = max(spec_page_date, readme_date)
        await conn.execute(
            update(boards).where(boards.c.id == board_id).values(time_zero=time_zero)
        )

        jira_rows, jira_refs = _build_jira_rows(tenant_id, board_id, data, issue_keys, site_url)
        conf_rows, conf_refs = _build_confluence_rows(
            tenant_id, board_id, data, issue_keys, site_url
        )
        bb_rows, bb_refs = _build_bitbucket_rows(tenant_id, board_id, data, issue_keys)
        all_rows = [*jira_rows, *conf_rows, *bb_rows]
        if all_rows:
            await conn.execute(insert(raw_events).on_conflict_do_nothing(), all_rows)

        links = _build_links(tenant_id, board_id, data, issue_keys)
        if links:
            await conn.execute(insert(link_map).on_conflict_do_nothing(), links)

    raw_refs = {**jira_refs, **conf_refs, **bb_refs}
    return IngestedScenario(
        tenant_id=tenant_id,
        board_id=board_id,
        project_key=project_key,
        issue_keys=issue_keys,
        page_ids=page_ids,
        tiles_by_title=tiles_by_title,
        raw_event_count=len(all_rows),
        raw_refs=raw_refs,
    )
