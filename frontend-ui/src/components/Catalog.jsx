import { useEffect, useState } from "react";
import { ArrowUpDown, Eye, Heart, Plus, Search, X } from "lucide-react";
import ProductPhoto from "./ProductPhoto";
const SIZES = ["XS", "S", "M", "L", "XL"];
const money = (n) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(n);
const colors = [
  ["Sage", "#9aa784"],
  ["Ivory", "#e8dec6"],
  ["Dusty blue", "#8199ab"],
  ["Black", "#292929"],
  ["Terracotta", "#b45b36"],
  ["Ivory", "#e9e1d1"],
  ["Navy", "#303d58"],
  ["Taupe", "#a9978b"],
  ["Black", "#292929"],
  ["Navy", "#2a3e68"],
  ["Teal", "#25636a"],
  ["Lavender", "#b3a5c2"],
];
function readSaved(accountId) {
  try {
    const value = JSON.parse(sessionStorage.getItem(`retaincart-saved:${accountId}`));
    return Array.isArray(value)
      ? value.filter((x) => typeof x === "string")
      : [];
  } catch {
    return [];
  }
}
export default function Catalog({
  accountId,
  products,
  selectedSizes,
  onSizeChange,
  onAdd,
  onQuickView,
  category,
  onCategory,
}) {
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("featured");
  const [saved, setSaved] = useState(() => readSaved(accountId));
  const [onlySaved, setOnlySaved] = useState(false);
  useEffect(() => {
    try {
      sessionStorage.setItem(`retaincart-saved:${accountId}`, JSON.stringify(saved));
    } catch {
      /* Optional browser storage. */
    }
  }, [saved, accountId]);
  const visible = products.filter(
    (p) =>
      (category === "All" || p.category === category) &&
      (!onlySaved || saved.includes(p.sku_id)) &&
      `${p.product_name} ${p.category} ${p.sku_id}`
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
  );
  if (sort === "low") visible.sort((a, b) => a.price - b.price);
  if (sort === "high") visible.sort((a, b) => b.price - a.price);
  return (
    <section className="retail-catalog" aria-labelledby="catalog-title">
      <div className="retail-catalog-heading">
        <div>
          <p className="retail-kicker">A FEW GOOD ADDITIONS</p>
          <h2 id="catalog-title">
            Find your favourites
            <span>
              {visible.length} {visible.length === 1 ? "piece" : "pieces"}
            </span>
          </h2>
        </div>
        <button
          className={`retail-saved-filter ${onlySaved ? "active" : ""}`}
          onClick={() => setOnlySaved(!onlySaved)}
          aria-pressed={onlySaved}
        >
          <Heart size={16} fill={onlySaved ? "currentColor" : "none"} />
          Saved ({saved.length})
        </button>
      </div>
      <div className="retail-filter-bar">
        <div
          className="retail-category-tabs"
          role="group"
          aria-label="Product categories"
        >
          {["All", ...new Set(products.map((p) => p.category))].map((c) => (
            <button
              key={c}
              aria-pressed={category === c}
              onClick={() => onCategory(c)}
              className={category === c ? "active" : ""}
            >
              {c === "All" ? "All pieces" : c}
            </button>
          ))}
        </div>
        <label className="retail-sort">
          <ArrowUpDown size={14} />
          <span className="sr-only">Sort products</span>
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="featured">Featured</option>
            <option value="low">Price: low to high</option>
            <option value="high">Price: high to low</option>
          </select>
        </label>
      </div>
      <label className="retail-search">
        <Search size={17} />
        <span className="sr-only">Search products</span>
        <input
          type="search"
          placeholder="Looking for something? Search the collection"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {query && (
          <button onClick={() => setQuery("")} aria-label="Clear search">
            <X size={15} />
          </button>
        )}
      </label>
      {!visible.length && (
        <div className="retail-empty">
          <Heart size={28} />
          <h3>
            {onlySaved ? "Your favourites will be here." : "No pieces found."}
          </h3>
          <p>
            {onlySaved
              ? "Tap the heart on a piece to save it."
              : "Try a different search or category."}
          </p>
          <button
            onClick={() => {
              setQuery("");
              onCategory("All");
              setOnlySaved(false);
            }}
          >
            Explore all pieces
          </button>
        </div>
      )}
      <div className="retail-product-grid">
        {visible.map((p) => {
          const size = selectedSizes[p.sku_id] || "M";
          const [color, swatch] =
            colors[products.findIndex((x) => x.sku_id === p.sku_id)];
          const liked = saved.includes(p.sku_id);
          return (
            <article className="retail-product" key={p.sku_id}>
              <div className="retail-product-photo">
                <button
                  className="retail-photo-open"
                  onClick={() => onQuickView(p.sku_id)}
                  aria-label={`View ${p.product_name}`}
                >
                  <ProductPhoto product={p} className="aspect-square w-full" />
                </button>
                <button
                  className={`retail-heart ${liked ? "active" : ""}`}
                  aria-label={`${liked ? "Unsave" : "Save"} ${p.product_name}`}
                  aria-pressed={liked}
                  onClick={() =>
                    setSaved(
                      liked
                        ? saved.filter((x) => x !== p.sku_id)
                        : [...saved, p.sku_id],
                    )
                  }
                >
                  <Heart size={18} fill={liked ? "currentColor" : "none"} />
                </button>
                {p.sizing_skew < -0.1 && (
                  <span className="retail-fit-tag">Check the fit</span>
                )}
                <button
                  className="retail-quick"
                  aria-label={`Quick view ${p.product_name}`}
                  onClick={() => onQuickView(p.sku_id)}
                >
                  <Eye size={15} />
                  Quick view
                </button>
              </div>
              <div className="retail-product-info">
                <p className="retail-product-category">{p.category}</p>
                <div className="retail-name-price">
                  <h3>
                    <button onClick={() => onQuickView(p.sku_id)}>
                      {p.product_name}
                    </button>
                  </h3>
                  <span>{money(p.price)}</span>
                </div>
                <p className="retail-color">
                  <i style={{ background: swatch }} />
                  {color}
                </p>
                <div className="retail-product-bottom">
                  <div
                    role="group"
                    aria-label={`Size for ${p.product_name}`}
                    className="retail-sizes"
                  >
                    {SIZES.map((s) => (
                      <button
                        key={s}
                        aria-label={`${p.product_name} size ${s}`}
                        aria-pressed={size === s}
                        className={size === s ? "active" : ""}
                        onClick={() => onSizeChange(p.sku_id, s)}
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                  <button
                    className="retail-add"
                    onClick={() => onAdd(p.sku_id, size)}
                    aria-label={`Add ${p.product_name} size ${size}`}
                  >
                    <Plus size={16} />
                    <span>Add</span>
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>
      <p className="retail-catalog-note">
        You’ve seen all {visible.length}{" "}
        {visible.length === 1 ? "piece" : "pieces"} in this selection.
      </p>
    </section>
  );
}
