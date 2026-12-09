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
    pass


def cloud_id_from_api_base_url(api_base_url: str) -> str:
    return api_base_url.rstrip("/").rsplit("/", 1)[-1]


def confluence_base_url(cloud_id: str) -> str:
    return f"{ATLASSIAN_API}/ex/confluence/{cloud_id}"


def _wait_seconds(response: httpx.Response | None, attempt: int) -> float:
    if response is not None:
        retry_after = response.headers.get("retry-after")
        if retry_after and retry_after.isdigit():
            return float(retry_after)
    return BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)]


async def get_json(url: str, token: str, params: dict[str, Any] | None = None) -> Any:
    headers = {"authorization": f"Bearer {token}", "accept": "application/json"}
    async with httpx.AsyncClient(timeout=DOWNLOAD_TIMEOUT_SECONDS) as client:
        for attempt in range(ATTEMPTS):
            response: httpx.Response | None = None
            try:
                response = await client.get(url, headers=headers, params=params)
            except httpx.TransportError:
                response = None
            if response is not None and response.status_code == 401:
                raise AtlassianTokenRejected(url)
            if response is not None and response.status_code < 400:
                return response.json()
            retryable = (
                response is None or response.status_code == 429 or (response.status_code >= 500)
            )
            if not retryable or attempt == ATTEMPTS - 1:
                status = response.status_code if response is not None else "no response"
                raise AtlassianError(f"{status} from Atlassian")
            await asyncio.sleep(_wait_seconds(response, attempt))
    raise AtlassianError("no response from Atlassian")
