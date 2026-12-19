import datetime as dt
import uuid
from typing import Any


def _get(client: Any, headers: dict[str, str]) -> dict[str, Any]:
    response = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def _board(client: Any, headers_a: dict[str, str], board_body: Any) -> None:
    response = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert response.status_code in (200, 201), response.text


def _tenant_a(pg: Any) -> Any:
    return pg.rows("SELECT id FROM tenants")[0]["id"]


def _spend(pg: Any, tenant: Any, usd: str, *, global_too: bool = True) -> None:
    today = dt.datetime.now(dt.UTC).date()
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) VALUES (:t, :d, CAST(:u AS numeric)) "
        "RETURNING tenant_id",
        t=tenant,
        d=today,
        u=usd,
    )
    if global_too:
        pg.rows(
            "INSERT INTO spend_global (day, usd) VALUES (:d, CAST(:u AS numeric)) "
            "ON CONFLICT (day) DO UPDATE SET usd = spend_global.usd + CAST(:u AS numeric) "
            "RETURNING day",
            d=today,
            u=usd,
        )


def test_T29_A1_without_board_response_has_limits_and_reset(client, headers_a):
    budget = _get(client, headers_a)["budget"]
    assert float(budget["tenant_limit_usd"]) == 0.5
    assert float(budget["global_limit_usd"]) == 2.0
    assert budget["exhausted"] is None


def test_T29_A1_with_active_board_response_has_limits(client, headers_a, board_body):
    _board(client, headers_a, board_body)
    budget = _get(client, headers_a)["budget"]
    assert float(budget["tenant_limit_usd"]) == 0.5
    assert float(budget["global_limit_usd"]) == 2.0


def test_T29_A1_reset_is_next_utc_midnight(client, headers_a):
    budget = _get(client, headers_a)["budget"]
    resets = dt.datetime.fromisoformat(budget["resets_at"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.UTC)
    tomorrow = dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time(), tzinfo=dt.UTC)
    assert resets == tomorrow


def test_T29_A2_response_has_todays_spend_of_own_site(
    client, headers_a, board_body, pg
):
    _board(client, headers_a, board_body)
    assert float(_get(client, headers_a)["budget"]["tenant_spent_usd"]) == 0
    _spend(pg, _tenant_a(pg), "0.12")
    assert float(_get(client, headers_a)["budget"]["tenant_spent_usd"]) == 0.12


def test_T29_A2_other_sites_spend_does_not_appear(client, headers_a, board_body, pg):
    _board(client, headers_a, board_body)
    mine = _tenant_a(pg)
    other = pg.rows(
        "INSERT INTO tenants (installation_id, api_base_url) "
        "VALUES (:i, 'https://api.atlassian.com/ex/jira/cloud-y') RETURNING id",
        i=f"install-{uuid.uuid4()}",
    )[0]["id"]
    _spend(pg, mine, "0.12")
    _spend(pg, other, "0.33")

    response = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_a)
    budget = response.json()["budget"]

    assert float(budget["tenant_spent_usd"]) == 0.12
    assert "0.33" not in response.text
    assert "0.45" not in response.text
    assert not [key for key in budget if "global" in key and "limit" not in key]


def test_T29_A3_site_limit_reached_is_reported(client, headers_a, board_body, pg, monkeypatch):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "1")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "100")
    _board(client, headers_a, board_body)
    _spend(pg, _tenant_a(pg), "1")
    assert _get(client, headers_a)["budget"]["exhausted"] == "tenant"


def test_T29_A3_global_limit_reached_is_reported(client, headers_a, board_body, pg, monkeypatch):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "100")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "1")
    _board(client, headers_a, board_body)
    _spend(pg, _tenant_a(pg), "1")
    assert _get(client, headers_a)["budget"]["exhausted"] == "global"


def test_T29_A3_global_limit_reached_by_other_sites_reported_without_amounts(
    client, headers_a, board_body, pg, monkeypatch
):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "100")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "1")
    _board(client, headers_a, board_body)
    today = dt.datetime.now(dt.UTC).date()
    pg.rows(
        "INSERT INTO spend_global (day, usd) VALUES (:d, CAST('1.00' AS numeric)) RETURNING day",
        d=today,
    )
    body = _get(client, headers_a)
    assert body["budget"]["exhausted"] == "global"
    assert float(body["budget"]["tenant_spent_usd"]) == 0


def test_T29_A3_without_board_limit_reached_is_reported(client, headers_a, pg, monkeypatch):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "100")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "1")
    _get(client, headers_a)
    today = dt.datetime.now(dt.UTC).date()
    pg.rows(
        "INSERT INTO spend_global (day, usd) VALUES (:d, CAST('1.00' AS numeric)) RETURNING day",
        d=today,
    )
    assert _get(client, headers_a)["budget"]["exhausted"] == "global"


def test_T29_A4_values_changed_in_config_appear_without_deploy(
    client, headers_a, board_body, monkeypatch
):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "0.75")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "3")
    _board(client, headers_a, board_body)
    budget = _get(client, headers_a)["budget"]
    assert float(budget["tenant_limit_usd"]) == 0.75
    assert float(budget["global_limit_usd"]) == 3.0
