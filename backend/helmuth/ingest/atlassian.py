import asyncio
from typing import Any

import httpx

ATLASSIAN_API = "https://api.atlassian.com"
DOWNLOAD_TIMEOUT_SECONDS = 30.0
ATTEMPTS = 4
BACKOFF_SECONDS = (1.0, 4.0, 16.0)


class AtlassianTokenRejected(Exception):
    pass


class AtlassianError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def cloud_id_from_api_base_url(api_base_url: str) -> str:
    return api_base_url.rstrip("/").rsplit("/", 1)[-1]


def confluence_base_url(cloud_id: str) -> str:
    return f"{ATLASSIAN_API}/ex/confluence/{cloud_id}"


def jira_base_url(cloud_id: str) -> str:
    return f"{ATLASSIAN_API}/ex/jira/{cloud_id}"


def _wait_seconds(response: httpx.Response | None, attempt: int) -> float:
    if response is not None:
        retry_after = response.headers.get("retry-after")
        if retry_after and retry_after.isdigit():
            return float(retry_after)
    return BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]


async def request_json(
    method: str,
    url: str,
    token: str,
    params: dict[str, Any] | None = None,
    body: Any = None,
    attempts: int = ATTEMPTS,
) -> Any:
    headers = {"authorization": f"Bearer {token}", "accept": "application/json"}
    async with httpx.AsyncClient(timeout=DOWNLOAD_TIMEOUT_SECONDS) as client:
        for attempt in range(attempts):
            response: httpx.Response | None = None
            try:
                if body is None:
                    response = await client.request(method, url, headers=headers, params=params)
                else:
                    response = await client.request(
                        method, url, headers=headers, params=params, json=body
                    )
            except httpx.TransportError:
                response = None
            if response is not None and response.status_code == 401:
                raise AtlassianTokenRejected(url)
            if response is not None and response.status_code < 400:
                return response.json() if response.content else None
            retryable = (
                response is None or response.status_code == 429 or (response.status_code >= 500)
            )
            if not retryable or attempt == attempts - 1:
                status = response.status_code if response is not None else None
                raise AtlassianError(
                    f"{status or 'no response'} from Atlassian on {method} {httpx.URL(url).path}",
                    status,
                )
            await asyncio.sleep(_wait_seconds(response, attempt))
    raise AtlassianError("no response from Atlassian")


async def get_json(url: str, token: str, params: dict[str, Any] | None = None) -> Any:
    return await request_json("GET", url, token, params=params)
