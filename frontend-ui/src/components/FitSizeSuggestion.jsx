import { useId, useState } from 'react';
import { ArrowRight } from 'lucide-react';
const sizes=['XS','S','M','L','XL'];

export default function FitSizeSuggestion({product,availableSizes,onChoose,pending=false}) {
  const id=useId();
  const [usual,setUsual]=useState('');
  const direction=product.fit_source==='sample'?0:product.sizing_skew<=-.15?1:product.sizing_skew>=.15?-1:0;
  const suggested=usual?sizes[Math.max(0,Math.min(sizes.length-1,sizes.indexOf(usual)+direction))]:null;
  const available=suggested&&availableSizes.includes(suggested);
  return <section className="fit-size-suggestion" aria-label={`Size suggestion for ${product.product_name}`}>
    <label htmlFor={id}>What size do you usually wear?<select id={id} value={usual} onChange={event=>setUsual(event.target.value)} disabled={pending}><option value="">Select your usual size</option>{sizes.map(size=><option key={size} value={size}>{size}</option>)}</select></label>
    {suggested?<div className="fit-suggestion-result" aria-live="polite"><strong>Suggested starting point: size {suggested}</strong><p>{product.fit_source==='sample'?'This sample uses your usual size as a starting point. No review-based size recommendation is available yet.':direction>0?'The available fit note leans small, so consider the next size up.':direction<0?'The available fit note leans large, so consider the next size down.':'The available fit note suggests true to size, so start with your usual size.'} This is guidance, not a guaranteed fit.</p>{available?<button disabled={pending} onClick={()=>onChoose(suggested)}>{pending?'Applying your choice…':`Choose size ${suggested} & save ₹50`}<ArrowRight size={14}/></button>:<p>Size {suggested} is not currently in your bag. Add it from the product’s size options, or keep one of the sizes below.</p>}</div>:<p>Tell us your usual size to see a suggestion based on the available fit note.</p>}
  </section>;
}
