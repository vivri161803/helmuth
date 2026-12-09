from .conftest import KAFKA_STATEMENT


def _confirmed_kafka(baseline, pg):
    baseline.run()
    response = baseline.client.post(
        "/api/baseline/review", json={"items": [], "confirm": True}, headers=baseline.headers
    )
    assert response.status_code == 200, response.text
    return pg.rows(
        "SELECT id, tenant_id, board_id FROM decisions WHERE statement = :s", s=KAFKA_STATEMENT
    )[0]


def _insert_preview(pg, decision, kind, status):
    pg.rows(
        "INSERT INTO realign_previews "
        "(tenant_id, board_id, decision_id, kind, body, suggested, status) "
        "VALUES (:t, :b, :d, :k, CAST(:body AS jsonb), true, :s) RETURNING id",
        t=decision["tenant_id"],
        b=decision["board_id"],
        d=decision["id"],
        k=kind,
        body='{"reason": "kept"}',
        s=status,
    )


def test_T4_cronologia_porta_le_anteprime_in_attesa_della_decisione(baseline, pg):
    decision = _confirmed_kafka(baseline, pg)
    _insert_preview(pg, decision, "accept", "pending")
    _insert_preview(pg, decision, "open_ticket", "executed")
    response = baseline.client.get(
        f"/api/decisions/{decision['id']}/history", headers=baseline.headers
    )
    assert response.status_code == 200, response.text
    pending = response.json()["pending"]
    assert [item["kind"] for item in pending] == ["accept"]
    assert pending[0]["status"] == "pending"
    assert pending[0]["body"] == {"reason": "kept"}
