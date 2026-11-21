from pathlib import Path
import numpy as np
import pandas as pd

folder = Path(__file__).parent
sku = pd.read_csv(folder / "sku_fit_profiles.csv")
sku["price_to_category_ratio"] = (
    sku["price"] / sku.groupby("category")["price"].transform("median")
).round(3)

SIZES = ["S", "M", "L", "XL"]
N_USERS = 8000

# Each shopper has one fixed past return rate (fake, but realistic: average about 25%)
user_rates = np.clip(np.random.default_rng(7).beta(2, 6, N_USERS), 0.02, 0.95).round(3)
base_logit_all = np.log(sku["base_return_rate"] / (1 - sku["base_return_rate"]))
mean_base_logit = float(base_logit_all.mean())


def generate_cart_telemetry(n_sessions, seed, start_id=1, bracket_rate=0.25):
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_sessions):
        session_id = f"sess_{start_id + s:06d}"
        u = int(rng.integers(0, N_USERS))
        n_products = int(rng.integers(1, 4))  # 1 to 3 different products per cart
        picks = rng.choice(len(sku), size=n_products, replace=False)
        bracket_pick = int(picks[0]) if rng.random() < bracket_rate else -1
        for k in picks:
            k = int(k)
            if k == bracket_pick:  # shopper adds two neighbouring sizes of the same product
                i = int(rng.integers(0, 3))
                sizes, bracketed = SIZES[i:i + 2], 1
            else:
                sizes, bracketed = [SIZES[int(rng.integers(0, 4))]], 0
            for size in sizes:
                rows.append((session_id, f"usr_{u:04d}", k, size, 1, bracketed, user_rates[u]))

    df = pd.DataFrame(rows, columns=["session_id", "user_id", "sku_idx", "size", "quantity",
                                     "is_bracketed_item", "user_hist_return_rate"])
    s = sku.iloc[df["sku_idx"]].reset_index(drop=True)
    df["sku_id"] = s["sku_id"]
    df["sku_sizing_skew"] = s["sizing_skew"]
    df["review_fit_variance"] = s["fit_variance"]
    df["price_to_category_ratio"] = s["price_to_category_ratio"]
    df["price"] = s["price"]
    df["unit_cost"] = s["unit_cost"]

    # Hidden rule that decides which items get returned (the model must discover it)
    base_logit = np.log(s["base_return_rate"] / (1 - s["base_return_rate"]))
    logit = (-1.8
             + 1.5 * df["is_bracketed_item"]
             + 1.0 * df["sku_sizing_skew"].abs()
             + 1.2 * df["review_fit_variance"]
             + 2.5 * (df["user_hist_return_rate"] - 0.25)
             + 0.5 * (df["price_to_category_ratio"] - 1)
             + 0.8 * (base_logit - mean_base_logit))
    prob = 1 / (1 + np.exp(-logit))
    df["is_returned"] = (rng.random(len(df)) < prob).astype(int)

    return df[["session_id", "user_id", "sku_id", "size", "quantity",
               "sku_sizing_skew", "review_fit_variance", "is_bracketed_item",
               "user_hist_return_rate", "price_to_category_ratio",
               "price", "unit_cost", "is_returned"]]


train = generate_cart_telemetry(25000, seed=42, start_id=1)
holdout = generate_cart_telemetry(5000, seed=2026, start_id=100001)
train.to_parquet(folder / "processed_training_data.parquet", index=False)
holdout.to_parquet(folder / "holdout_5000_carts.parquet", index=False)

for name, d in [("TRAINING", train), ("HOLDOUT", holdout)]:
    print(f"--- {name} ---")
    print("Sessions:", d["session_id"].nunique(), "| Rows:", len(d))
    print("Share of bracketed rows:", round(d["is_bracketed_item"].mean(), 3))
    print("Overall return rate:", round(d["is_returned"].mean(), 3))
    print("Return rate if bracketed:", round(d[d.is_bracketed_item == 1]["is_returned"].mean(), 3))
    print("Return rate if not bracketed:", round(d[d.is_bracketed_item == 0]["is_returned"].mean(), 3))
print()
print(train.head(6).to_string())