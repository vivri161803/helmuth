from fastapi.testclient import TestClient


def test_T0_A2_health_risponde_200():
    from helmuth.main import app

    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200


def test_T0_A2_health_non_richiede_fit():
    from helmuth.main import app

    client = TestClient(app)
    response = client.get("/health", headers={})
    assert response.status_code == 200
    assert "authorization" not in response.request.headers
