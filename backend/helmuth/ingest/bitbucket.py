import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx

API_BASE = "https://api.bitbucket.org/2.0"
VERIFY_TIMEOUT_SECONDS = 5.0
VERIFY_ATTEMPTS = 2
REPOSITORY_URL = re.compile(
    r"^https://bitbucket\.org/(?P<workspace>[A-Za-z0-9_.-]+)/(?P<slug>[A-Za-z0-9_.-]+?)"
    r"(?:\.git)?(?:/.*)?$"
)


class InvalidRepositoryUrl(Exception):
    pass


class RepositoryAccessDenied(Exception):
    pass


class BitbucketUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Repository:
    workspace: str
    slug: str
    name: str


def parse_repository_url(url: str) -> tuple[str, str]:
    match = REPOSITORY_URL.match(url.strip())
    if not match:
        raise InvalidRepositoryUrl(url)
    return match["workspace"], match["slug"]


async def fetch_repository(repository_url: str, token: str) -> Repository:
    workspace, slug = parse_repository_url(repository_url)
    headers = {"authorization": f"Bearer {token}", "accept": "application/json"}
    url = f"{API_BASE}/repositories/{workspace}/{slug}"
    response: httpx.Response | None = None
    async with httpx.AsyncClient(timeout=VERIFY_TIMEOUT_SECONDS) as client:
        for _ in range(VERIFY_ATTEMPTS):
            try:
                response = await client.get(url, headers=headers)
            except httpx.TransportError:
                response = None
                continue
            if response.status_code < 500:
                break
    if response is None or response.status_code >= 500:
        raise BitbucketUnavailable(workspace)
    if response.status_code in (401, 403, 404):
        raise RepositoryAccessDenied(workspace)
    if response.status_code != 200:
        raise BitbucketUnavailable(workspace)
    body = response.json()
    return Repository(
        workspace=(body.get("workspace") or {}).get("slug") or workspace,
        slug=body.get("slug") or slug,
        name=body.get("name") or slug,
    )


DOWNLOAD_TIMEOUT_SECONDS = 30.0
DOWNLOAD_ATTEMPTS = 3
MAX_SPEC_FILES = 50
MAX_SPEC_FILE_BYTES = 200_000
SPEC_FILE_SUFFIXES = (".md", ".markdown", ".txt", ".rst")
README_NAMES = {"readme", "readme.md", "readme.markdown", "readme.txt", "readme.rst"}
SPEC_DIRECTORY = "docs"


class RepositoryFileMissing(Exception):
    pass


@dataclass(frozen=True)
class RepositoryHead:
    commit: str
    date: datetime | None


@dataclass(frozen=True)
class RepositoryFile:
    path: str
    text: str


def _headers(token: str) -> dict[str, str]:
    return {"authorization": f"Bearer {token}"}


async def _get(client: httpx.AsyncClient, url: str, token: str, **params: Any) -> httpx.Response:
    last_error: Exception | None = None
    for _ in range(DOWNLOAD_ATTEMPTS):
        try:
            response = await client.get(url, headers=_headers(token), params=params or None)
        except httpx.TransportError as error:
            last_error = error
            continue
        if response.status_code in (401, 403):
            raise RepositoryAccessDenied(url)
        if response.status_code >= 500 or response.status_code == 429:
            last_error = BitbucketUnavailable(str(response.status_code))
            continue
        return response
    raise BitbucketUnavailable(str(last_error))


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=DOWNLOAD_TIMEOUT_SECONDS, follow_redirects=True)


async def repository_head(workspace: str, slug: str, token: str) -> RepositoryHead:
    base = f"{API_BASE}/repositories/{workspace}/{slug}"
    async with _client() as client:
        repository = await _get(client, base, token)
        branch = ((repository.json() or {}).get("mainbranch") or {}).get("name")
        if not branch:
            return RepositoryHead(commit="HEAD", date=None)
        ref = await _get(client, f"{base}/refs/branches/{branch}", token)
        target = (ref.json() or {}).get("target") or {} if ref.status_code == 200 else {}
    commit = target.get("hash") or branch
    date = target.get("date")
    return RepositoryHead(
        commit=commit, date=datetime.fromisoformat(date.replace("Z", "+00:00")) if date else None
    )


def _is_spec_file(path: str) -> bool:
    lowered = path.lower()
    return lowered.endswith(SPEC_FILE_SUFFIXES)


async def _list_directory(
    client: httpx.AsyncClient, base: str, commit: str, path: str, token: str
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    url: str | None = f"{base}/src/{commit}/{path}"
    while url:
        response = await _get(client, url, token)
        if response.status_code != 200:
            return entries
        body = response.json() or {}
        entries.extend(body.get("values") or [])
        url = body.get("next")
    return entries


async def spec_file_paths(workspace: str, slug: str, commit: str, token: str) -> list[str]:
    base = f"{API_BASE}/repositories/{workspace}/{slug}"
    found: list[str] = []
    async with _client() as client:
        for entry in await _list_directory(client, base, commit, "", token):
            path = str(entry.get("path") or "")
            if entry.get("type") == "commit_file" and path.lower() in README_NAMES:
                found.append(path)
        pending = [SPEC_DIRECTORY]
        while pending and len(found) < MAX_SPEC_FILES:
            directory = pending.pop(0)
            for entry in await _list_directory(client, base, commit, directory, token):
                path = str(entry.get("path") or "")
                if entry.get("type") == "commit_directory":
                    pending.append(path)
                elif entry.get("type") == "commit_file" and _is_spec_file(path):
                    found.append(path)
    return found[:MAX_SPEC_FILES]


async def read_file(workspace: str, slug: str, commit: str, path: str, token: str) -> str:
    url = f"{API_BASE}/repositories/{workspace}/{slug}/src/{commit}/{path.lstrip('/')}"
    async with _client() as client:
        response = await _get(client, url, token)
    if response.status_code == 404:
        raise RepositoryFileMissing(path)
    if response.status_code != 200:
        raise BitbucketUnavailable(str(response.status_code))
    return response.content[:MAX_SPEC_FILE_BYTES].decode("utf-8", errors="replace")
