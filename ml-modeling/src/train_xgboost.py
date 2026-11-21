from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import mlflow
import mlflow.sklearn

from sklearn.model_selection import StratifiedKFold, RandomizedSearchCV, cross_val_predict
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import roc_auc_score, average_precision_score, f1_score, brier_score_loss
from xgboost import XGBClassifier

ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT_DIR / "data-pipeline" / "processed_training_data.parquet"
ARTIFACT_DIR = ROOT_DIR / "shared" / "artifacts"

RAW_FEATURES = [
    "sku_sizing_skew",
    "review_fit_variance",
    "is_bracketed_item",
    "user_hist_return_rate",
    "price_to_category_ratio",
]

ENGINEERED_FEATURES = RAW_FEATURES + [
    "abs_sizing_skew",
    "skew_x_variance",
    "bracket_x_hist_return",
]
TARGET_COL = "is_returned"

# Unit economics constants for cost-sensitive threshold optimization
REVERSE_LOGISTICS_COST = 12.0   # Shipping + inspection + restocking cost per return ($)
NUDGE_INCENTIVE_COST = 1.50     # Cost of checkout fit nudge / loyalty incentive ($)
NUDGE_SUCCESS_RATE = 0.35       # Fraction of true returns prevented when nudged


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Deterministic feature engineering shared identically between training & inference."""
    X = df[RAW_FEATURES].copy()
    X["abs_sizing_skew"] = X["sku_sizing_skew"].abs()
    X["skew_x_variance"] = X["abs_sizing_skew"] * X["review_fit_variance"]
    X["bracket_x_hist_return"] = X["is_bracketed_item"] * X["user_hist_return_rate"]
    return X[ENGINEERED_FEATURES]


def find_optimal_threshold(y_true: np.ndarray, y_prob: np.ndarray, prices: np.ndarray, costs: np.ndarray):
    """Sweep probability thresholds to maximize net retained margin ($)."""
    gross_margin = np.maximum(prices - costs, 0.0)
    return_loss_per_item = REVERSE_LOGISTICS_COST + gross_margin

    best_threshold = 0.50
    best_net_gain = -np.inf
    best_stats = {}

    for t in np.linspace(0.05, 0.85, 161):
        nudge_mask = y_prob >= t
        # Savings only occur on items that would actually be returned (y_true == 1) and get nudged
        saved_returns = (y_true == 1) & nudge_mask
        gross_savings = np.sum(saved_returns * return_loss_per_item * NUDGE_SUCCESS_RATE)
        intervention_spend = np.sum(nudge_mask) * NUDGE_INCENTIVE_COST
        net_gain = gross_savings - intervention_spend

        if net_gain > best_net_gain:
            best_net_gain = net_gain
            best_threshold = float(round(t, 4))
            best_stats = {
                "optimal_threshold": best_threshold,
                "net_margin_gain_train": float(net_gain),
                "nudge_rate": float(np.mean(nudge_mask)),
                "f1_at_optimal_t": float(f1_score(y_true, nudge_mask.astype(int))),
            }

    return best_threshold, best_stats


def main():
    df = pd.read_parquet(DATA_PATH)
    X = engineer_features(df)
    y = df[TARGET_COL].astype(int).values
    prices = df["price"].values
    costs = df["unit_cost"].values

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

    base_xgb = XGBClassifier(
        objective="binary:logistic",
        eval_metric="aucpr",
        random_state=42,
        n_jobs=-1,
    )

    param_dist = {
        "n_estimators": [150, 250, 350],
        "max_depth": [3, 4, 5, 6],
        "learning_rate": [0.03, 0.05, 0.08],
        "subsample": [0.8, 0.9, 1.0],
        "colsample_bytree": [0.8, 1.0],
        "min_child_weight": [3, 5, 10],
    }

    print("Running 5-Fold RandomizedSearchCV for XGBoost...")
    search = RandomizedSearchCV(
        estimator=base_xgb,
        param_distributions=param_dist,
        n_iter=15,
        scoring="average_precision",
        cv=cv,
        random_state=42,
        n_jobs=-1,
        verbose=1,
    )
    search.fit(X, y)
    best_xgb = search.best_estimator_
    print(f"\nBest XGBoost Params: {search.best_params_}")

    # Calibrate probabilities via 5-fold isotonic regression
    calibrated_model = CalibratedClassifierCV(estimator=best_xgb, method="isotonic", cv=5)
    oof_probs = cross_val_predict(
        calibrated_model, X, y, cv=cv, method="predict_proba", n_jobs=-1
    )[:, 1]

    roc_auc = roc_auc_score(y, oof_probs)
    pr_auc = average_precision_score(y, oof_probs)
    brier = brier_score_loss(y, oof_probs)
    f1_default = f1_score(y, (oof_probs >= 0.50).astype(int))

    # Cost-sensitive threshold optimization
    t_star, threshold_stats = find_optimal_threshold(y, oof_probs, prices, costs)

    # Fit final calibrated model & standalone best_xgb (needed for fast TreeSHAP in Step 3)
    calibrated_model.fit(X, y)
    best_xgb.fit(X, y)

    mlflow.set_tracking_uri(f"sqlite:///{(ROOT_DIR / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("RetainCart_Return_Risk")

    with mlflow.start_run(run_name="tuned_calibrated_xgboost"):
        mlflow.log_params(search.best_params_)
        mlflow.log_param("calibration_method", "isotonic")
        mlflow.log_param("features", ",".join(ENGINEERED_FEATURES))

        metrics = {
            "oof_roc_auc": float(roc_auc),
            "oof_pr_auc": float(pr_auc),
            "oof_brier_score": float(brier),
            "oof_f1_at_0_50": float(f1_default),
            **threshold_stats,
        }
        for k, v in metrics.items():
            mlflow.log_metric(k, v)

        mlflow.sklearn.log_model(calibrated_model, name="calibrated_xgboost_model",serialization_format="cloudpickle",)

    # Save intermediate artifact for Step 3 (TreeSHAP + final bundle export)
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    checkpoint_path = ARTIFACT_DIR / "xgb_trained_checkpoint.joblib"
    joblib.dump(
        {
            "calibrated_model": calibrated_model,
            "tree_model": best_xgb,
            "raw_features": RAW_FEATURES,
            "engineered_features": ENGINEERED_FEATURES,
            "optimal_threshold": t_star,
            "economics": {
                "reverse_logistics_cost": REVERSE_LOGISTICS_COST,
                "nudge_incentive_cost": NUDGE_INCENTIVE_COST,
                "nudge_success_rate": NUDGE_SUCCESS_RATE,
            },
            "metrics": metrics,
        },
        checkpoint_path,
    )

    print("\n=== Out-of-Fold Calibrated XGBoost Results ===")
    print(f"ROC-AUC              : {roc_auc:.4f}")
    print(f"PR-AUC               : {pr_auc:.4f}")
    print(f"Brier Score (lower=better): {brier:.4f}")
    print(f"F1 @ default 0.50    : {f1_default:.4f}")
    print(f"F1 @ optimal t*={t_star:.2f}: {threshold_stats['f1_at_optimal_t']:.4f}")
    print(f"Optimal Threshold t* : {t_star:.4f} (nudges {threshold_stats['nudge_rate']:.1%} of items)")
    print(f"Est. Train Net Margin Retained: ${threshold_stats['net_margin_gain_train']:,.2f}")
    print(f"Saved checkpoint to  : {checkpoint_path}")


if __name__ == "__main__":
    main()