import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote

import httpx

from helmuth.ingest.payload_links import split_demo_date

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


async def file_changed_at(
    workspace: str, slug: str, commit: str, path: str, token: str
) -> datetime | None:
    url = f"{API_BASE}/repositories/{workspace}/{slug}/filehistory/{commit}/{path.lstrip('/')}"
    try:
        async with _client() as client:
            response = await _get(
                client,
                url,
                token,
                pagelen=1,
                fields="values.commit.date,values.commit.message",
            )
    except (RepositoryAccessDenied, BitbucketUnavailable):
        return None
    if response.status_code != 200:
        return None
    values = (response.json() or {}).get("values") or []
    last = (values[0] or {}).get("commit") or {} if values else {}
    _, stamp = split_demo_date(last.get("message"))
    date = stamp or last.get("date")
    return datetime.fromisoformat(str(date).replace("Z", "+00:00")) if date else None


PR_STATES = ("OPEN", "MERGED", "DECLINED", "SUPERSEDED")
PAGE_LENGTH = 50


async def _pages(
    client: httpx.AsyncClient, url: str, token: str, params: Any = None
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    next_url: str | None = url
    first = True
    while next_url:
        response = await _get_with_params(client, next_url, token, params if first else None)
        first = False
        if response.status_code == 404:
            return items
        if response.status_code != 200:
            raise BitbucketUnavailable(str(response.status_code))
        body = response.json() or {}
        items.extend(body.get("values") or [])
        next_url = body.get("next")
    return items


async def _get_with_params(
    client: httpx.AsyncClient, url: str, token: str, params: Any
) -> httpx.Response:
    last_error: Exception | None = None
    for _ in range(DOWNLOAD_ATTEMPTS):
        try:
            response = await client.get(url, headers=_headers(token), params=params)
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


class RepositoryActivity:
    def __init__(self, workspace: str, slug: str, token: str) -> None:
        self.base = f"{API_BASE}/repositories/{workspace}/{slug}"
        self.token = token

    async def pull_requests(self, since_iso: str) -> list[dict[str, Any]]:
        params = [("state", state) for state in PR_STATES] + [
            ("q", f'updated_on > "{since_iso}"'),
            ("sort", "updated_on"),
            ("pagelen", str(PAGE_LENGTH)),
        ]
        async with _client() as client:
            return await _pages(client, f"{self.base}/pullrequests", self.token, params)

    async def uuid(self) -> str | None:
        async with _client() as client:
            response = await _get(client, self.base, self.token)
        if response.status_code != 200:
            return None
        value = (response.json() or {}).get("uuid")
        return str(value) if value else None

    async def pull_request_comments(self, pr_id: str) -> list[dict[str, Any]]:
        async with _client() as client:
            return await _pages(
                client,
                f"{self.base}/pullrequests/{pr_id}/comments",
                self.token,
                {"pagelen": PAGE_LENGTH},
            )

    async def commits_since(self, since: datetime) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        async with _client() as client:
            next_url: str | None = f"{self.base}/commits"
            params: Any = {"pagelen": PAGE_LENGTH}
            while next_url:
                response = await _get_with_params(client, next_url, self.token, params)
                params = None
                if response.status_code != 200:
                    return found
                body = response.json() or {}
                for commit in body.get("values") or []:
                    date = commit.get("date")
                    moment = datetime.fromisoformat(date.replace("Z", "+00:00")) if date else None
                    if moment is not None and moment < since:
                        return found
                    found.append(commit)
                next_url = body.get("next")
        return found

    async def changed_paths(self, commit_hash: str) -> list[str]:
        async with _client() as client:
            values = await _pages(
                client, f"{self.base}/diffstat/{commit_hash}", self.token, {"pagelen": PAGE_LENGTH}
            )
        paths: list[str] = []
        for value in values:
            for side in ("new", "old"):
                path = (value.get(side) or {}).get("path")
                if path and path not in paths:
                    paths.append(path)
                    break
        return paths

    async def file_diff(self, commit_hash: str, path: str) -> str:
        async with _client() as client:
            response = await _get_with_params(
                client, f"{self.base}/diff/{commit_hash}", self.token, {"path": path}
            )
        if response.status_code != 200:
            return ""
        return response.text


@dataclass(frozen=True)
class RepositoryPath:
    path: str
    folder: bool


class UnsafePath(ValueError):
    pass


UNSAFE_SEGMENTS = {".", ".."}
UNSAFE_CHARACTERS = re.compile(r"[?#\\\x00-\x1f\x7f]")


def safe_path(path: str) -> str:
    segments = [segment for segment in path.strip("/").split("/") if segment]
    for segment in segments:
        if segment in UNSAFE_SEGMENTS or UNSAFE_CHARACTERS.search(segment):
            raise UnsafePath(path)
    return "/".join(quote(segment, safe="") for segment in segments)


SEARCH_DEPTH = 20
SEARCH_PAGE = 100
DIRECTORY = "commit_directory"


def _repository_paths(values: list[dict[str, Any]]) -> list[RepositoryPath]:
    return [
        RepositoryPath(path=str(entry["path"]).strip("/"), folder=entry.get("type") == DIRECTORY)
        for entry in values
        if entry.get("path")
    ]


async def search_paths(
    workspace: str, slug: str, commit: str, text: str, token: str, limit: int
) -> list[RepositoryPath]:
    url = f"{API_BASE}/repositories/{workspace}/{slug}/src/{safe_path(commit)}/"
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    params = {"q": f'path ~ "{escaped}"', "max_depth": SEARCH_DEPTH, "pagelen": SEARCH_PAGE}
    async with _client() as client:
        response = await _get_with_params(client, url, token, params)
    if response.status_code == 404:
        return []
    if response.status_code != 200:
        raise BitbucketUnavailable(str(response.status_code))
    try:
        values = (response.json() or {}).get("values") or []
    except ValueError as error:
        raise BitbucketUnavailable("invalid answer") from error
    found = _repository_paths(values)
    lowered = text.lower()
    return [entry for entry in found if lowered in entry.path.lower()][:limit]


async def list_paths(
    workspace: str, slug: str, commit: str, path: str, token: str, limit: int
) -> list[RepositoryPath]:
    folder = safe_path(path)
    url = f"{API_BASE}/repositories/{workspace}/{slug}/src/{safe_path(commit)}/{folder}"
    if folder:
        url += "/"
    async with _client() as client:
        response = await _get_with_params(client, url, token, {"pagelen": SEARCH_PAGE})
    if response.status_code == 404:
        return []
    if response.status_code != 200:
        raise BitbucketUnavailable(str(response.status_code))
    try:
        values = (response.json() or {}).get("values") or []
    except ValueError as error:
        raise BitbucketUnavailable("invalid answer") from error
    entries = _repository_paths(values)
    entries.sort(key=lambda entry: (not entry.folder, entry.path.lower()))
    return entries[:limit]


async def path_is_folder(workspace: str, slug: str, ref: str, path: str, token: str) -> bool:
    url = f"{API_BASE}/repositories/{workspace}/{slug}/src/{safe_path(ref)}/{safe_path(path)}"
    async with _client() as client:
        response = await _get_with_params(client, url, token, {"format": "meta"})
    if response.status_code != 200:
        return False
    try:
        meta = response.json() or {}
    except ValueError:
        return False
    return meta.get("type") == DIRECTORY or "values" in meta
