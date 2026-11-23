import { ArrowDown, ArrowUpRight } from "lucide-react";
import catalog from "../data/catalog.json";

export default function StoreHero({ onCategory, onQuickView, collection, onCollection }) {
  const men = collection === "Men";
  const featured = catalog.find(p => p.sku_id === (men ? "DEMO_MEN_SHIRT_01" : "SKU_1094"));
  const second = catalog.find(p => p.sku_id === (men ? "DEMO_MEN_TROUSERS_01" : "SKU_872"));
  return <>
    <section className="editorial-hero" aria-label="Find your fit">
      <div className="editorial-copy">
        <p className="retail-kicker">RETAIN CART / FIT GUIDANCE AT CHECKOUT</p>
        <h1>Find your fit.<br/>Keep your choice.</h1>
        <p>Unsure between two sizes? Review the fit guidance and keep one size for ₹50 off. Keeping both is always your choice.</p>
        <div className="retail-collection-tabs" role="group" aria-label="Explore collections">
          {["Women", "Men"].map(name => <button key={name} aria-pressed={collection === name} onClick={() => onCollection(name)}>{name}</button>)}
        </div>
        <a href="#workspace" onClick={() => onCategory("All")} className="retail-primary">Shop {collection.toLowerCase()} <ArrowDown size={17}/></a>
        <span className="editorial-footnote">One size kept through fit guidance · One ₹50 offer per order</span>
      </div>
      <button className="editorial-photo editorial-dress" onClick={() => onQuickView(featured.sku_id)} aria-label={`Explore ${featured.product_name}`}>
        <img src={featured.image} alt={featured.image_alt} width="1254" height="1254"/>
        <span><span>{men ? "MEN’S SHIRTS" : "WOMEN’S DRESSES"}<strong>{featured.product_name}</strong></span><ArrowUpRight size={23}/></span>
      </button>
      <a href="#workspace" onClick={() => onCategory(second.category)} className="editorial-photo editorial-knit">
        <img src={second.image} alt={second.image_alt} width="1254" height="1254"/>
        <span><span>{men ? "MEN’S TROUSERS" : "WOMEN’S KNITS"}<strong>{second.product_name}</strong></span><ArrowUpRight size={23}/></span>
      </a>
    </section>
    <div className="retail-benefits"><span>Optional size guidance</span><i/><span>Your sizes. Your choice.</span><i/><span>Customer & merchant, connected</span></div>
  </>;
}
