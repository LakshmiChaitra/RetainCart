
from decimal import Decimal, ROUND_HALF_UP

from app.config import settings


def money(value):
    """Round a monetary value to two decimal places."""
    return Decimal(str(value)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


def get_risk_level(return_probability: float) -> str:
    """
    Classify return risk using configured thresholds.
    """

    if not 0.0 <= return_probability <= 1.0:
        raise ValueError(
            "Return probability must be between 0 and 1."
        )

    if return_probability >= settings.HIGH_RISK_THRESHOLD:
        return "HIGH"

    if return_probability >= settings.MEDIUM_RISK_THRESHOLD:
        return "MEDIUM"

    return "LOW"


def calculate_item_margin(
    price,
    unit_cost,
    return_probability,
    quantity=1
):
    """
    Calculate gross margin, expected return loss
    and expected net margin for a cart item.
    """

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if not 0.0 <= float(return_probability) <= 1.0:
        raise ValueError(
            "Return probability must be between 0 and 1."
        )

    price = Decimal(str(price))
    unit_cost = Decimal(str(unit_cost))
    probability = Decimal(str(return_probability))

    reverse_cost = (
        Decimal(str(settings.REVERSE_SHIPPING_FEE))
        + Decimal(str(settings.RESTOCKING_REFURBISHMENT_LOSS))
    )

    gross_margin = (
        price - unit_cost
    ) * quantity

    expected_return_loss = (
        probability * reverse_cost * quantity
    )

    net_expected_margin = (
        gross_margin - expected_return_loss
    )

    return {
        "gross_margin": float(money(gross_margin)),
        "expected_return_loss": float(
            money(expected_return_loss)
        ),
        "net_expected_margin": float(
            money(net_expected_margin)
        )
    }


def calculate_cart_margin(item_margins):
    """
    Aggregate individual item margins into cart totals.
    """

    total_gross_margin = sum(
        (Decimal(str(item["gross_margin"])) for item in item_margins),
        Decimal("0.00")
    )

    total_expected_return_loss = sum(
        (
            Decimal(str(item["expected_return_loss"]))
            for item in item_margins
        ),
        Decimal("0.00")
    )

    total_net_expected_margin = (
        total_gross_margin - total_expected_return_loss
    )

    return {
        "total_gross_margin": float(
            money(total_gross_margin)
        ),
        "expected_return_loss": float(
            money(total_expected_return_loss)
        ),
        "net_expected_margin": float(
            money(total_net_expected_margin)
        )
    }


def generate_intervention(
    product_name,
    fit_note,
    is_bracketed_item,
    risk_level
):
    """
    Select a customer-facing checkout intervention.

    These are rule-based messages, not model predictions.
    """

    fit_note = fit_note or "Please check the product size guide."

    if is_bracketed_item:
        return {
            "trigger": True,
            "type": "BRACKETING_AND_FIT_NUDGE",
            "message": (
                f"You selected multiple sizes of {product_name}. "
                f"{fit_note} Please review the fit guidance "
                "and keep the size that fits best."
            )
        }

    if risk_level == "HIGH":
        return {
            "trigger": True,
            "type": "FIT_GUIDANCE",
            "message": (
                f"Before checkout, review the fit guidance for "
                f"{product_name}. {fit_note}"
            )
        }

    return {
        "trigger": False,
        "type": "NONE",
        "message": ""
    }
