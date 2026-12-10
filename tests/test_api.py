import pytest
from fastapi.testclient import TestClient

from solar_sizing_estimator.api import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_cities():
    response = client.get("/cities")
    assert response.status_code == 200
    names = {c["name"] for c in response.json()}
    assert {"Lahore", "Karachi", "Bahawalpur"} <= names


def test_appliances():
    response = client.get("/appliances")
    assert response.status_code == 200
    assert any(a["key"] == "ceiling_fan" for a in response.json())


def test_appliance_load_endpoint():
    response = client.post("/appliance-load", json={"appliances": [
        {"appliance": "ceiling_fan", "quantity": 4},
        {"appliance": "fridge", "quantity": 1},
    ]})
    assert response.status_code == 200
    assert response.json()["monthly_units_kwh"] > 0


def test_estimate_endpoint():
    response = client.post("/estimate", json={
        "monthly_units_kwh": 600, "city": "Lahore", "backup_hours": 4,
        "roof_area_sqft": 800, "tariff_pkr": 60})
    assert response.status_code == 200
    body = response.json()
    assert body["panel_count"] > 0
    assert body["coverage_percent"] >= 90
    assert "roman_urdu" in body["explanation"]


def test_estimate_endpoint_appliances():
    response = client.post("/estimate", json={
        "city": "Multan",
        "appliances": [{"appliance": "ac_1_5_ton_inverter", "quantity": 2},
                       {"appliance": "ceiling_fan", "quantity": 4}]})
    assert response.status_code == 200
    assert response.json()["monthly_units_kwh"] > 0


def test_optimize_endpoint():
    response = client.post("/optimize", json={
        "monthly_units_kwh": 900, "city": "Bahawalpur", "roof_area_sqft": 1000,
        "budget_pkr": 1_500_000, "backup_hours": 4})
    assert response.status_code == 200
    body = response.json()
    assert body["feasible"] is True
    assert body["recommendation"]["total_cost_pkr"] <= 1_500_000
    assert body["configurations_evaluated"] > 0


def test_optimize_infeasible_still_200():
    response = client.post("/optimize", json={
        "monthly_units_kwh": 2000, "city": "Islamabad", "roof_area_sqft": 275})
    assert response.status_code == 200
    assert response.json()["feasible"] is False
    assert response.json()["reasons"]


@pytest.mark.parametrize("payload", [
    {"monthly_units_kwh": -5},
    {"monthly_units_kwh": 600, "city": "Nowhere"},
    {"city": "Lahore"},
    {"monthly_units_kwh": 600, "target_coverage": 3},
])
def test_estimate_validation_errors(payload):
    assert client.post("/estimate", json=payload).status_code == 422
