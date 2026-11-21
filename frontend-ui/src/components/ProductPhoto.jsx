import { useState } from 'react';

export default function ProductPhoto({ product, className = '' }) {
  const [failed, setFailed] = useState(false);
  return <div className={`overflow-hidden bg-[#eae7e3] ${className}`}>
    {failed ? <div role="img" aria-label={`${product.product_name}: image unavailable`} className="flex h-full items-center justify-center p-2 text-center text-xs text-slate-500">Image unavailable</div> : <img src={product.image} alt={product.image_alt} width="1254" height="1254" loading="lazy" decoding="async" onError={() => setFailed(true)} className="h-full w-full object-cover"/>}
  </div>;
}
