from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "environment" in data
    assert "python_version" in data
    assert isinstance(data["raw_files_detected"], list)
    assert isinstance(data["model_files_detected"], list)


def test_cors_allows_vite_origin() -> None:
    response = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_estimate_scaffold_validation() -> None:
    payload = {
        "location": "Bhubaneswar",
        "tariff_category": "Domestic",
        "phase": "1-Phase",
        "sanctioned_load_kw": 3.0,
        "monthly_consumption_kwh": 280.0,
        "proposed_capacity_kw": 3.0,
    }
    response = client.post("/api/estimate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "scaffold"
    assert data["input"]["location"] == "Bhubaneswar"
