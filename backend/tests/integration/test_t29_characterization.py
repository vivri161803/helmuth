import datetime as dt
from typing import Any


def _board(client: Any, headers_a: dict[str, str], board_body: Any) -> None:
    response = client.post("/api/setup/board", json=board_body(), headers=headers_a)
    assert response.status_code in (200, 201), response.text


def _spend(pg: Any, usd: str) -> None:
    tenant = pg.rows("SELECT id FROM tenants")[0]["id"]
    today = dt.datetime.now(dt.UTC).date()
    pg.rows(
        "INSERT INTO spend (tenant_id, day, usd) VALUES (:t, :d, CAST(:u AS numeric)) "
        "RETURNING tenant_id",
        t=tenant,
        d=today,
        u=usd,
    )
    pg.rows(
        "INSERT INTO spend_global (day, usd) VALUES (:d, CAST(:u AS numeric)) RETURNING day",
        d=today,
        u=usd,
    )


def _budget_flag(client: Any, headers_a: dict[str, str]) -> bool:
    response = client.get("/api/board", params={"projectKey": "HELM"}, headers=headers_a)
    assert response.status_code == 200, response.text
    return bool(response.json()["board"]["budget_exceeded"])


def test_caratterizzazione_la_board_segnala_il_tetto_del_sito_raggiunto(
    client, headers_a, board_body, pg, monkeypatch
):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "1")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "100")
    _board(client, headers_a, board_body)
    assert _budget_flag(client, headers_a) is False

    _spend(pg, "1")

    assert _budget_flag(client, headers_a) is True


def test_caratterizzazione_la_board_segnala_il_tetto_globale_raggiunto(
    client, headers_a, board_body, pg, monkeypatch
):
    monkeypatch.setenv("TENANT_DAILY_BUDGET_USD", "100")
    monkeypatch.setenv("GLOBAL_DAILY_BUDGET_USD", "1")
    _board(client, headers_a, board_body)

    _spend(pg, "1")

    assert _budget_flag(client, headers_a) is True
