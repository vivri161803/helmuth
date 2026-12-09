import asyncio
import json
import logging
import time
from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
import jwt
from fastapi import APIRouter, Header, Request

from helmuth.api.errors import ApiError
from helmuth.auth.fit import InvalidFit, verify_fit

router = APIRouter(prefix="/probe")
log = logging.getLogger("uvicorn.error")

REPORT_ACCOUNTS_URL = "https://api.atlassian.com/app/report-accounts/"


async def _verified_claims(authorization: str | None) -> dict[str, Any]:
    try:
        await verify_fit(authorization)
    except InvalidFit as error:
        raise ApiError(401, "invalid_fit", "Invalid Forge invocation token") from error
    assert authorization is not None
    claims: dict[str, Any] = jwt.decode(
        authorization.split(" ", 1)[1], options={"verify_signature": False}
    )
    return claims


def _shape(claims: dict[str, Any]) -> dict[str, Any]:
    app = claims.get("app") or {}
    installation = app.get("installation") or {}
    return {
        "app_keys": sorted(app.keys()),
        "apiBaseUrl": app.get("apiBaseUrl"),
        "installation_id": installation.get("id") or app.get("installationId"),
        "contexts": [
            {"name": c.get("name"), "apiBaseUrl": c.get("apiBaseUrl")}
            for c in installation.get("contexts") or []
        ],
        "context_keys": sorted((claims.get("context") or {}).keys()),
        "siteUrl": (claims.get("context") or {}).get("siteUrl"),
        "extension": (claims.get("context") or {}).get("extension"),
        "has_principal": bool(claims.get("principal")),
    }


def _confluence_base(claims: dict[str, Any]) -> str | None:
    app = claims.get("app") or {}
    for context in (app.get("installation") or {}).get("contexts") or []:
        base = context.get("apiBaseUrl") or ""
        if "/confluence/" in base:
            return str(base)
    cloud_id = (claims.get("context") or {}).get("cloudId")
    return f"https://api.atlassian.com/ex/confluence/{cloud_id}" if cloud_id else None


def _brief(response: httpx.Response) -> dict[str, Any]:
    text = response.text[:300]
    return {"status": response.status_code, "body": text}


async def _confluence_round_trip(client: httpx.AsyncClient, base: str) -> dict[str, Any]:
    out: dict[str, Any] = {"base": base}
    spaces = await client.get(f"{base}/wiki/api/v2/spaces", params={"limit": 5})
    out["list_spaces"] = spaces.status_code
    if spaces.status_code != 200 or not spaces.json().get("results"):
        out["list_spaces_body"] = spaces.text[:300]
        return out
    space = spaces.json()["results"][0]
    out["space_key"] = space.get("key")
    created = await client.post(
        f"{base}/wiki/api/v2/pages",
        json={
            "spaceId": space["id"],
            "status": "current",
            "title": f"Helmuth probe {int(time.time())}",
            "body": {"representation": "storage", "value": "<p>Helmuth day-1 probe.</p>"},
        },
    )
    out["create_page"] = _brief(created)
    if created.status_code not in (200, 201):
        return out
    page_id = created.json()["id"]
    read = await client.get(
        f"{base}/wiki/api/v2/pages/{page_id}", params={"body-format": "storage"}
    )
    out["read_page"] = read.status_code
    prop = await client.post(
        f"{base}/wiki/api/v2/pages/{page_id}/properties",
        json={"key": "helmuth.demo_date", "value": {"date": "2026-10-01T09:00:00Z"}},
    )
    out["set_property"] = _brief(prop)
    props = await client.get(f"{base}/wiki/api/v2/pages/{page_id}/properties")
    out["get_properties"] = props.status_code
    version = read.json().get("version", {}).get("number", 1) if read.status_code == 200 else 1
    updated = await client.put(
        f"{base}/wiki/api/v2/pages/{page_id}",
        json={
            "id": page_id,
            "status": "current",
            "title": created.json()["title"],
            "body": {"representation": "storage", "value": "<p>Helmuth day-1 probe v2.</p>"},
            "version": {"number": version + 1},
        },
    )
    out["update_page"] = _brief(updated)
    trashed = await client.delete(f"{base}/wiki/api/v2/pages/{page_id}")
    out["delete_page"] = trashed.status_code
    purged = await client.delete(f"{base}/wiki/api/v2/pages/{page_id}", params={"purge": "true"})
    out["purge_page"] = purged.status_code
    return out


async def _report_accounts(token: str | None, account_id: str | None) -> dict[str, Any]:
    if not token or not account_id:
        return {"skipped": "missing token or account"}
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            REPORT_ACCOUNTS_URL,
            headers={"Authorization": f"Bearer {token}"},
            json={
                "accounts": [{"accountId": account_id, "updatedAt": datetime.now(UTC).isoformat()}]
            },
        )
    return _brief(response)


@router.post("/run")
async def run(
    authorization: Annotated[str | None, Header()] = None,
    x_forge_oauth_system: Annotated[str | None, Header()] = None,
    x_forge_oauth_user: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    claims = await _verified_claims(authorization)
    result: dict[str, Any] = {
        "fit": _shape(claims),
        "system_token": bool(x_forge_oauth_system),
        "user_token": bool(x_forge_oauth_user),
    }
    base = _confluence_base(claims)
    if base and x_forge_oauth_system:
        headers = {"Authorization": f"Bearer {x_forge_oauth_system}", "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=30, headers=headers) as client:
            result["confluence_system"] = await _confluence_round_trip(client, base)
    principal = claims.get("principal")
    result["report_accounts_system"] = await _report_accounts(x_forge_oauth_system, principal)
    result["report_accounts_user"] = await _report_accounts(x_forge_oauth_user, principal)
    log.info("PROBE run %s", json.dumps(result))
    return result


@router.get("/sleep")
async def sleep(
    seconds: float, authorization: Annotated[str | None, Header()] = None
) -> dict[str, float]:
    await _verified_claims(authorization)
    await asyncio.sleep(min(seconds, 60))
    log.info("PROBE sleep %s done", seconds)
    return {"slept": seconds}


@router.post("/log")
async def client_log(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict[str, bool]:
    await _verified_claims(authorization)
    log.info("PROBE client %s", json.dumps(await request.json())[:4000])
    return {"ok": True}


uninstall_router = APIRouter()


@uninstall_router.post("/forge/uninstalled")
async def pre_uninstall(
    request: Request, authorization: Annotated[str | None, Header()] = None
) -> dict[str, bool]:
    body = (await request.body())[:2000].decode(errors="replace")
    try:
        claims = await _verified_claims(authorization)
        log.info("PROBE preUninstall fit=%s body=%s", json.dumps(_shape(claims)), body)
    except ApiError:
        log.info("PROBE preUninstall fit=invalid body=%s", body)
        raise
    return {"ok": True}
