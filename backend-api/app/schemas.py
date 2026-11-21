
from typing import List, Literal

from pydantic import BaseModel, ConfigDict, Field


class CartItemRequest(BaseModel):
    sku_id: str = Field(min_length=1, max_length=32)
    size: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, gt=0, le=99)


class CartEvaluationRequest(BaseModel):
    context: Literal["checkout", "integration_sandbox"] = "checkout"
    session_id: str = Field(min_length=1, max_length=128)
    user_id: str = Field(min_length=1, max_length=128)
    user_hist_return_rate: float = Field(ge=0.0, le=1.0)
    history_source: Literal["actual", "simulated"] = "simulated"
    items: List[CartItemRequest] = Field(min_length=1, max_length=100)


class SHAPDriver(BaseModel):
    feature: str
    label: str
    shap_value: float
    feature_value: float
    direction: Literal["increases_risk", "decreases_risk"]


class ItemEvaluation(BaseModel):
    sku_id: str
    size: str
    is_bracketed_item: int
    return_probability: float = Field(ge=0.0, le=1.0)
    is_high_risk: bool
    recommended_nudge: str
    top_drivers: List[SHAPDriver]


class CartSummary(BaseModel):
    outbound_fulfilment_fee: float = 0
    return_handling_cost: float = 220
    inventory_recovery_rate: float = 1
    intervention_estimate_enabled: bool = False
    total_items: int
    flagged_items: int
    bracketing_detected: bool
    baseline_expected_margin: float
    protected_expected_margin: float
    net_margin_lift: float


class CartEvaluationResponse(BaseModel):
    evaluation_id: str | None = None
    history_used: float | None = None
    history_source: str = "simulated"
    model_config = ConfigDict(from_attributes=True)

    session_id: str
    threshold_used: float
    cart_summary: CartSummary
    item_evaluations: List[ItemEvaluation]
