from pathlib import Path
import numpy as np
import pandas as pd
import mlflow
import mlflow.sklearn

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_validate

# Resolve paths relative to repository root
ROOT_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = ROOT_DIR / "data-pipeline" / "processed_training_data.parquet"

FEATURE_COLS = [
    "sku_sizing_skew",
    "review_fit_variance",
    "is_bracketed_item",
    "user_hist_return_rate",
    "price_to_category_ratio",
]
TARGET_COL = "is_returned"


def main():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Training dataset not found at: {DATA_PATH}")

    df = pd.read_parquet(DATA_PATH)
    print(f"Loaded training data: {df.shape[0]:,} rows x {df.shape[1]} columns")
    print(f"Return rate (is_returned=1): {df[TARGET_COL].mean():.2%}\n")

    X = df[FEATURE_COLS].copy()
    y = df[TARGET_COL].astype(int)

    continuous_cols = [
        "sku_sizing_skew",
        "review_fit_variance",
        "user_hist_return_rate",
        "price_to_category_ratio",
    ]
    binary_cols = ["is_bracketed_item"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), continuous_cols),
            ("bin", "passthrough", binary_cols),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", LogisticRegression(max_iter=1000, random_state=42)),
        ]
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    scoring = {
        "roc_auc": "roc_auc",
        "pr_auc": "average_precision",
        "f1": "f1",
    }

    mlflow.set_tracking_uri(f"sqlite:///{(ROOT_DIR / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("RetainCart_Return_Risk")

    with mlflow.start_run(run_name="baseline_logistic_regression"):
        mlflow.log_param("model_type", "LogisticRegression")
        mlflow.log_param("features", ",".join(FEATURE_COLS))
        mlflow.log_param("cv_folds", 5)
        mlflow.log_param("n_rows", len(df))
        mlflow.log_param("return_rate", round(float(y.mean()), 4))

        cv_results = cross_validate(
            pipeline, X, y, cv=cv, scoring=scoring, n_jobs=-1
        )

        metrics = {
            "cv_roc_auc_mean": float(np.mean(cv_results["test_roc_auc"])),
            "cv_roc_auc_std": float(np.std(cv_results["test_roc_auc"])),
            "cv_pr_auc_mean": float(np.mean(cv_results["test_pr_auc"])),
            "cv_pr_auc_std": float(np.std(cv_results["test_pr_auc"])),
            "cv_f1_mean": float(np.mean(cv_results["test_f1"])),
            "cv_f1_std": float(np.std(cv_results["test_f1"])),
        }

        for k, v in metrics.items():
            mlflow.log_metric(k, v)

        # Fit full baseline model for coefficient inspection & MLflow artifact logging
        pipeline.fit(X, y)
        mlflow.sklearn.log_model(pipeline, name="baseline_logreg_model")

        print("=== 5-Fold Stratified CV: Baseline Logistic Regression ===")
        print(f"ROC-AUC : {metrics['cv_roc_auc_mean']:.4f} +/- {metrics['cv_roc_auc_std']:.4f}")
        print(f"PR-AUC  : {metrics['cv_pr_auc_mean']:.4f} +/- {metrics['cv_pr_auc_std']:.4f}")
        print(f"F1-Score: {metrics['cv_f1_mean']:.4f} +/- {metrics['cv_f1_std']:.4f}\n")

        feature_names = continuous_cols + binary_cols
        coefs = pipeline.named_steps["classifier"].coef_[0]
        print("=== Learned Standardized Coefficients ===")
        for name, coef in sorted(zip(feature_names, coefs), key=lambda x: abs(x[1]), reverse=True):
            print(f"  {name:<26}: {coef:+.4f}")


if __name__ == "__main__":
    main()