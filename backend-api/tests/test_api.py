
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.models import SKUFitProfile
from app.config import settings


@pytest.fixture(scope="module")
def client():
    # Runs FastAPI startup and loads the ML model
    with TestClient(app) as test_client:
        yield test_client


def get_test_sku():
    db = SessionLocal()
    try:
        sku = (
            db.query(SKUFitProfile)
            .filter(SKUFitProfile.sku_id == "SKU_1001")
            .first()
        )

        assert sku is not None, "SKU_1001 is missing from PostgreSQL"

        return {
            "sku_id": sku.sku_id,
            "price": float(sku.price),
            "unit_cost": float(sku.unit_cost),
        }
    finally:
        db.close()


def test_root_endpoint(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == (
        "RetainCart Backend API is running"
    )


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["model_loaded"] is True


def test_invalid_cart_request(client):
    response = client.post(
        "/api/v1/evaluate-cart",
        json={
            "session_id": "test_session",
            "user_id": "test_user",
            "user_hist_return_rate": 1.5,
            "items": [
                {
                    "sku_id": "SKU_1001",
                    "size": "M",
                    "quantity": 1,
                }
            ],
        },
    )

    assert response.status_code == 422


def test_bracketed_cart_evaluation(client):
    response = client.post(
        "/api/v1/evaluate-cart",
        json={
            "session_id": "test_bracketed_cart",
            "user_id": "test_user",
            "user_hist_return_rate": 0.42,
            "items": [
                {
                    "sku_id": "SKU_1001",
                    "size": "M",
                    "quantity": 1,
                },
                {
                    "sku_id": "SKU_1001",
                    "size": "L",
                    "quantity": 1,
                },
            ],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["session_id"] == "test_bracketed_cart"
    assert result["cart_summary"]["total_items"] == 2
    assert result["cart_summary"]["bracketing_detected"] is True
    assert len(result["item_evaluations"]) == 2

    for item in result["item_evaluations"]:
        assert item["sku_id"] == "SKU_1001"
        assert item["is_bracketed_item"] == 1
        assert 0 <= item["return_probability"] <= 1
        assert isinstance(item["is_high_risk"], bool)
        assert len(item["top_drivers"]) > 0


def test_single_item_cart_evaluation(client):
    response = client.post(
        "/api/v1/evaluate-cart",
        json={
            "session_id": "test_single_cart",
            "user_id": "test_user",
            "user_hist_return_rate": 0.20,
            "items": [
                {
                    "sku_id": "SKU_1001",
                    "size": "M",
                    "quantity": 1,
                }
            ],
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["cart_summary"]["total_items"] == 1
    assert result["cart_summary"]["bracketing_detected"] is False
    assert result["item_evaluations"][0]["is_bracketed_item"] == 0


def test_inr_margin_calculation(client):
    sku = get_test_sku()

    response = client.post(
        "/api/v1/evaluate-cart",
        json={
            "session_id": "test_inr_margin",
            "user_id": "test_user",
            "user_hist_return_rate": 0.42,
            "items": [
                {
                    "sku_id": sku["sku_id"],
                    "size": "M",
                    "quantity": 1,
                },
                {
                    "sku_id": sku["sku_id"],
                    "size": "L",
                    "quantity": 1,
                },
            ],
        },
    )

    assert response.status_code == 200

    result = response.json()
    summary = result["cart_summary"]

    # INR return cost configured in backend
    return_cost = (
        settings.REVERSE_SHIPPING_FEE
        + settings.RESTOCKING_REFURBISHMENT_LOSS
    )

    assert return_cost > 0

    # Independently calculate expected margin
    gross_margin = (
        sku["price"] - sku["unit_cost"] - settings.OUTBOUND_FULFILMENT_FEE
    ) * 2

    expected_return_loss = sum(
        item["return_probability"] * (sku["price"] + return_cost - sku["unit_cost"] * settings.INVENTORY_RECOVERY_RATE)
        for item in result["item_evaluations"]
    )

    expected_net_margin = round(
        gross_margin - expected_return_loss, 2
    )

    assert summary["baseline_expected_margin"] == pytest.approx(
        expected_net_margin, abs=0.02
    )

    # Until INR intervention economics are configured,
    # protected margin remains equal to baseline.
    assert summary["protected_expected_margin"] == pytest.approx(
        summary["baseline_expected_margin"], abs=0.01
    )

    assert summary["net_margin_lift"] == pytest.approx(
        0.0, abs=0.01
    )
