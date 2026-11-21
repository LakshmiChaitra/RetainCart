from pathlib import Path
import time
import joblib
import numpy as np
import pandas as pd
import shap

ROOT_DIR = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = ROOT_DIR / "shared" / "artifacts"
CHECKPOINT_PATH = ARTIFACT_DIR / "xgb_trained_checkpoint.joblib"
BUNDLE_PATH = ARTIFACT_DIR / "model_bundle.joblib"
TRAIN_DATA_PATH = ROOT_DIR / "data-pipeline" / "processed_training_data.parquet"
HOLDOUT_DATA_PATH = ROOT_DIR / "data-pipeline" / "holdout_5000_carts.parquet"

# Human-readable labels for frontend SHAP horizontal bar charts & shopper nudges
FEATURE_DISPLAY_NAMES = {
    "is_bracketed_item": "Multi-Size Cart Bracketing",
    "user_hist_return_rate": "Shopper Historical Return Rate",
    "sku_sizing_skew": "SKU Directional Sizing Skew",
    "abs_sizing_skew": "SKU Sizing Extremity (Small/Large)",
    "review_fit_variance": "Customer Fit Review Inconsistency",
    "price_to_category_ratio": "Premium Price vs. Category Avg",
    "skew_x_variance": "Skew × Review Variance Risk",
    "bracket_x_hist_return": "Bracketing × Repeat Returner",
}

MAX_NUDGE_RATE = 0.25  # UX guardrail: never spam more than 25% of cart items


def build_features(df: pd.DataFrame, raw_features: list[str], engineered_features: list[str]) -> pd.DataFrame:
    """Identical feature builder used at training and FastAPI inference time."""
    X = df[raw_features].copy()
    X["abs_sizing_skew"] = X["sku_sizing_skew"].abs()
    X["skew_x_variance"] = X["abs_sizing_skew"] * X["review_fit_variance"]
    X["bracket_x_hist_return"] = X["is_bracketed_item"] * X["user_hist_return_rate"]
    return X[engineered_features]


def select_ux_constrained_threshold(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    prices: np.ndarray,
    costs: np.ndarray,
    economics: dict,
    max_nudge_rate: float = MAX_NUDGE_RATE,
) -> tuple[float, dict]:
    """Select threshold t* maximizing net retained margin while respecting UX nudge-rate cap."""
    gross_margin = np.maximum(prices - costs, 0.0)
    return_loss = economics["reverse_logistics_cost"] + gross_margin
    nudge_cost = economics["nudge_incentive_cost"]
    success_rate = economics["nudge_success_rate"]

    best_t = 0.35
    best_net_gain = -np.inf
    best_stats = {}

    for t in np.linspace(0.15, 0.85, 141):
        nudge_mask = y_prob >= t
        nudge_rate = float(np.mean(nudge_mask))
        if nudge_rate > max_nudge_rate or nudge_rate == 0.0:
            continue

        saved_returns = (y_true == 1) & nudge_mask
        gross_savings = float(np.sum(saved_returns * return_loss * success_rate))
        spend = float(np.sum(nudge_mask) * nudge_cost)
        net_gain = gross_savings - spend

        if net_gain > best_net_gain:
            best_net_gain = net_gain
            best_t = float(round(t, 4))
            best_stats = {
                "optimal_threshold": best_t,
                "nudge_rate": nudge_rate,
                "net_margin_gain": net_gain,
            }

    return best_t, best_stats


class RetainCartPredictor:
    """Self-contained inference + TreeSHAP wrapper ready for FastAPI lifespan loading."""

    def __init__(self, bundle: dict):
        self.calibrated_model = bundle["calibrated_model"]
        self.tree_model = bundle["tree_model"]
        self.raw_features = bundle["raw_features"]
        self.engineered_features = bundle["engineered_features"]
        self.threshold = bundle["optimal_threshold"]
        self.economics = bundle["economics"]
        self.explainer = shap.TreeExplainer(self.tree_model)

    def predict_and_explain(self, items_df: pd.DataFrame, top_k: int = 3) -> list[dict]:
        X = build_features(items_df, self.raw_features, self.engineered_features)
        probs = self.calibrated_model.predict_proba(X)[:, 1]
        shap_vals = self.explainer.shap_values(X)

        results = []
        for idx in range(len(X)):
            prob = float(probs[idx])
            row_shap = shap_vals[idx]

            # Rank features by absolute SHAP contribution (log-odds impact)
            ranked_indices = np.argsort(np.abs(row_shap))[::-1][:top_k]
            top_drivers = [
                {
                    "feature": self.engineered_features[f_idx],
                    "label": FEATURE_DISPLAY_NAMES.get(
                        self.engineered_features[f_idx], self.engineered_features[f_idx]
                    ),
                    "shap_value": round(float(row_shap[f_idx]), 4),
                    "feature_value": round(float(X.iloc[idx, f_idx]), 4),
                    "direction": "increases_risk" if row_shap[f_idx] > 0 else "decreases_risk",
                }
                for f_idx in ranked_indices
            ]

            results.append(
                {
                    "return_probability": round(prob, 4),
                    "is_high_risk": bool(prob >= self.threshold),
                    "threshold_used": self.threshold,
                    "top_drivers": top_drivers,
                }
            )
        return results


def main():
    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(f"Run train_xgboost.py first to generate {CHECKPOINT_PATH}")

    checkpoint = joblib.load(CHECKPOINT_PATH)
    train_df = pd.read_parquet(TRAIN_DATA_PATH)
    holdout_df = pd.read_parquet(HOLDOUT_DATA_PATH)

    # 1. Re-compute UX-constrained threshold on training set (max 25% nudge rate)
    X_train = build_features(
        train_df, checkpoint["raw_features"], checkpoint["engineered_features"]
    )
    train_probs = checkpoint["calibrated_model"].predict_proba(X_train)[:, 1]
    t_star, train_thresh_stats = select_ux_constrained_threshold(
        y_true=train_df["is_returned"].values,
        y_prob=train_probs,
        prices=train_df["price"].values,
        costs=train_df["unit_cost"].values,
        economics=checkpoint["economics"],
        max_nudge_rate=MAX_NUDGE_RATE,
    )

    # 2. Assemble & serialize final production bundle for Member 3 (FastAPI)
    final_bundle = {
        "calibrated_model": checkpoint["calibrated_model"],
        "tree_model": checkpoint["tree_model"],
        "raw_features": checkpoint["raw_features"],
        "engineered_features": checkpoint["engineered_features"],
        "feature_display_names": FEATURE_DISPLAY_NAMES,
        "optimal_threshold": t_star,
        "max_nudge_rate_cap": MAX_NUDGE_RATE,
        "economics": checkpoint["economics"],
        "training_metrics": checkpoint["metrics"],
    }
    joblib.dump(final_bundle, BUNDLE_PATH)
    print(f"Exported production model bundle to: {BUNDLE_PATH}")
    print(f"UX-Constrained Optimal Threshold t* : {t_star:.4f} (nudge rate: {train_thresh_stats['nudge_rate']:.1%})\n")

    # 3. Benchmark latency & run 5,000-cart Holdout A/B Margin Simulation
    predictor = RetainCartPredictor(final_bundle)

    # Measure single-cart (3-item) inference + TreeSHAP latency
    sample_cart = holdout_df.head(3)
    t0 = time.perf_counter()
    sample_out = predictor.predict_and_explain(sample_cart)
    latency_ms = (time.perf_counter() - t0) * 1000
    print(f"Single 3-item cart inference + TreeSHAP latency: {latency_ms:.2f} ms (target < 85 ms)\n")

    # Full 5,000-cart holdout evaluation
    X_holdout = build_features(
        holdout_df, checkpoint["raw_features"], checkpoint["engineered_features"]
    )
    holdout_probs = checkpoint["calibrated_model"].predict_proba(X_holdout)[:, 1]
    y_holdout = holdout_df["is_returned"].astype(int).values
    prices = holdout_df["price"].values
    costs = holdout_df["unit_cost"].values
    gross_margin = np.maximum(prices - costs, 0.0)
    return_loss = checkpoint["economics"]["reverse_logistics_cost"] + gross_margin

    baseline_return_loss = float(np.sum((y_holdout == 1) * return_loss))
    baseline_net_margin = float(np.sum(gross_margin) - baseline_return_loss)

    nudge_mask = holdout_probs >= t_star
    saved_returns = (y_holdout == 1) & nudge_mask
    prevented_loss = float(
        np.sum(saved_returns * return_loss * checkpoint["economics"]["nudge_success_rate"])
    )
    nudge_spend = float(np.sum(nudge_mask) * checkpoint["economics"]["nudge_incentive_cost"])
    net_retained_gain = prevented_loss - nudge_spend
    protected_net_margin = baseline_net_margin + net_retained_gain

    print("=== 5,000-Cart Holdout A/B Margin Simulation ===")
    print(f"Total Holdout Line-Items     : {len(holdout_df):,} across {holdout_df['session_id'].nunique():,} carts")
    print(f"Items Flagged & Nudged       : {int(np.sum(nudge_mask)):,} ({np.mean(nudge_mask):.1%})")
    print(f"Baseline Return Loss (No ML) : ${baseline_return_loss:,.2f}")
    print(f"Prevented Return Losses      : ${prevented_loss:,.2f}")
    print(f"Checkout Nudge Spend         : -${nudge_spend:,.2f}")
    print(f"Net Margin Retained (Gain)   : +${net_retained_gain:,.2f} (+{(net_retained_gain / baseline_net_margin):.2%} lift)")
    print(f"Total Net Margin (Protected) : ${protected_net_margin:,.2f} vs ${baseline_net_margin:,.2f} baseline\n")

    print("=== Sample Item Explanation Output (Item 0) ===")
    print(sample_out[0])


if __name__ == "__main__":
    main()