import time
from dataclasses import dataclass, field
from typing import Any

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm

from helmuth.config import get_settings

JWKS_URL = "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json"
ISSUER = "forge/invocation-token"
JWKS_CACHE_SECONDS = 3600
APP_ARI_PREFIX = "ari:cloud:ecosystem::app/"


class InvalidFit(Exception):
    pass


@dataclass(frozen=True)
class InvocationContext:
    installation_id: str
    cloud_id: str | None
    site_url: str | None
    api_base_url: str
    app_ari: str
    app_uuid: str
    environment_id: str | None
    environment_type: str | None
    account_id: str | None
    system_token: str | None = field(default=None, repr=False)
    user_token: str | None = field(default=None, repr=False)


@dataclass
class _JwksCache:
    keys: dict[str, Any] = field(default_factory=dict)
    fetched_at: float = 0.0


_cache = _JwksCache()


async def _fetch_jwks() -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(JWKS_URL)
    response.raise_for_status()
    keys: dict[str, Any] = {}
    for jwk in response.json().get("keys", []):
        kid = jwk.get("kid")
        if kid:
            keys[kid] = RSAAlgorithm.from_jwk(jwk)
    return keys


async def _signing_key(kid: str) -> Any:
    expired = time.monotonic() - _cache.fetched_at > JWKS_CACHE_SECONDS
    if expired or kid not in _cache.keys:
        _cache.keys = await _fetch_jwks()
        _cache.fetched_at = time.monotonic()
    key = _cache.keys.get(kid)
    if key is None:
        raise InvalidFit("unknown signing key")
    return key


def _bearer(authorization: str | None) -> str:
    if not authorization:
        raise InvalidFit("missing authorization header")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise InvalidFit("malformed authorization header")
    return token.strip()


def app_uuid_from_ari(app_ari: str) -> str:
    return app_ari.removeprefix(APP_ARI_PREFIX)


async def verify_fit(
    authorization: str | None,
    system_token: str | None = None,
    user_token: str | None = None,
) -> InvocationContext:
    token = _bearer(authorization)
    audience = get_settings().forge_app_id
    if not audience:
        raise InvalidFit("FORGE_APP_ID is not configured")
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        if not kid:
            raise InvalidFit("missing key id")
        claims = jwt.decode(
            token,
            await _signing_key(kid),
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=audience,
            options={"require": ["exp", "iss", "aud"]},
        )
    except jwt.PyJWTError as error:
        raise InvalidFit(str(error)) from error
    except httpx.HTTPError as error:
        raise InvalidFit("signing keys unavailable") from error
    app = claims.get("app") or {}
    environment = app.get("environment") or {}
    context = claims.get("context") or {}
    installation_id = app.get("installationId")
    api_base_url = app.get("apiBaseUrl")
    if not installation_id or not api_base_url:
        raise InvalidFit("missing installation claims")
    app_ari = app.get("id") or audience
    return InvocationContext(
        installation_id=installation_id,
        cloud_id=context.get("cloudId"),
        site_url=context.get("siteUrl"),
        api_base_url=api_base_url,
        app_ari=app_ari,
        app_uuid=app_uuid_from_ari(app_ari),
        environment_id=environment.get("id"),
        environment_type=environment.get("type"),
        account_id=claims.get("principal"),
        system_token=system_token,
        user_token=user_token,
    )
