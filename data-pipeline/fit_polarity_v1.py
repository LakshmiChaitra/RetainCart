from pathlib import Path
import pandas as pd

# Find the reviews CSV that sits next to this script
folder = Path(__file__).parent
csv_files = [f for f in folder.glob("*.csv") if not f.name.startswith("fit_polarity")]
df = pd.read_csv(csv_files[0])

# Use a random sample of 2,000 reviews that have text
df = df.dropna(subset=["Review Text"])
sample = df.sample(n=2000, random_state=42).copy()
sample["text"] = sample["Review Text"].str.lower()

# Phrases that say "runs small" (-1) or "runs large" (+1). "True to size" counts as 0.
small_words = ["runs small", "tight", "snug"]
large_words = ["runs large", "loose"]
true_words = ["true to size"]

def count_hits(text, words):
    return sum(text.count(w) for w in words)

sample["small_hits"] = sample["text"].apply(lambda t: count_hits(t, small_words))
sample["large_hits"] = sample["text"].apply(lambda t: count_hits(t, large_words))
sample["true_hits"] = sample["text"].apply(lambda t: count_hits(t, true_words))

# Add up the hits for each product
products = sample.groupby("Clothing ID")[["small_hits", "large_hits", "true_hits"]].sum()
total = products.sum(axis=1)

# Score from -1.0 (runs small) to +1.0 (runs large). No fit mentions = 0.0
products["fit_polarity"] = (
    (products["large_hits"] - products["small_hits"]) / total.where(total > 0, 1)
).round(3)
products["fit_mentions"] = total
products["review_count"] = sample.groupby("Clothing ID").size()

products = products.reset_index().rename(columns={"Clothing ID": "product_id"})
products.to_csv(folder / "fit_polarity_v1_output.csv", index=False)

print("Products scored:", len(products))
print("Lowest score:", products["fit_polarity"].min())
print("Highest score:", products["fit_polarity"].max())
print()
print("Top 5 products that run SMALL:")
print(products.sort_values("fit_polarity").head(5)[["product_id", "fit_polarity", "fit_mentions"]])
print()
print("Top 5 products that run LARGE:")
print(products.sort_values("fit_polarity", ascending=False).head(5)[["product_id", "fit_polarity", "fit_mentions"]])