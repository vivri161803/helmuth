import asyncio
import base64
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, cast

import httpx

from helmuth.demo.scenario import fill
from helmuth.ingest.confluence import ConfluenceClient
from helmuth.ingest.jira import JiraClient
from helmuth.jobs.load_demo import DemoLoader
from helmuth.jobs.registry import JobRun

REQUIRED = (
    "SEED_SITE_URL",
    "SEED_EMAIL",
    "SEED_ATLASSIAN_TOKEN",
    "SEED_BITBUCKET_WORKSPACE",
    "SEED_BITBUCKET_TOKEN",
)
BITBUCKET_API = "https://api.bitbucket.org/2.0"
TIMEOUT_SECONDS = 60.0
PROJECT_TEMPLATE = "com.pyxis.greenhopper.jira:gh-simplified-kanban-classic"
MAIN_BRANCH = "main"
ADDED_OR_REMOVED = re.compile(r"^([+-])\s*(.+)$")
REPLACED = re.compile(r"^(.*?)\s*(\S+)\s*->\s*(\S+)$")


@dataclass(frozen=True)
class SeedConfig:
    site_url: str
    email: str
    atlassian_token: str
    workspace: str
    bitbucket_token: str
    project_key: str
    project_name: str
    space_key: str
    space_name: str
    repo_slug: str


def read_config(environ: dict[str, str]) -> SeedConfig:
    missing = [name for name in REQUIRED if not environ.get(name)]
    if missing:
        raise SystemExit(
            "seed.py needs these environment variables: "
            + ", ".join(missing)
            + ". See the README, section on the development site."
        )
    return SeedConfig(
        site_url=environ["SEED_SITE_URL"].rstrip("/"),
        email=environ["SEED_EMAIL"],
        atlassian_token=environ["SEED_ATLASSIAN_TOKEN"],
        workspace=environ["SEED_BITBUCKET_WORKSPACE"],
        bitbucket_token=environ["SEED_BITBUCKET_TOKEN"],
        project_key=environ.get("SEED_PROJECT_KEY", "LEDG"),
        project_name=environ.get("SEED_PROJECT_NAME", "Ledgerly"),
        space_key=environ.get("SEED_SPACE_KEY", "LEDG"),
        space_name=environ.get("SEED_SPACE_NAME", "Ledgerly"),
        repo_slug=environ.get("SEED_BITBUCKET_REPO", "ledgerly"),
    )


def _basic(email: str, token: str) -> str:
    return "Basic " + base64.b64encode(f"{email}:{token}".encode()).decode()


class SiteHttp:
    def __init__(self, authorization: str) -> None:
        self.headers = {"authorization": authorization, "accept": "application/json"}

    async def call(
        self,
        method: str,
        url: str,
        params: dict[str, Any] | None = None,
        body: Any = None,
        allow: tuple[int, ...] = (),
    ) -> Any:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.request(
                method, url, headers=self.headers, params=params, json=body
            )
        if response.status_code in allow:
            return None
        if response.status_code >= 400:
            raise SystemExit(
                f"{method} {httpx.URL(url).path} answered {response.status_code}: "
                f"{response.text[:300]}"
            )
        return response.json() if response.content else None


class SiteJira(JiraClient):
    def __init__(self, site_url: str, http: SiteHttp) -> None:
        self.base = f"{site_url}/rest/api/3"
        self.token = ""
        self.http = http

    async def _call(
        self, method: str, path: str, params: dict[str, Any] | None = None, body: Any = None
    ) -> Any:
        return await self.http.call(method, f"{self.base}{path}", params, body)


class SiteConfluence(ConfluenceClient):
    def __init__(self, site_url: str, http: SiteHttp) -> None:
        self.base = f"{site_url}/wiki/api/v2"
        self.token = ""
        self.http = http

    async def _call(
        self, method: str, path: str, params: dict[str, Any] | None = None, body: Any = None
    ) -> Any:
        return await self.http.call(method, f"{self.base}{path}", params, body)


@dataclass
class SeedRun:
    params: dict[str, Any]
    tenant_id: None = None

    async def report(self, phase: str | None = None, progress: int | None = None) -> None:
        return None


async def ensure_project(config: SeedConfig, http: SiteHttp) -> None:
    base = f"{config.site_url}/rest/api/3"
    if await http.call("GET", f"{base}/project/{config.project_key}", allow=(404,)):
        print(f"Jira project {config.project_key} already exists: using it.")
        return
    me = await http.call("GET", f"{base}/myself")
    await http.call(
        "POST",
        f"{base}/project",
        body={
            "key": config.project_key,
            "name": config.project_name,
            "projectTypeKey": "software",
            "projectTemplateKey": PROJECT_TEMPLATE,
            "leadAccountId": me["accountId"],
        },
    )
    print(f"Created the Jira project {config.project_key}.")


async def ensure_space(config: SeedConfig, http: SiteHttp) -> None:
    base = f"{config.site_url}/wiki/rest/api/space"
    if await http.call("GET", f"{base}/{config.space_key}", allow=(404,)):
        print(f"Confluence space {config.space_key} already exists: using it.")
        return
    await http.call("POST", base, body={"key": config.space_key, "name": config.space_name})
    print(f"Created the Confluence space {config.space_key}.")


def with_demo_date(text: str, at: Any) -> str:
    moment = (
        at if isinstance(at, datetime) else datetime.fromisoformat(str(at).replace("Z", "+00:00"))
    )
    iso = moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return f"{text.rstrip()}\n\ndemo_date: {iso}"


def _pair(path: str, subject: str, value: str) -> str:
    if not subject:
        return value
    separator = "==" if path.endswith(".txt") else ": "
    return f"{subject}{separator}{value}"


@dataclass
class RepositoryFiles:
    files: dict[str, list[str]] = field(default_factory=dict)

    def apply(self, entry: str, counter: int) -> str:
        path, _, change = entry.partition(":")
        path, change = path.strip(), change.strip()
        if "." not in path.rsplit("/", 1)[-1]:
            name = re.sub(r"[^a-z0-9]+", "_", change.lstrip("+- ").lower()).strip("_")
            path = f"{path}/{counter:04d}_{name or 'change'}.sql"
            self.files[path] = [f"-- {change.lstrip('+ ')}"]
            return path
        lines = self.files.setdefault(path, [])
        replaced = REPLACED.match(change)
        if replaced and "," not in change:
            subject, old, new = replaced.groups()
            for index, line in enumerate(lines):
                if old in line and (not subject or subject.split()[0] in line):
                    lines[index] = line.replace(old, new)
                    return path
            lines.append(_pair(path, subject, new))
            return path
        for part in (piece.strip() for piece in change.split(",")):
            found = ADDED_OR_REMOVED.match(part)
            if not found:
                lines.append(part)
            elif found.group(1) == "+":
                lines.append(found.group(2))
            elif found.group(2) in lines:
                lines.remove(found.group(2))
        return path

    def initial_lines(self, pull_requests: list[dict[str, Any]]) -> dict[str, list[str]]:
        needed: dict[str, list[str]] = {}
        present: dict[str, set[str]] = {}
        for pr in pull_requests:
            for entry in pr.get("diffs") or []:
                path, _, change = entry.partition(":")
                path = path.strip()
                for part in (piece.strip() for piece in change.split(",")):
                    found = ADDED_OR_REMOVED.match(part)
                    if not found:
                        replaced = REPLACED.match(change.strip())
                        if replaced and "," not in change:
                            subject, old, _ = replaced.groups()
                            line = _pair(path, subject, old)
                            if line not in present.setdefault(path, set()):
                                needed.setdefault(path, []).append(line)
                                present[path].add(line)
                        continue
                    seen = present.setdefault(path, set())
                    if found.group(1) == "+":
                        seen.add(found.group(2))
                    elif found.group(2) not in seen:
                        needed.setdefault(path, []).append(found.group(2))
                        seen.add(found.group(2))
        return needed

    def text(self, path: str) -> str:
        return "\n".join(self.files.get(path, [])) + "\n"


class Bitbucket:
    def __init__(self, config: SeedConfig) -> None:
        self.base = f"{BITBUCKET_API}/repositories/{config.workspace}/{config.repo_slug}"
        self.url = f"https://bitbucket.org/{config.workspace}/{config.repo_slug}"
        self.headers = {"authorization": _basic(config.email, config.bitbucket_token)}

    async def _request(self, method: str, path: str, **options: Any) -> Any:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            response = await client.request(
                method, f"{self.base}{path}", headers=self.headers, **options
            )
        if response.status_code >= 400:
            raise SystemExit(
                f"Bitbucket {method} {path or '/'} answered {response.status_code}: "
                f"{response.text[:300]}"
            )
        return response.json() if response.content else None

    async def create(self) -> None:
        async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
            existing = await client.get(self.base, headers=self.headers)
        if existing.status_code == 200:
            raise SystemExit(
                f"The repository {self.url} already exists. Delete it or set SEED_BITBUCKET_REPO."
            )
        await self._request(
            "POST", "", json={"scm": "git", "is_private": True, "mainbranch": {"name": MAIN_BRANCH}}
        )

    async def commit(self, branch: str, message: str, files: dict[str, str]) -> None:
        data = {"message": message, "branch": branch, **files}
        await self._request("POST", "/src", data=data)

    async def open_pull_request(self, title: str, description: str, branch: str) -> str:
        created = await self._request(
            "POST",
            "/pullrequests",
            json={
                "title": title,
                "description": description,
                "source": {"branch": {"name": branch}},
                "destination": {"branch": {"name": MAIN_BRANCH}},
                "close_source_branch": True,
            },
        )
        return str(created["id"])

    async def comment(self, pr_id: str, text: str) -> None:
        await self._request(
            "POST", f"/pullrequests/{pr_id}/comments", json={"content": {"raw": text}}
        )

    async def merge(self, pr_id: str, message: str) -> None:
        await self._request(
            "POST",
            f"/pullrequests/{pr_id}/merge",
            json={"merge_strategy": "merge_commit", "message": message},
        )


def branch_name(title: str, index: int) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-").lower()
    keys = re.findall(r"\b[A-Z][A-Z0-9]+-\d+\b", title)
    prefix = f"{keys[0]}-" if keys else ""
    return f"feature/{prefix}{index:02d}-{slug[:40]}".rstrip("-")


async def seed_repository(
    scenario: dict[str, Any], keys: dict[str, str], bitbucket: Bitbucket
) -> int:
    readme = scenario["spec"]["readme"]
    pull_requests = sorted(scenario["pull_requests"], key=lambda pr: str(pr["created_at"]))
    repository = RepositoryFiles()
    initial = repository.initial_lines(pull_requests)
    repository.files = {path: list(lines) for path, lines in initial.items()}
    await bitbucket.create()
    first_files = {readme["path"]: fill(readme["body"], keys)}
    first_files |= {path: repository.text(path) for path in repository.files}
    await bitbucket.commit(
        MAIN_BRANCH, with_demo_date("Initial commit", readme["date"]), first_files
    )
    counter = 0
    for index, pr in enumerate(pull_requests, start=1):
        title = fill(pr["title"], keys)
        branch = branch_name(title, index)
        commits = pr.get("commits") or []
        for position, commit in enumerate(commits):
            message = with_demo_date(fill(commit["message"], keys), commit["at"])
            if position < len(commits) - 1:
                note = f"notes/{pr['id'].lower()}.txt"
                repository.files.setdefault(note, []).append(fill(commit["message"], keys))
                await bitbucket.commit(branch, message, {note: repository.text(note)})
                continue
            changed: list[str] = []
            for entry in pr.get("diffs") or []:
                counter += 1
                changed.append(repository.apply(entry, counter))
            if not changed:
                note = f"notes/{pr['id'].lower()}.txt"
                repository.files.setdefault(note, []).append(fill(commit["message"], keys))
                changed.append(note)
            await bitbucket.commit(
                branch, message, {path: repository.text(path) for path in dict.fromkeys(changed)}
            )
        pr_id = await bitbucket.open_pull_request(
            title, with_demo_date(fill(pr.get("description") or "", keys), pr["created_at"]), branch
        )
        for comment in pr.get("comments") or []:
            await bitbucket.comment(
                pr_id, with_demo_date(fill(comment["body"], keys), comment["at"])
            )
        if pr.get("state") == "merged":
            last_at = commits[-1]["at"] if commits else pr["created_at"]
            await bitbucket.merge(pr_id, with_demo_date(f"Merge: {title}", last_at))
    return len(pull_requests)


async def seed(config: SeedConfig) -> None:
    http = SiteHttp(_basic(config.email, config.atlassian_token))
    await ensure_project(config, http)
    await ensure_space(config, http)
    run = SeedRun(
        params={"jira_project_key": config.project_key, "confluence_space_key": config.space_key}
    )
    loader = DemoLoader(
        cast(JobRun, run), SiteJira(config.site_url, http), SiteConfluence(config.site_url, http)
    )
    await loader.create_issues()
    print(f"Created {len(loader.keys)} issues in {config.project_key}.")
    await loader.create_pages(config.site_url)
    print(f"Created the spec page and {len(loader.pages)} linked pages in {config.space_key}.")
    bitbucket = Bitbucket(config)
    count = await seed_repository(loader.scenario, loader.keys, bitbucket)
    print(f"Created {bitbucket.url} with {count} pull requests.")
    for warning in loader.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(
        "Next: open Helmuth from the Jira project, choose 'Link a Bitbucket repository', "
        f"paste {bitbucket.url} and a repository access token with read access."
    )


def main() -> None:
    config = read_config(dict(os.environ))
    asyncio.run(seed(config))


if __name__ == "__main__":
    main()
