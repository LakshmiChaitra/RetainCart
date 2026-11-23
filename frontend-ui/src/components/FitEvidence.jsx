import { BookOpen, Ruler } from 'lucide-react';

export default function FitEvidence({ product, compact = false }) {
  const lean = product.sizing_skew <= -.15 ? 'Leans smaller' : product.sizing_skew >= .15 ? 'Leans larger' : 'No strong size lean';
  return <section className={`fit-evidence ${compact ? 'is-compact' : ''}`} aria-label={`Fit information for ${product.product_name}`}>
    <div className="fit-evidence-summary"><BookOpen size={17}/><div><span>AVAILABLE FIT INFORMATION</span><p>{product.top_fit_note}</p></div></div>
    <details><summary>What is this based on?</summary><div className="fit-evidence-details">
      <p>{product.fit_source === 'sample' ? 'This item uses a sample fit profile for the checkout demonstration. No product-specific reviews have been analysed for this item.' : 'This summary is generated from the project dataset’s aggregated fit signals. It is not a direct customer quote or a verified fit recommendation for this garment.'}</p>
      <dl><div><dt>Size tendency</dt><dd>{product.fit_source === 'sample' ? 'Sample: usual size' : lean}</dd></div><div><dt>Manufacturer measurements</dt><dd>Not supplied</dd></div><div><dt>Individual review excerpts</dt><dd>Not supplied in this catalog</dd></div></dl>
      <p className="fit-evidence-source">{product.fit_source === 'sample' ? 'The product image is illustrative. Fit data and model outputs for this sample need validation with real outcomes.' : 'The displayed garment and photography illustrate a dataset SKU; the fit signal has not been independently validated against this garment.'}</p>
    </div></details>
    {!compact && <div className="fit-evidence-measurements"><Ruler size={16}/><p><strong>Size labels are not measurements.</strong> XS–XL can vary by brand. A measurement chart will appear only when verified product measurements are available.</p></div>}
  </section>;
}
