from decimal import Decimal, ROUND_HALF_UP

from app.config import settings


def money(value):
    """Round monetary values to 2 decimal places."""
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP,
    )


def get_risk_level(return_probability, high_risk_threshold=None):
    """Classify return probability into LOW, MEDIUM, or HIGH using the calibrated model threshold."""
    if not 0 <= return_probability <= 1:
        raise ValueError("Return probability must be between 0 and 1.")

    high_thresh = (
        high_risk_threshold
        if high_risk_threshold is not None
        else settings.HIGH_RISK_THRESHOLD
    )
    medium_thresh = min(settings.MEDIUM_RISK_THRESHOLD, high_thresh * 0.65)

    if return_probability >= high_thresh:
        return "HIGH"
    if return_probability >= medium_thresh:
        return "MEDIUM"
    return "LOW"


def calculate_item_margin(
    price,
    unit_cost,
    return_probability,
    quantity=1,
    is_high_risk=False,
    nudge_success_rate=None,
    nudge_incentive_inr=None,
):
    """Calculate baseline and intervention-protected expected margin for a cart item."""
    if price < 0 or unit_cost < 0:
        raise ValueError("Price and unit cost cannot be negative.")
    if not 0 <= return_probability <= 1:
        raise ValueError("Return probability must be between 0 and 1.")
    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if nudge_success_rate is None:
        nudge_success_rate = settings.NUDGE_SUCCESS_RATE
    if nudge_incentive_inr is None:
        nudge_incentive_inr = settings.NUDGE_INCENTIVE
    if not 0 <= nudge_success_rate <= 1 or nudge_incentive_inr < 0:
        raise ValueError("Invalid intervention economics.")

    price_dec = Decimal(str(price))
    unit_cost_dec = Decimal(str(unit_cost))
    prob_dec = Decimal(str(return_probability))
    qty_dec = Decimal(str(quantity))

    reverse_cost = (
        Decimal(str(settings.REVERSE_SHIPPING_FEE))
        + Decimal(str(settings.RESTOCKING_REFURBISHMENT_LOSS))
    )

    # E = P - C - F - p(P + R - V). Inventory recovery is a stated assumption.
    outbound = Decimal(str(getattr(settings, "OUTBOUND_FULFILMENT_FEE", 0)))
    recovery = unit_cost_dec * Decimal(str(getattr(settings, "INVENTORY_RECOVERY_RATE", 1)))
    gross_margin = (price_dec - unit_cost_dec - outbound) * qty_dec
    expected_return_loss = prob_dec * (price_dec + reverse_cost - recovery) * qty_dec
    baseline_net_margin = gross_margin - expected_return_loss

    if is_high_risk and nudge_success_rate > 0:
        prevented_loss = expected_return_loss * Decimal(str(nudge_success_rate))
        nudge_cost = Decimal(str(nudge_incentive_inr)) * qty_dec
        protected_net_margin = baseline_net_margin + prevented_loss - nudge_cost
    else:
        protected_net_margin = baseline_net_margin

    return {
        "gross_margin": float(money(gross_margin)),
        "expected_return_loss": float(money(expected_return_loss)),
        "net_expected_margin": float(money(baseline_net_margin)),
        "protected_expected_margin": float(money(protected_net_margin)),
        "net_margin_lift": float(money(protected_net_margin - baseline_net_margin)),
    }


def calculate_cart_margin(item_margins):
    """Aggregate baseline and protected margin calculations across all cart items."""
    total_gross_margin = sum(
        (Decimal(str(item["gross_margin"])) for item in item_margins),
        Decimal("0.00"),
    )
    total_return_loss = sum(
        (Decimal(str(item["expected_return_loss"])) for item in item_margins),
        Decimal("0.00"),
    )
    baseline_expected_margin = sum(
        (Decimal(str(item["net_expected_margin"])) for item in item_margins),
        Decimal("0.00"),
    )
    protected_expected_margin = sum(
        (
            Decimal(str(item.get("protected_expected_margin", item["net_expected_margin"])))
            for item in item_margins
        ),
        Decimal("0.00"),
    )

    return {
        "total_gross_margin": float(money(total_gross_margin)),
        "expected_return_loss": float(money(total_return_loss)),
        "baseline_expected_margin": float(money(baseline_expected_margin)),
        "protected_expected_margin": float(money(protected_expected_margin)),
        "net_margin_lift": float(
            money(protected_expected_margin - baseline_expected_margin)
        ),
    }


def generate_intervention(
    product_name,
    fit_note,
    is_bracketed_item,
    risk_level,
):
    """Generate a customer intervention based on return risk."""
    if risk_level == "HIGH" and is_bracketed_item:
        return {
            "trigger": True,
            "type": "BRACKETING_AND_FIT_NUDGE",
            "message": (
                f"You have selected multiple sizes of {product_name}. "
                f"{fit_note or 'Check the available fit information.'} "
                "Consider keeping the best-fitting size."
            ),
        }

    if risk_level in ("HIGH", "MEDIUM"):
        return {
            "trigger": True,
            "type": "FIT_GUIDANCE",
            "message": (
                f"Before purchasing {product_name}, review the fit guidance. "
                f"{fit_note or 'Choose your size carefully.'}"
            ),
        }

    return {
        "trigger": False,
        "type": "NONE",
        "message": "No additional intervention is required.",
    }