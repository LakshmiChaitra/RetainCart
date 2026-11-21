import pytest
from types import SimpleNamespace
from app.services import margin_engine
from app.services.margin_engine import calculate_item_margin


def test_unconfigured_effectiveness_applies_no_uplift_or_incentive():
    result = calculate_item_margin(100, 40, 0.6, is_high_risk=True,
                                   nudge_success_rate=0, nudge_incentive_inr=50)
    assert result['protected_expected_margin'] == result['net_expected_margin']
    assert result['net_margin_lift'] == 0


def test_configured_projection_accounts_for_effectiveness_cost_and_quantity(monkeypatch):
    monkeypatch.setattr(margin_engine, 'settings', SimpleNamespace(
        REVERSE_SHIPPING_FEE=250, RESTOCKING_REFURBISHMENT_LOSS=250,
        NUDGE_SUCCESS_RATE=0, NUDGE_INCENTIVE=0,
    ))
    single = calculate_item_margin(100, 40, 0.6, quantity=1, is_high_risk=True,
                                   nudge_success_rate=0.2, nudge_incentive_inr=10)
    double = calculate_item_margin(100, 40, 0.6, quantity=2, is_high_risk=True,
                                   nudge_success_rate=0.2, nudge_incentive_inr=10)
    # 0.6 * (100 + 500 - 40) economic loss * 20% effectiveness - 10 incentive.
    assert single['net_margin_lift'] == 57.2
    assert double['net_margin_lift'] == 114.4
    assert double['protected_expected_margin'] == single['protected_expected_margin'] * 2


def test_invalid_effectiveness_rejected():
    with pytest.raises(ValueError):
        calculate_item_margin(100, 40, 0.6, is_high_risk=True, nudge_success_rate=1.1)


def test_return_state_refunds_sale_and_recovers_inventory(monkeypatch):
    monkeypatch.setattr(margin_engine, 'settings', SimpleNamespace(
        REVERSE_SHIPPING_FEE=140, RESTOCKING_REFURBISHMENT_LOSS=80,
        OUTBOUND_FULFILMENT_FEE=50, INVENTORY_RECOVERY_RATE=.8,
        NUDGE_SUCCESS_RATE=0, NUDGE_INCENTIVE=0))
    assert calculate_item_margin(1000, 400, 0)['net_expected_margin'] == 550
    assert calculate_item_margin(1000, 400, 1)['net_expected_margin'] == -350
    assert calculate_item_margin(1000, 400, .5)['net_expected_margin'] == 100
