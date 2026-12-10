from typing import Any

import pytest

from ..replay import conftest as replay_conftest

fake_specs = replay_conftest.fake_specs
system_headers = replay_conftest.system_headers
repository = replay_conftest.repository
jira = replay_conftest.jira
models = replay_conftest.models
stack = replay_conftest.stack

SITE_URL = "https://site.example.net"


@pytest.fixture
def headers_a(fit_keys: Any) -> dict[str, str]:
    claims = {"context": {"cloudId": "cloud-id-1", "siteUrl": SITE_URL}}
    return {"authorization": f"Bearer {fit_keys.make_token(claims=claims)}"}
