import json
import time
import urllib.request
from dataclasses import dataclass
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

APP_UUID = "11111111-2222-3333-4444-555555555555"
APP_ARI = f"ari:cloud:ecosystem::app/{APP_UUID}"
ISSUER = "forge/invocation-token"
JWKS_URL = "https://forge.cdn.prod.atlassian-dev.net/.well-known/jwks.json"
KID = "test-key-1"


@dataclass
class FitKeys:
    private_key: Any
    other_private_key: Any
    jwks: dict

    def make_token(
        self,
        *,
        iss: str = ISSUER,
        aud: str = APP_ARI,
        exp_delta: int = 300,
        signer: Any = None,
        kid: str = KID,
        claims: dict | None = None,
    ) -> str:
        now = int(time.time())
        payload: dict = {
            "iss": iss,
            "aud": aud,
            "iat": now,
            "nbf": now,
            "exp": now + exp_delta,
            "app": {
                "installationId": "ari:cloud:ecosystem::installation/abc",
                "apiBaseUrl": "https://api.atlassian.com/ex/jira/cloud-id-1",
                "id": APP_ARI,
                "environment": {"id": "env-1", "type": "DEVELOPMENT"},
            },
            "context": {"cloudId": "cloud-id-1"},
            "principal": "account-1",
        }
        if claims:
            payload.update(claims)
        return jwt.encode(
            payload,
            signer or self.private_key,
            algorithm="RS256",
            headers={"kid": kid},
        )


@pytest.fixture(scope="session")
def _fit_keys() -> FitKeys:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    jwk.update({"kid": KID, "alg": "RS256", "use": "sig"})
    return FitKeys(private_key, other, {"keys": [jwk]})


class _FakeUrlResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self, *args: Any, **kwargs: Any) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeUrlResponse":
        return self

    def __exit__(self, *args: Any) -> None:
        return None


@pytest.fixture
def fit_keys(_fit_keys: FitKeys, monkeypatch: pytest.MonkeyPatch) -> FitKeys:
    body = json.dumps(_fit_keys.jwks).encode()

    def fake_get(self: Any, url: Any, *args: Any, **kwargs: Any) -> Any:
        assert str(url) == JWKS_URL
        return httpx.Response(200, json=_fit_keys.jwks, request=httpx.Request("GET", str(url)))

    async def fake_aget(self: Any, url: Any, *args: Any, **kwargs: Any) -> Any:
        return fake_get(self, url)

    def fake_urlopen(req: Any, *args: Any, **kwargs: Any) -> _FakeUrlResponse:
        url = req if isinstance(req, str) else req.full_url
        assert url == JWKS_URL
        return _FakeUrlResponse(body)

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    monkeypatch.setattr(httpx.AsyncClient, "get", fake_aget)
    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("FORGE_APP_ID", APP_ARI)
    return _fit_keys
