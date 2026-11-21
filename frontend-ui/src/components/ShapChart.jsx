export default function ShapChart({ drivers = [] }) {
  const max = Math.max(...drivers.map(d => Math.abs(d.shap_value)), 0.001);
  return <ul className="space-y-4" aria-label="Model feature contributions">
    {drivers.map(driver => <li key={driver.feature}>
      <div className="mb-1.5 flex justify-between gap-3 text-xs"><span className="text-slate-600">{driver.label}</span><span className={`shrink-0 font-semibold tabular-nums ${driver.shap_value > 0 ? 'text-rose-700' : 'text-emerald-700'}`}>{driver.shap_value > 0 ? '+' : ''}{driver.shap_value.toFixed(3)}</span></div>
      <div aria-hidden="true" className="relative h-2 rounded bg-slate-100"><span className="absolute top-0 h-2 w-px bg-slate-400" style={{left:'50%'}}/><span className={`absolute top-0 h-2 rounded ${driver.shap_value > 0 ? 'bg-rose-500' : 'bg-emerald-500'}`} style={{width:`${Math.abs(driver.shap_value)/max*48}%`, ...(driver.shap_value > 0 ? {left:'50%'} : {right:'50%'})}}/></div>
    </li>)}
  </ul>;
}
