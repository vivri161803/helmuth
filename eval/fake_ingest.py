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


def _status_tuple(status_key: str) -> tuple[str, str, str | None, list[str]]:
    from helmuth.jobs import load_demo

    category = load_demo.STATUS_CATEGORIES[status_key]
    if status_key == "wont_do":
        return (
            load_demo.TARGET_STATUS_NAMES["done"],
            category,
            load_demo.WONT_DO,
            [load_demo.WONT_DO_LABEL],
        )
    name = load_demo.TARGET_STATUS_NAMES[status_key]
    resolution = name if status_key == "done" else None
    return name, category, resolution, []


def _build_jira_rows(
    tenant_id: UUID,
    board_id: UUID,
    scenario: dict[str, Any],
    issue_keys: dict[str, str],
    site_url: str,
) -> tuple[list[dict[str, Any]], dict[UUID, str]]:
    from helmuth.demo.scenario import fill
    from helmuth.jobs import load_demo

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
                "occurred_at": load_demo._when(at),
                "payload": payload,
            }
        )

    for item in scenario["issues"]:
        local_key = item["key"]
        key = issue_keys[local_key]
        changes = item.get("status_changes") or []
        final_status, final_category, final_resolution, final_labels = _status_tuple("todo")
        for change in changes:
            final_status, final_category, final_resolution, final_labels = _status_tuple(
                change["status"]
            )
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
            load_demo._iso(item["created_at"]),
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
                load_demo._iso(comment["at"]),
                comment["at"],
                {
                    "issue": snapshot,
                    "body": fill(comment["body"], issue_keys),
                    "author": "eval",
                    "generated": False,
                },
                f"comment:{local_key}:{comment['id']}",
            )
        prev_status, _, prev_resolution, _ = _status_tuple("todo")
        for index, change in enumerate(changes, start=1):
            next_status, _, next_resolution, _ = _status_tuple(change["status"])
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
    from helmuth.jobs import load_demo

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
                    "occurred_at": load_demo._when(version["at"]),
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


def _bitbucket_scenario_ref(kind: str, external_id: str) -> str:
    prefix_map = {
        "pull_request": "pr",
        "pr_comment": "pr_comment",
        "commit": "commit",
        "dependency_diff": "diff",
    }
    return f"{prefix_map.get(kind, kind)}:{external_id}"


def _build_demo_loader(
    engine: AsyncEngine,
    tenant_id: UUID,
    board_id: UUID,
    project_key: str,
    space_key: str,
    scenario: dict[str, Any],
    issue_keys: dict[str, str],
    page_ids: dict[str, str],
) -> Any:
    from helmuth.ingest.confluence import ConfluenceClient
    from helmuth.ingest.jira import JiraClient
    from helmuth.jobs.load_demo import DemoLoader
    from helmuth.jobs.registry import JobRun

    run = JobRun(
        engine=engine,
        job_id=uuid4(),
        tenant_id=tenant_id,
        board_id=board_id,
        type="load_demo",
        phase="process",
        params={"jira_project_key": project_key, "confluence_space_key": space_key},
    )
    loader = DemoLoader(run, JiraClient("eval", ""), ConfluenceClient("eval", ""))
    loader.scenario = scenario
    loader.keys = dict(issue_keys)
    loader.pages = dict(page_ids)
    return loader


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
    from helmuth.jobs import load_demo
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
        spec_page_date = load_demo._when(spec_page["date"])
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
        readme_date = load_demo._when(readme["date"])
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

        loader = _build_demo_loader(
            engine, tenant_id, board_id, project_key, space_key, data, issue_keys, page_ids
        )
        bb_rows: list[dict[str, Any]] = []
        bb_refs: dict[UUID, str] = {}
        for row in loader._raw_rows(board_id):
            raw_id = uuid4()
            bb_refs[raw_id] = _bitbucket_scenario_ref(str(row["kind"]), str(row["external_id"]))
            bb_rows.append({"id": raw_id, **row})

        jira_rows, jira_refs = _build_jira_rows(tenant_id, board_id, data, issue_keys, site_url)
        conf_rows, conf_refs = _build_confluence_rows(
            tenant_id, board_id, data, issue_keys, site_url
        )
        all_rows = [*jira_rows, *conf_rows, *bb_rows]
        if all_rows:
            await conn.execute(insert(raw_events).on_conflict_do_nothing(), all_rows)

        links: list[dict[str, Any]] = list(loader._links(board_id))
        seen_links = {(row["from_ref"], row["to_ref"], row["relation"]) for row in links}
        for pr in data["pull_requests"]:
            for commit in pr.get("commits") or []:
                key = (
                    f"bitbucket:pr:{pr['id']}",
                    f"bitbucket:commit:{commit['hash']}",
                    "pr_commit",
                )
                if key not in seen_links:
                    seen_links.add(key)
                    links.append(
                        {
                            "tenant_id": tenant_id,
                            "board_id": board_id,
                            "from_ref": key[0],
                            "to_ref": key[1],
                            "relation": key[2],
                            "source": "payload",
                            "observed_at": load_demo._when(commit["at"]),
                        }
                    )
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
