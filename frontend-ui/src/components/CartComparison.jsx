import { useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, Check, CheckCircle2, Clock3, LoaderCircle, RotateCcw, ShieldCheck } from 'lucide-react';
import catalog from '../data/catalog.json';
import { evaluateCart } from '../services/api';
import ProductPhoto from './ProductPhoto';
import FitEvidence from './FitEvidence';
const currency = value => new Intl.NumberFormat('en-IN', { style:'currency',currency:'INR',maximumFractionDigits:0 }).format(value);
const percent = value => `${(value*100).toFixed(1)}%`;
function readLog(key) {
  try { const saved=JSON.parse(sessionStorage.getItem(key)||'[]');return Array.isArray(saved)?saved.filter(entry=>typeof entry.product==='string'&&typeof entry.choice==='string'&&typeof entry.time==='string').slice(0,5):[]; } catch { return []; }
}
function expectedReturns(result) { return result.item_evaluations.reduce((sum,item)=>sum+item.return_probability,0); }

export default function CartComparison({accountId,isMerchant,onBack}) {
  const [sku,setSku]=useState(catalog[0].sku_id);
  const [history,setHistory]=useState(.35);
  const [before,setBefore]=useState(null);
  const [after,setAfter]=useState(null);
  const [choice,setChoice]=useState(null);
  const [pending,setPending]=useState('');
  const [error,setError]=useState('');
  const logKey=`retaincart-comparison:${accountId}`;
  const [log,setLog]=useState(()=>readLog(logKey));
  const [logError,setLogError]=useState('');
  const generation=useRef(0);
  const product=catalog.find(item=>item.sku_id===sku);
  const [sessionId]=useState(()=>`comparison-${crypto.randomUUID()}`);
  function reset() { generation.current+=1;setBefore(null);setAfter(null);setChoice(null);setPending('');setError(''); }
  async function score(sizes) {
    return evaluateCart({sessionId,userId:`comparison-${accountId}`,userHistReturnRate:history,historySource:'simulated',context:'integration_sandbox',items:sizes.map(size=>({sku_id:sku,size,quantity:1}))});
  }
  async function checkOriginal() {
    const version=++generation.current;setPending('before');setError('');setBefore(null);setAfter(null);setChoice(null);
    try { const result=await score(['M','L']);if(version===generation.current)setBefore(result); }
    catch { if(version===generation.current)setError('The original cart could not be checked. Try again; your account bag has not changed.'); }
    finally { if(version===generation.current)setPending(''); }
  }
  async function choose(sizes,label) {
    const version=++generation.current;setPending(label);setError('');setAfter(null);setChoice(label);
    try {
      const result=await score(sizes);if(version!==generation.current)return;
      setAfter(result);
      const entry={id:crypto.randomUUID(),time:new Date().toISOString(),product:product.product_name,choice:label,sizes,history,beforeRisk:before.item_evaluations[0].return_probability,afterRisk:result.item_evaluations[0].return_probability};
      const next=[entry,...log].slice(0,5);setLog(next);
      try { sessionStorage.setItem(logKey,JSON.stringify(next));setLogError(''); } catch { setLogError('This browser could not save the choice log. The comparison remains visible here.'); }
    } catch { if(version===generation.current)setError('The updated cart could not be checked. Your original result is preserved; retry a size choice below.'); }
    finally { if(version===generation.current)setPending(''); }
  }
  const remaining=after?.item_evaluations.length;
  const riskChange=after?(Math.round(after.item_evaluations[0].return_probability*1000)-Math.round(before.item_evaluations[0].return_probability*1000))/1000:0;
  const rows=before&&after?[
    ['Items in this cart','2',String(remaining)],
    ['Sizes selected','M + L',after.item_evaluations.map(item=>item.size).join(' + ')],
    ['Cart value',currency(product.price*2),currency(product.price*remaining)],
    ...(isMerchant?[
      ['Predicted return probability per item',percent(before.item_evaluations[0].return_probability),percent(after.item_evaluations[0].return_probability)],
      ['Expected returned items',expectedReturns(before).toFixed(2),expectedReturns(after).toFixed(2)],
      ['Expected cart contribution',currency(before.cart_summary.baseline_expected_margin),currency(after.cart_summary.baseline_expected_margin)],
    ]:[])
  ]:[];
  return <main className="comparison-page" id="workspace">
    <button className="connections-back" onClick={onBack}><ArrowLeft size={15}/>Back to {isMerchant?'dashboard':'collection'}</button>
    <div className="comparison-heading"><div><p className="retail-kicker">THE CHECKOUT WALKTHROUGH</p><h1>Before and after<br/><span>a customer’s choice.</span></h1><p>Start with two sizes. Review the available fit information. Keep one or both, then compare the same model’s response.</p></div><span className="comparison-label"><ShieldCheck size={14}/>Isolated sample cart</span></div>
    <div className="comparison-setup"><label>Choose a sample product<select value={sku} disabled={Boolean(pending)} onChange={event=>{reset();setSku(event.target.value);}}>{catalog.map(item=><option key={item.sku_id} value={item.sku_id}>{item.product_name}</option>)}</select></label><label htmlFor="comparison-history">Simulated return history <strong>{Math.round(history*100)}%</strong><input id="comparison-history" type="range" min="0" max=".95" step=".05" disabled={Boolean(pending)} value={history} onChange={event=>{reset();setHistory(Number(event.target.value));}}/></label><button className="workflow-outline" onClick={reset} disabled={Boolean(pending)}><RotateCcw size={14}/>Start over</button></div>
    <div className="comparison-stages" aria-label="Walkthrough progress">{[['01','Original cart',Boolean(before)],['02','Customer choice',Boolean(after)],['03','Side-by-side result',Boolean(after)]].map(([number,label,done])=><div key={number} className={done?'complete':''}><span>{done?<Check size={13}/>:number}</span>{label}</div>)}</div>
    {error&&<div className="workflow-error" role="alert">{error}</div>}
    <div className="comparison-working-grid"><section className="comparison-card"><div className="comparison-card-heading"><span>01</span><h2>Before guidance</h2>{before&&<CheckCircle2 size={17}/>}</div><div className="comparison-original"><ProductPhoto product={product} className="comparison-photo"/><div><p className="retail-kicker">{product.category}</p><h3>{product.product_name}</h3><p>Size M + size L · 1 of each</p><strong>{currency(product.price*2)}</strong></div></div><p className="comparison-explanation">Two sizes can mean a shopper is unsure about fit. It does not establish an intention to return.</p><button className="retail-primary" disabled={Boolean(pending)} onClick={checkOriginal}>{pending==='before'?<LoaderCircle size={15} className="animate-spin"/>:before?<Check size={15}/>:<ShieldCheck size={15}/>} {pending==='before'?'Checking original cart…':before?'Check original again':'Check original cart'}</button>{before&&isMerchant&&<div className="comparison-original-result"><span>Predicted return probability per item</span><strong>{percent(before.item_evaluations[0].return_probability)}</strong><small>Model threshold: {percent(before.threshold_used)}</small></div>}</section>
    <section className={`comparison-card ${!before?'is-waiting':''}`}><div className="comparison-card-heading"><span>02</span><h2>Let the customer decide</h2></div><FitEvidence product={product}/><div className="comparison-choices">{[['M','Keep size M'],['L','Keep size L'],['both','Keep both sizes']].map(([id,label])=><button key={id} disabled={!before||Boolean(pending)} aria-pressed={choice===label} onClick={()=>choose(id==='both'?['M','L']:[id],label)}>{pending===label?<LoaderCircle size={14} className="animate-spin"/>:choice===label&&after?<Check size={14}/>:null}{label}</button>)}</div><p className="comparison-explanation">{before?'Every option is valid. Retain Cart never changes a cart without the shopper’s choice.':'Check the original cart to unlock the size choices.'}</p></section></div>
    <section className="comparison-result" aria-live="polite"><div className="comparison-result-heading"><div><p className="retail-kicker">03 / WHAT CHANGED</p><h2>{after?(remaining===2?'The customer kept the original cart.':'The cart after the customer’s choice.'):'Your comparison will appear here.'}</h2></div>{pending&&<span className="comparison-pending"><LoaderCircle size={15} className="animate-spin"/>Waiting for model response…</span>}</div>{after?<><div className="comparison-choice-summary"><CheckCircle2 size={19}/><div><strong>{choice}</strong><p>{remaining===2?'The original selection is unchanged. The model is evaluated again using the same inputs.':'One item was removed by the customer’s choice. Product and shopper-history inputs stayed the same.'}</p></div>{isMerchant&&<span>{Math.abs(riskChange*100).toFixed(1)} pp <small>{riskChange<0?'lower':riskChange>0?'higher':'change in'} predicted risk per item</small></span>}</div><div className="comparison-table-wrap"><table><caption className="sr-only">Original cart and cart after the customer’s choice, with unchanged product and simulated history.</caption><thead><tr><th>Measure</th><th>Before</th><th>After customer choice</th></tr></thead><tbody>{rows.map(([label,left,right])=><tr key={label}><th scope="row">{label}</th><td>{left}</td><td>{right}</td></tr>)}</tbody></table></div><p className="comparison-footnote">This comparison shows changed model inputs and estimates, not prevented returns or measured savings. The model uses synthetic cart outcomes; expected contribution also depends on configured cost and recovery assumptions. Fewer items can reduce expected contribution as well as return exposure.</p></>:<div className="comparison-result-empty"><ArrowRight size={23}/><p>Check the original cart, then choose a size option. Both results stay visible together.</p></div>}</section>
    <section className="comparison-log"><header><div><p className="retail-kicker">CHOICE LOG</p><h2>What happened in this walkthrough</h2></div><span><Clock3 size={13}/>This browser session only</span></header>{log.length?<ol>{log.map(entry=><li key={entry.id}><span className="comparison-log-icon"><Check size={13}/></span><div><strong>{entry.product}</strong><p>{entry.choice} · {Math.round(entry.history*100)}% simulated history</p></div><time dateTime={entry.time}>{new Date(entry.time).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'})}</time></li>)}</ol>:<p className="comparison-explanation">Completed choices will be recorded here, separate from customer orders and Merchant activity totals.</p>}{logError&&<p className="workflow-error" role="alert">{logError}</p>}<footer>No account bag, order, return or external store is changed by this walkthrough.</footer></section>
  </main>;
}
