from pathlib import Path
import numpy as np
import pandas as pd

folder = Path(__file__).parent
reviews_file = [f for f in folder.glob("*.csv") if "review" in f.name.lower()][0]
df = pd.read_csv(reviews_file).dropna(subset=["Clothing ID", "Class Name"])
fit = pd.read_csv(folder / "fit_polarity_v2_output.csv")

# One row per product: category, review count, and how often shoppers recommend it
products = df.groupby("Clothing ID").agg(
    category=("Class Name", lambda s: s.mode().iloc[0]),
    review_count=("Rating", "size"),
    recommend_rate=("Recommended IND", "mean"),
).reset_index()

products = products.merge(fit[["product_id", "sku_sizing_skew", "review_fit_variance"]],
                          left_on="Clothing ID", right_on="product_id", how="inner")

# Keep the 300 products with the most reviews (their scores are the most reliable)
products = products.sort_values("review_count", ascending=False).head(300).copy()

# Return rate: 1 - recommend rate, pulled toward the overall average for products with few reviews
global_rate = 1 - df["Recommended IND"].mean()
n = products["review_count"]
raw_rate = 1 - products["recommend_rate"]
products["base_return_rate"] = ((n * raw_rate + 20 * global_rate) / (n + 20)).clip(0.03, 0.60).round(3)

# Simulated prices (the dataset has none): a typical price per category, with some variation
rng = np.random.default_rng(42)
base_price = {"Dresses": 90, "Knits": 55, "Blouses": 60, "Sweaters": 75, "Pants": 70,
              "Jeans": 80, "Fine gauge": 65, "Skirts": 60, "Jackets": 120, "Outerwear": 140,
              "Lounge": 45, "Shorts": 40, "Sleep": 40, "Swim": 55, "Legwear": 20,
              "Intimates": 30, "Layering": 35, "Casual bottoms": 50, "Trend": 70}
base = products["category"].map(base_price).fillna(55)
products["price"] = (base * rng.uniform(0.8, 1.4, len(products))).round(2)
products["unit_cost"] = (products["price"] * rng.uniform(0.35, 0.55, len(products))).round(2)

def fit_note(skew, var):
    if skew <= -0.15:
        note = "Reviewers say this runs small; consider sizing up."
    elif skew >= 0.15:
        note = "Reviewers say this runs large; consider sizing down."
    else:
        note = "Reviewers say this fits true to size."
    if var >= 0.4:
        note += " Opinions on fit vary."
    return note

products["top_fit_note"] = [fit_note(s, v) for s, v in
                            zip(products["sku_sizing_skew"], products["review_fit_variance"])]

# Final table in the exact format of the sku_fit_profiles database table
out = pd.DataFrame({
    "sku_id": "SKU_" + products["Clothing ID"].astype(int).astype(str),
    "product_name": products["category"] + " " + products["Clothing ID"].astype(int).astype(str),
    "category": products["category"],
    "price": products["price"],
    "unit_cost": products["unit_cost"],
    "sizing_skew": products["sku_sizing_skew"],
    "fit_variance": products["review_fit_variance"],
    "base_return_rate": products["base_return_rate"],
    "top_fit_note": products["top_fit_note"],
})
out.to_csv(folder / "sku_fit_profiles.csv", index=False)

print("SKUs saved:", len(out))
print(out.head(5).to_string())
print()
print(out[["price", "unit_cost", "sizing_skew", "fit_variance", "base_return_rate"]].describe().round(3))
print()
print(out["top_fit_note"].value_counts())