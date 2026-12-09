import re
from dataclasses import dataclass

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
