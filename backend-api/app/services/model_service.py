
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from xgboost import DMatrix


class ModelService:
    """Loads RetainCart's trained XGBoost model and generates predictions."""

    REQUIRED_BUNDLE_KEYS = [
        "calibrated_model",
        "tree_model",
        "raw_features",
        "engineered_features",
        "feature_display_names",
        "optimal_threshold",
        "economics",
    ]

    def __init__(self):
        self.bundle = None
        self.calibrated_model = None
        self.tree_model = None
        self.explainer = None
        self.raw_features = None
        self.engineered_features = None
        self.feature_display_names = {}
        self.threshold = None
        self.economics = None

    def load_model(self, model_path=None):
        """Load the production model bundle."""

        if model_path is None:
            project_root = Path(__file__).resolve().parents[3]
            model_path = (
                project_root
                / "shared"
                / "artifacts"
                / "model_bundle.joblib"
            )

        model_path = Path(model_path)

        if not model_path.exists():
            raise FileNotFoundError(
                f"Model bundle not found: {model_path}"
            )

        bundle = joblib.load(model_path)

        missing_keys = [
            key for key in self.REQUIRED_BUNDLE_KEYS
            if key not in bundle
        ]

        if missing_keys:
            raise ValueError(
                f"Model bundle is missing keys: {missing_keys}"
            )

        self.bundle = bundle
        self.calibrated_model = bundle["calibrated_model"]
        self.tree_model = bundle["tree_model"]
        self.raw_features = bundle["raw_features"]
        self.engineered_features = bundle["engineered_features"]
        self.feature_display_names = bundle["feature_display_names"]
        self.threshold = float(bundle["optimal_threshold"])
        self.economics = bundle["economics"]

        self.tree_model.set_params(n_jobs=1)
        self.explainer = self.tree_model.get_booster()
        for calibrated in self.calibrated_model.calibrated_classifiers_:
            calibrated.estimator.set_params(n_jobs=1)

        print("RetainCart ML model loaded successfully.")
        print(f"Model threshold: {self.threshold}")
        print(f"Maximum nudge rate: {bundle.get('max_nudge_rate_cap')}")

        return True

    def _build_features(self, items):
        """Generate the same engineered features used during training."""

        if not items:
            raise ValueError("At least one cart item is required.")

        df = pd.DataFrame(items)

        missing_features = [
            feature for feature in self.raw_features
            if feature not in df.columns
        ]

        if missing_features:
            raise ValueError(
                f"Missing model input features: {missing_features}"
            )

        X = df[self.raw_features].copy()

        for column in self.raw_features:
            X[column] = pd.to_numeric(X[column], errors="raise")

        if not np.isfinite(X.to_numpy(dtype=float)).all():
            raise ValueError("Model input contains invalid numeric values.")

        if not X["sku_sizing_skew"].between(-1, 1).all():
            raise ValueError("sku_sizing_skew must be between -1 and 1.")

        if not X["review_fit_variance"].between(0, 1).all():
            raise ValueError("review_fit_variance must be between 0 and 1.")

        if not X["is_bracketed_item"].isin([0, 1]).all():
            raise ValueError("is_bracketed_item must be 0 or 1.")

        if not X["user_hist_return_rate"].between(0, 1).all():
            raise ValueError("user_hist_return_rate must be between 0 and 1.")

        if (X["price_to_category_ratio"] <= 0).any():
            raise ValueError("price_to_category_ratio must be positive.")

        X["abs_sizing_skew"] = X["sku_sizing_skew"].abs()

        X["skew_x_variance"] = (
            X["abs_sizing_skew"] * X["review_fit_variance"]
        )

        X["bracket_x_hist_return"] = (
            X["is_bracketed_item"] * X["user_hist_return_rate"]
        )

        return X[self.engineered_features]

    def predict_and_explain(self, items, top_k=3):
        """Return prediction probabilities and top SHAP drivers."""

        if self.calibrated_model is None or self.explainer is None:
            raise RuntimeError(
                "ML model is not loaded. Call load_model() first."
            )

        if top_k <= 0:
            raise ValueError("top_k must be greater than zero.")

        X = self._build_features(items)

        probabilities = self.calibrated_model.predict_proba(X)[:, 1]

        # Native exact TreeSHAP avoids loading the extra SHAP/Numba runtime.
        # The last contribution is the bias; the UI ranks feature contributions only.
        shap_values = self.explainer.predict(DMatrix(X), pred_contribs=True)[:, :-1]

        # Handle SHAP versions that return class-wise arrays.
        if isinstance(shap_values, list):
            shap_values = shap_values[-1]

        shap_values = np.asarray(shap_values)

        if shap_values.ndim == 3:
            shap_values = shap_values[:, :, -1]

        results = []

        for index, probability in enumerate(probabilities):
            row_shap = shap_values[index]

            ranked_indices = np.argsort(
                np.abs(row_shap)
            )[::-1][:top_k]

            top_drivers = []

            for feature_index in ranked_indices:
                feature = self.engineered_features[feature_index]
                shap_value = float(row_shap[feature_index])

                top_drivers.append({
                    "feature": feature,
                    "label": self.feature_display_names.get(
                        feature, feature
                    ),
                    "shap_value": round(shap_value, 4),
                    "feature_value": round(
                        float(X.iloc[index, feature_index]), 4
                    ),
                    "direction": (
                        "increases_risk"
                        if shap_value > 0
                        else "decreases_risk"
                    )
                })

            probability = float(probability)

            results.append({
                "return_probability": round(probability, 4),
                "is_high_risk": round(probability, 4) >= self.threshold,
                "threshold_used": self.threshold,
                "top_drivers": top_drivers
            })

        return results


# Shared service instance for the FastAPI application.
model_service = ModelService()
