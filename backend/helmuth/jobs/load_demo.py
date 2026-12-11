import re
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from helmuth import eventstore
from helmuth.db.engine import connect
from helmuth.db.tables import boards, link_map, raw_events, spec_documents, tenants
from helmuth.demo.scenario import fill, load_scenario, referenced_keys, shifted_to
from helmuth.domain.default_tiles import DEFAULT_TILES
from helmuth.domain.models import BoardCreated, Fact, Tile, TileCreated
from helmuth.ingest.atlassian import (
    AtlassianError,
    AtlassianTokenRejected,
    cloud_id_from_api_base_url,
)
from helmuth.ingest.confluence import ConfluenceClient
from helmuth.ingest.jira import JiraClient
from helmuth.ingest.storage import text_to_storage
from helmuth.jobs import queue
from helmuth.jobs.registry import JobFailed, JobRun, job_handler

REQUIRED_PERMISSIONS = ["CREATE_ISSUES", "TRANSITION_ISSUES", "ADD_COMMENTS", "EDIT_ISSUES"]
STATUS_CATEGORIES = {
    "todo": "new",
    "in_progress": "indeterminate",
    "done": "done",
    "wont_do": "done",
}
WONT_DO = "Won't Do"
WONT_DO_LABEL = "wont-do"
WONT_DO_NAME = re.compile(r"won.?t\s*do", re.IGNORECASE)
TARGET_STATUS_NAMES = {"todo": "To Do", "in_progress": "In Progress", "done": "Done"}
DEPENDENCY_FILES = {
    "requirements.txt",
    "pyproject.toml",
    "package.json",
    "docker-compose.yml",
    "dockerfile",
}
CONFIG_SUFFIXES = (".yaml", ".yml", ".toml", ".json", ".ini", ".env")
STEPS = ("permissions", "issues", "pages", "board", "bitbucket")
ISSUES_PROGRESS = 60
PAGES_PROGRESS = 85


def _iso(value: Any) -> str:
    if isinstance(value, datetime):
        moment = value if value.tzinfo else value.replace(tzinfo=UTC)
        return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(value)


def _when(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def _is_dependency_file(path: str) -> bool:
    lowered = path.lower()
    name = lowered.rsplit("/", 1)[-1]
    return (
        name in DEPENDENCY_FILES or lowered.startswith("config/") or name.endswith(CONFIG_SUFFIXES)
    )


def _status_name(transition: dict[str, Any]) -> str:
    return str((transition.get("to") or {}).get("name") or transition.get("name") or "")


def _preferred(options: list[dict[str, Any]], target: str) -> dict[str, Any]:
    wanted = TARGET_STATUS_NAMES.get(target, "").casefold()
    for transition in options:
        if _status_name(transition).casefold() == wanted:
            return transition
    if target == "done":
        for transition in options:
            if not WONT_DO_NAME.search(_status_name(transition)):
                return transition
    return options[0]


def _issue_ref(key: str) -> str:
    return f"jira:issue:{key}"


class DemoLoader:
    def __init__(self, run: JobRun, jira: JiraClient, confluence: ConfluenceClient) -> None:
        self.run = run
        self.jira = jira
        self.confluence = confluence
        self.scenario = shifted_to(load_scenario(), datetime.now(UTC).date())
        self.project_key = str(run.params["jira_project_key"])
        self.space_key = str(run.params["confluence_space_key"])
        self.keys: dict[str, str] = {}
        self.pages: dict[str, str] = {}
        self.spec_page_id = ""
        self.warnings: list[str] = []
        self.completed: list[str] = []

    async def check_permissions(self) -> None:
        missing = await self.jira.missing_permissions(self.project_key, REQUIRED_PERMISSIONS)
        if "CREATE_ISSUES" in missing:
            raise JobFailed("app_missing_permissions")
        if missing:
            self.warnings.append("missing project permissions: " + ", ".join(missing))
        self.completed.append(STEPS[0])

    async def _move_to(self, issue_key: str, target: str) -> bool:
        category = STATUS_CATEGORIES[target]
        options = [
            transition
            for transition in await self.jira.transitions(issue_key)
            if ((transition.get("to") or {}).get("statusCategory") or {}).get("key") == category
        ]
        if not options:
            return False
        if target != "wont_do":
            await self.jira.transition(issue_key, str(_preferred(options, target)["id"]))
            return True
        for transition in options:
            allowed = (
                ((transition.get("fields") or {}).get("resolution") or {}).get("allowedValues")
            ) or []
            if any(value.get("name") == WONT_DO for value in allowed):
                await self.jira.transition(issue_key, str(transition["id"]), resolution=WONT_DO)
                return True
        await self.jira.add_label(issue_key, WONT_DO_LABEL)
        await self.jira.transition(issue_key, str(options[0]["id"]))
        return True

    async def create_issues(self) -> None:
        issue_type = await self.jira.issue_type(self.project_key)
        items = self.scenario["issues"]
        for item in items:
            key = await self.jira.create_issue(
                self.project_key,
                issue_type,
                item["title"],
                fill(item["description"], self.keys),
            )
            self.keys[item["key"]] = key
            await self.jira.set_property(key, "helmuth.demo_date", _iso(item["created_at"]))
        for index, item in enumerate(items, start=1):
            key = self.keys[item["key"]]
            comment_dates: dict[str, str] = {}
            for comment in item.get("comments") or []:
                comment_id = await self.jira.add_comment(key, fill(comment["body"], self.keys))
                comment_dates[comment_id] = _iso(comment["at"])
            if comment_dates:
                await self.jira.set_property(key, "helmuth.demo_comment_dates", comment_dates)
            changes = item.get("status_changes") or []
            for change in changes:
                if not await self._move_to(key, change["status"]):
                    self.warnings.append(
                        f"{key}: no transition to {change['status']}, left in the previous status"
                    )
                    break
            if changes:
                await self.jira.set_property(
                    key, "helmuth.demo_status_dates", [_iso(c["at"]) for c in changes]
                )
            await self.run.report(progress=ISSUES_PROGRESS * index // len(items))
        self.completed.append(STEPS[1])

    def _page_url(self, site_url: str | None, page_id: str) -> str:
        return f"{site_url or ''}/wiki/pages/viewpage.action?pageId={page_id}"

    async def create_pages(self, site_url: str | None) -> None:
        space_id = await self.confluence.space_id(self.space_key)
        if space_id is None:
            raise JobFailed("confluence_space_not_found")
        spec = self.scenario["spec"]["page"]
        self.spec_page_id = await self.confluence.create_page(
            space_id, spec["title"], text_to_storage(fill(spec["body"], self.keys))
        )
        await self.confluence.set_property(
            self.spec_page_id, "helmuth.demo_date", _iso(spec["date"])
        )
        for page in self.scenario["pages"]:
            versions = page["versions"]
            page_id = await self.confluence.create_page(
                space_id, page["title"], text_to_storage(fill(versions[0]["body"], self.keys))
            )
            for version in versions[1:]:
                await self.confluence.update_page(
                    page_id,
                    page["title"],
                    text_to_storage(fill(version["body"], self.keys)),
                )
            await self.confluence.set_property(
                page_id, "helmuth.demo_version_dates", [_iso(v["at"]) for v in versions]
            )
            self.pages[page["id"]] = page_id
            issue_key = self.keys[page["issue"]]
            await self.jira.add_remote_link(
                issue_key, self._page_url(site_url, page_id), page["title"]
            )
        self.completed.append(STEPS[2])

    def _raw_rows(self, board_id: UUID) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []

        def add(
            kind: str, external_id: str, version: str, at: Any, payload: dict[str, Any]
        ) -> None:
            rows.append(
                {
                    "tenant_id": self.run.tenant_id,
                    "board_id": board_id,
                    "source": "bitbucket",
                    "kind": kind,
                    "external_id": external_id,
                    "version": version,
                    "occurred_at": _when(at),
                    "payload": payload,
                }
            )

        for pr in self.scenario["pull_requests"]:
            add(
                "pull_request",
                pr["id"],
                _iso(pr["created_at"]),
                pr["created_at"],
                {
                    "id": pr["id"],
                    "title": fill(pr["title"], self.keys),
                    "description": fill(pr["description"], self.keys),
                    "state": pr["state"],
                    "demo": True,
                },
            )
            for comment in pr.get("comments") or []:
                add(
                    "pr_comment",
                    f"{pr['id']}:{comment['id']}",
                    _iso(comment["at"]),
                    comment["at"],
                    {"pr": pr["id"], "body": fill(comment["body"], self.keys)},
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
                        "message": fill(commit["message"], self.keys),
                    },
                )
            if not commits:
                continue
            last = commits[-1]
            for diff in pr.get("diffs") or []:
                path, _, summary = diff.partition(":")
                if not _is_dependency_file(path.strip()):
                    continue
                add(
                    "dependency_diff",
                    f"{last['hash']}:{path.strip()}",
                    last["hash"],
                    last["at"],
                    {
                        "pr": pr["id"],
                        "commit": last["hash"],
                        "path": path.strip(),
                        "summary": summary.strip(),
                    },
                )
        return rows

    def _links(self, board_id: UUID) -> list[dict[str, Any]]:
        edges: dict[tuple[str, str, str], datetime] = {}

        def add(from_ref: str, to_ref: str, relation: str, at: Any) -> None:
            moment = _when(at)
            key = (from_ref, to_ref, relation)
            if key not in edges or edges[key] < moment:
                edges[key] = moment

        for pr in self.scenario["pull_requests"]:
            for local in referenced_keys(f"{pr['title']} {pr['description']}"):
                if local in self.keys:
                    add(
                        _issue_ref(self.keys[local]),
                        f"bitbucket:pr:{pr['id']}",
                        "issue_pr",
                        pr["created_at"],
                    )
            for commit in pr.get("commits") or []:
                for local in referenced_keys(commit["message"]):
                    if local in self.keys:
                        add(
                            _issue_ref(self.keys[local]),
                            f"bitbucket:commit:{commit['hash']}",
                            "issue_commit",
                            commit["at"],
                        )
        for page in self.scenario["pages"]:
            add(
                _issue_ref(self.keys[page["issue"]]),
                f"confluence:page:{self.pages[page['id']]}",
                "issue_page",
                page["versions"][0]["at"],
            )
        return [
            {
                "tenant_id": self.run.tenant_id,
                "board_id": board_id,
                "from_ref": from_ref,
                "to_ref": to_ref,
                "relation": relation,
                "source": "payload",
                "observed_at": observed,
            }
            for (from_ref, to_ref, relation), observed in edges.items()
        ]

    async def create_board(self, conn: AsyncConnection, actor: str) -> UUID:
        board_id: UUID = (
            await conn.execute(
                boards.insert()
                .values(
                    tenant_id=self.run.tenant_id,
                    jira_project_key=self.project_key,
                    status="draft",
                    is_demo=True,
                    confluence_space_key=self.space_key,
                )
                .returning(boards.c.id)
            )
        ).scalar_one()
        facts: list[Fact] = [BoardCreated(jira_project_key=self.project_key, demo=True)]
        facts.extend(
            TileCreated(tile=Tile(id=uuid4(), **spec.model_dump())) for spec in DEFAULT_TILES
        )
        await eventstore.append(conn, self.run.tenant_id, board_id, facts, actor)
        readme = self.scenario["spec"]["readme"]
        await conn.execute(
            spec_documents.insert(),
            [
                {
                    "tenant_id": self.run.tenant_id,
                    "board_id": board_id,
                    "kind": "confluence",
                    "ref": self.spec_page_id,
                    "title": self.scenario["spec"]["page"]["title"],
                },
                {
                    "tenant_id": self.run.tenant_id,
                    "board_id": board_id,
                    "kind": "repo_file",
                    "ref": readme.get("path") or "README.md",
                    "title": None,
                },
            ],
        )
        self.completed.append(STEPS[3])
        raw_rows = self._raw_rows(board_id)
        if raw_rows:
            await conn.execute(insert(raw_events).on_conflict_do_nothing(), raw_rows)
        link_rows = self._links(board_id)
        if link_rows:
            await conn.execute(insert(link_map).on_conflict_do_nothing(), link_rows)
        self.completed.append(STEPS[4])
        return board_id


async def _release_daily_limit(run: JobRun) -> None:
    async with connect(run.engine) as conn:
        await conn.execute(
            update(tenants).where(tenants.c.id == run.tenant_id).values(demo_loaded_on=None)
        )


@job_handler("load_demo")
async def load_demo(run: JobRun) -> dict[str, Any]:
    await run.report(phase="download", progress=0)
    token = run.tokens.get("system")
    board_id: UUID | None = None
    try:
        if not token:
            raise JobFailed("token_expired")
        async with connect(run.engine) as conn:
            tenant = (
                await conn.execute(
                    select(tenants.c.api_base_url, tenants.c.site_url).where(
                        tenants.c.id == run.tenant_id
                    )
                )
            ).one()
        cloud_id = cloud_id_from_api_base_url(tenant.api_base_url)
        loader = DemoLoader(run, JiraClient(cloud_id, token), ConfluenceClient(cloud_id, token))
        await loader.check_permissions()
        await loader.create_issues()
        await loader.create_pages(tenant.site_url)
        await run.report(progress=PAGES_PROGRESS)
        actor = str(run.params.get("actor") or "system")
        async with connect(run.engine) as conn:
            board_id = await loader.create_board(conn, actor)
    except AtlassianTokenRejected as error:
        await _release_daily_limit(run)
        raise JobFailed("token_expired") from error
    except AtlassianError as error:
        await _release_daily_limit(run)
        raise JobFailed("upstream_error") from error
    except BaseException:
        if board_id is None:
            await _release_daily_limit(run)
        raise
    await queue.enqueue(
        run.engine, run.tenant_id, board_id, "build_baseline", tokens={"system": token}
    )
    return {"completed_steps": loader.completed, "warnings": loader.warnings}
