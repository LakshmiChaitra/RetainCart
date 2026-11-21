from collections import defaultdict
from contextlib import asynccontextmanager
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from pathlib import Path

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import SessionLocal, get_db, initialize_database, Base, engine
from app.auth import router as auth_router, bootstrap_accounts, get_optional_account, customer_history
from app.commerce import create_router, store_evaluation
from app.models import SKUFitProfile
from app.schemas import (
    CartEvaluationRequest,
    CartEvaluationResponse,
    CartSummary,
    ItemEvaluation,
    SHAPDriver,
)
from app.services.model_service import model_service
from app.services.margin_engine import calculate_item_margin

CATEGORY_MEDIANS: dict[str, float] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.AUTO_INIT_DATABASE:
        initialize_database()
    else:
        Base.metadata.create_all(bind=engine)
    with SessionLocal() as account_db:
        bootstrap_accounts(account_db)
    model_service.load_model()

    # Cache category median prices once at startup so /evaluate-cart avoids full-table scans
    db = SessionLocal()
    try:
        category_prices = defaultdict(list)
        for sku in db.query(SKUFitProfile).all():
            category_prices[sku.category].append(float(sku.price))
        CATEGORY_MEDIANS.update({
            cat: float(median(prices)) for cat, prices in category_prices.items()
        })
    finally:
        db.close()

    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="RetainCart Checkout Return-Risk and Margin Optimization API",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.ALLOWED_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Content-Type"],
)

def money(value):
    """Round monetary values to two decimal places."""
    return float(
        Decimal(str(value)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


@app.get("/")
def root():
    if settings.FRONTEND_DIST:
        return FileResponse(Path(settings.FRONTEND_DIST) / "index.html")
    return {
        "message": "RetainCart Backend API is running",
        "version": settings.APP_VERSION,
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "model_loaded": model_service.bundle is not None,
        "threshold": model_service.threshold,
    }


@app.post(
    "/api/v1/evaluate-cart",
    response_model=CartEvaluationResponse,
)
def evaluate_cart(
    request: CartEvaluationRequest,
    db: Session = Depends(get_db),
    account=Depends(get_optional_account),
):
    try:
        history_used = request.user_hist_return_rate
        history_source = "simulated"
        if request.history_source == "actual":
            if account is None or account.role != "customer":
                raise HTTPException(401, "A signed-in customer is required for account history.")
            history = customer_history(db, account.id)
            history_used = history["return_rate"] if history["return_rate"] is not None else settings.NEW_CUSTOMER_RETURN_PRIOR
            history_source = "recorded" if history["return_rate"] is not None else "new_customer_prior"
        requested_skus = {item.sku_id for item in request.items}

        sku_records = (
            db.query(SKUFitProfile)
            .filter(SKUFitProfile.sku_id.in_(requested_skus))
            .all()
        )
        sku_map = {sku.sku_id: sku for sku in sku_records}

        missing_skus = requested_skus - set(sku_map.keys())
        if missing_skus:
            raise HTTPException(
                status_code=404,
                detail=f"SKU records not found: {sorted(missing_skus)}",
            )

        sku_sizes = defaultdict(set)
        for item in request.items:
            sku_sizes[item.sku_id].add(item.size)

        model_inputs = []
        item_details = []

        for item in request.items:
            sku = sku_map[item.sku_id]
            category_median = CATEGORY_MEDIANS.get(sku.category, 0.0)

            if category_median <= 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid category median price for {sku.category}",
                )

            is_bracketed = int(len(sku_sizes[item.sku_id]) >= 2)

            model_inputs.append({
                "sku_sizing_skew": float(sku.sizing_skew),
                "review_fit_variance": float(sku.fit_variance),
                "is_bracketed_item": is_bracketed,
                "user_hist_return_rate": history_used,
                "price_to_category_ratio": float(sku.price) / category_median,
            })

            item_details.append({
                "sku_id": item.sku_id,
                "size": item.size,
                "quantity": item.quantity,
                "is_bracketed_item": is_bracketed,
                "price": float(sku.price),
                "unit_cost": float(sku.unit_cost),
            })

        predictions = model_service.predict_and_explain(
            model_inputs,
            top_k=3,
        )

        total_items = 0
        flagged_items = 0
        bracketing_detected = False

        baseline_margin = 0.0
        protected_margin = 0.0
        item_evaluations = []

        for details, prediction in zip(item_details, predictions):
            quantity = details["quantity"]
            probability = prediction["return_probability"]

            is_high_risk = prediction["is_high_risk"]
            margins = calculate_item_margin(
                price=details["price"], unit_cost=details["unit_cost"],
                return_probability=probability, quantity=quantity,
                is_high_risk=is_high_risk,
            )
            baseline_margin += margins["net_expected_margin"]
            protected_margin += margins["protected_expected_margin"]
            if is_high_risk:
                flagged_items += quantity

            if details["is_bracketed_item"]:
                bracketing_detected = True

            if is_high_risk and details["is_bracketed_item"]:
                recommended_nudge = "BRACKETING_AND_FIT_NUDGE"
            elif is_high_risk:
                recommended_nudge = "FIT_GUIDANCE"
            else:
                recommended_nudge = "NONE"

            drivers = [
                SHAPDriver(**driver)
                for driver in prediction["top_drivers"]
            ]

            item_evaluations.append(
                ItemEvaluation(
                    sku_id=details["sku_id"],
                    size=details["size"],
                    is_bracketed_item=details["is_bracketed_item"],
                    return_probability=probability,
                    is_high_risk=is_high_risk,
                    recommended_nudge=recommended_nudge,
                    top_drivers=drivers,
                )
            )

            total_items += quantity

        baseline_margin = money(baseline_margin)
        protected_margin = money(protected_margin)

        response = CartEvaluationResponse(
            history_used=history_used, history_source=history_source,
            session_id=request.session_id,
            threshold_used=model_service.threshold,
            cart_summary=CartSummary(
                outbound_fulfilment_fee=settings.OUTBOUND_FULFILMENT_FEE,
                return_handling_cost=settings.REVERSE_SHIPPING_FEE + settings.RESTOCKING_REFURBISHMENT_LOSS,
                inventory_recovery_rate=settings.INVENTORY_RECOVERY_RATE,
                intervention_estimate_enabled=settings.NUDGE_SUCCESS_RATE > 0,
                total_items=total_items,
                flagged_items=flagged_items,
                bracketing_detected=bracketing_detected,
                baseline_expected_margin=baseline_margin,
                protected_expected_margin=protected_margin,
                net_margin_lift=money(protected_margin - baseline_margin),
            ),
            item_evaluations=item_evaluations,
        )
        response.evaluation_id = store_evaluation(db, account, request, response.model_dump(), history_used, history_source)
        return response

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="Cart analysis is temporarily unavailable. You can still place your project order.",
        )

app.include_router(auth_router)
app.include_router(create_router(evaluate_cart))

# Mount last so API endpoints keep precedence over static files.
if settings.FRONTEND_DIST:
    app.mount("/", StaticFiles(directory=settings.FRONTEND_DIST, html=True), name="frontend")
