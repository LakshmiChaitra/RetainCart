import { ArrowDown, ArrowUpRight } from "lucide-react";
import catalog from "../data/catalog.json";

export default function StoreHero({ onCategory, onQuickView }) {
  return (
    <>
      <section className="editorial-hero" aria-label="The everyday collection">
        <div className="editorial-copy">
          <p className="retail-kicker">THE EVERYDAY COLLECTION — 01</p>
          <h1>
            For your kind
            <br />
            of everyday.
          </h1>
          <p>Easy dresses. Soft layers. A fit that feels like you.</p>
          <a
            href="#workspace"
            onClick={() => onCategory("All")}
            className="retail-primary"
          >
            Explore the collection <ArrowDown size={17} />
          </a>
          <span className="editorial-footnote">
            12 pieces. Plenty of possibilities.
          </span>
        </div>
        <button
          className="editorial-photo editorial-dress"
          onClick={() => onQuickView(catalog[2].sku_id)}
          aria-label="Explore the Linen Wrap Dress"
        >
          <img
            src={catalog[2].image}
            alt={catalog[2].image_alt}
            width="1254"
            height="1254"
          />
          <span>
            <span>
              THE DRESS EDIT<strong>One-piece plans.</strong>
            </span>
            <ArrowUpRight size={23} />
          </span>
        </button>
        <a
          href="#workspace"
          onClick={() => onCategory("Knits")}
          className="editorial-photo editorial-knit"
        >
          <img
            src={catalog[4].image}
            alt={catalog[4].image_alt}
            width="1254"
            height="1254"
          />
          <span>
            <span>
              KNITS & LAYERS<strong>Soft by nature.</strong>
            </span>
            <ArrowUpRight size={23} />
          </span>
        </a>
      </section>
      <div className="retail-benefits">
        <span>Fit notes from product reviews</span>
        <i />
        <span>Your sizes. Your choice.</span>
        <i />
        <span>Customer & merchant, connected</span>
      </div>
    </>
  );
}
