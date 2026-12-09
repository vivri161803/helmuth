from fastapi.testclient import TestClient


def test_T0_A2_health_con_fit_valido_risponde_fit_valid(fit_keys):
    from helmuth.main import app

    token = fit_keys.make_token()
    response = TestClient(app).get("/health", headers={"authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "fit": "valid"}


def test_T0_A2_health_con_fit_non_valido_risponde_401_invalid_fit(fit_keys):
    from helmuth.main import app

    token = fit_keys.make_token(signer=fit_keys.other_private_key)
    response = TestClient(app).get("/health", headers={"authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json() == {
        "error": "invalid_fit",
        "message": "Invalid Forge invocation token",
        "detail": None,
    }
