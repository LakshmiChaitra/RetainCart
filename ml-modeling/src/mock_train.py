from pathlib import Path
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MOCK_PATH = ROOT_DIR / "ml-modeling" / "notebooks" / "mock_training_data.parquet"


def generate_mock_training_data(n_rows: int = 1000, random_state: int = 42) -> pd.DataFrame:
    """
    Generate a 1,000-row synthetic DataFrame matching the frozen RetainCart feature contract
    for standalone pipeline testing and CI validation without external Parquet dependencies.
    """
    rng = np.random.default_rng(random_state)

    sku_sizing_skew = np.clip(rng.normal(0.0, 0.45, n_rows), -1.0, 1.0)
    review_fit_variance = np.clip(rng.beta(2.0, 4.0, n_rows), 0.0, 1.0)
    is_bracketed_item = rng.binomial(1, 0.22, n_rows)
    user_hist_return_rate = np.clip(rng.beta(2.0, 6.0, n_rows), 0.0, 0.95)
    price_to_category_ratio = np.clip(rng.lognormal(0.0, 0.35, n_rows), 0.4, 3.0)

    # Realistic logistic data-generating process matching domain return drivers
    log_odds = (
        -1.65
        + 1.50 * is_bracketed_item
        + 2.50 * (user_hist_return_rate - 0.25)
        + 1.20 * review_fit_variance
        + 1.00 * np.abs(sku_sizing_skew)
        + 0.50 * (price_to_category_ratio - 1.0)
    )
    probs = 1.0 / (1.0 + np.exp(-log_odds))
    is_returned = rng.binomial(1, probs)

    prices = np.round(rng.uniform(25.0, 140.0, n_rows), 2)
    unit_costs = np.round(prices * rng.uniform(0.35, 0.50, n_rows), 2)

    return pd.DataFrame(
        {
            "session_id": [f"mock_sess_{i:04d}" for i in range(n_rows)],
            "user_id": [f"mock_usr_{i % 300:03d}" for i in range(n_rows)],
            "sku_id": [f"MOCK_SKU_{i % 100:03d}" for i in range(n_rows)],
            "sku_sizing_skew": np.round(sku_sizing_skew, 4),
            "review_fit_variance": np.round(review_fit_variance, 4),
            "is_bracketed_item": is_bracketed_item.astype(int),
            "user_hist_return_rate": np.round(user_hist_return_rate, 4),
            "price_to_category_ratio": np.round(price_to_category_ratio, 4),
            "price": prices,
            "unit_cost": unit_costs,
            "is_returned": is_returned.astype(int),
        }
    )


def main():
    df_mock = generate_mock_training_data(n_rows=1000, random_state=42)
    print(f"Generated mock training DataFrame: {df_mock.shape[0]:,} rows x {df_mock.shape[1]} columns")
    print(f"Mock return rate (is_returned=1): {df_mock['is_returned'].mean():.2%}")
    print(df_mock.head(5))


if __name__ == "__main__":
    main()