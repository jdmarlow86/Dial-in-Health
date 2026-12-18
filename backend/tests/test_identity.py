from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_patient_identity_rejects_missing_bearer_token():
    response = client.get("/identity/patient")
    assert response.status_code == 401


def test_workforce_identity_rejects_missing_bearer_token():
    response = client.get("/identity/workforce")
    assert response.status_code == 401


def test_patient_identity_does_not_accept_unconfigured_provider():
    response = client.get("/identity/patient", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 503


def test_workforce_identity_does_not_accept_unconfigured_provider():
    response = client.get("/identity/workforce", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 503
