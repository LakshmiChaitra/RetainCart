from pathlib import Path
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer, util

folder = Path(__file__).parent
csv_files = [f for f in folder.glob("*.csv") if "review" in f.name.lower()]
df = pd.read_csv(csv_files[0])
df = df.dropna(subset=["Review Text"]).reset_index(drop=True)
print("Reviews to score:", len(df))

# Anchor phrases: what "runs small", "runs large" and "true to size" sound like
small_anchors = [
    "this runs small, order a size up",
    "the fit is too tight and snug",
    "it was too small for me",
]
large_anchors = [
    "this runs large, order a size down",
    "the fit is too loose and baggy",
    "it was too big for me",
]
true_anchors = [
    "fits true to size",
    "the sizing is perfect",
]

model = SentenceTransformer("all-MiniLM-L6-v2")
print("Embedding reviews (a few minutes on first run)...")
emb = model.encode(df["Review Text"].tolist(), batch_size=64,
                   show_progress_bar=True, convert_to_tensor=True)

def best_sim(anchors):
    a = model.encode(anchors, convert_to_tensor=True)
    return util.cos_sim(emb, a).max(dim=1).values.cpu().numpy()

small_sim = best_sim(small_anchors)
large_sim = best_sim(large_anchors)
true_sim = best_sim(true_anchors)

# Per review: polarity from -1.0 (small) to +1.0 (large), plus how much it talks about fit
df["polarity"] = np.clip((large_sim - small_sim) * 4, -1, 1)
df["relevance"] = np.clip(np.maximum.reduce([small_sim, large_sim, true_sim]), 0, 1) ** 2

def summarize(g):
    w = g["relevance"].to_numpy()
    p = g["polarity"].to_numpy()
    skew = float(np.average(p, weights=w)) if w.sum() > 0 else 0.0
    var = float(np.sqrt(np.average((p - skew) ** 2, weights=w))) if (len(g) >= 3 and w.sum() > 0) else 0.0
    return pd.Series({
        "sku_sizing_skew": round(float(np.clip(skew, -1, 1)), 3),
        "review_fit_variance": round(float(np.clip(var, 0, 1)), 3),
        "review_count": len(g),
    })

out = df.groupby("Clothing ID").apply(summarize).reset_index()
out = out.rename(columns={"Clothing ID": "product_id"})
out.to_csv(folder / "fit_polarity_v2_output.csv", index=False)

print("Products scored:", len(out))
print(out[["sku_sizing_skew", "review_fit_variance"]].describe().round(3))
print()
print("Top 5 run SMALL:")
print(out[out.review_count >= 20].sort_values("sku_sizing_skew").head(5))
print("Top 5 run LARGE:")
print(out[out.review_count >= 20].sort_values("sku_sizing_skew", ascending=False).head(5))