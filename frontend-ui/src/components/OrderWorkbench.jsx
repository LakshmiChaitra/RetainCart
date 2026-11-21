import { useCallback, useEffect, useState } from 'react';
import { Package, RotateCcw, ArrowUpRight } from 'lucide-react';
import { customerApi } from '../services/api';
import catalog from '../data/catalog.json';
import ProductPhoto from './ProductPhoto';
const products=Object.fromEntries(catalog.map(p=>[p.sku_id,p]));
const money=n=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR'}).format(n);
const reasons=[['too_small','Too small'],['too_large','Too large'],['different_from_expected','Different from expected'],['quality','Quality issue'],['changed_mind','Changed my mind']];

export default function OrderWorkbench({profile,onHistoryChange,onShop,revision}){
  const [orders,setOrders]=useState(null);const [error,setError]=useState('');const [pending,setPending]=useState('');
  const [returning,setReturning]=useState(null);const [quantity,setQuantity]=useState(1);const [reason,setReason]=useState('too_small');
  const load=useCallback(async()=>{try{setError('');const data=await customerApi.orders();setOrders(data.orders);}catch(e){setError(e.message);}},[]);
  useEffect(()=>{let active=true;customerApi.orders().then(data=>{if(active)setOrders(data.orders);}).catch(e=>{if(active)setError(e.message);});return()=>{active=false;};},[revision]);
  async function cancelOrder(id){setPending(id);setError('');try{await customerApi.cancelOrder(id);await load();await onHistoryChange();}catch(e){setError(e.message);}finally{setPending('');}}
  async function saveReturn(event){event.preventDefault();setPending(returning.id);setError('');try{await customerApi.returnItem(returning.id,{quantity:Number(quantity),reason});setReturning(null);await load();await onHistoryChange();}catch(e){setError(e.message);}finally{setPending('');}}
  const history=profile.history;
  return <section className="workflow-page" id="orders"><div className="workflow-heading"><div><p className="retail-kicker">YOUR ACCOUNT</p><h1>Orders & returns</h1><p>Recorded outcomes keep your return profile up to date.</p></div><button className="workflow-outline" onClick={async()=>{await load();await onHistoryChange();}}><RotateCcw size={15}/>Refresh</button></div>
    <div className="workflow-stats"><div><span>Orders placed</span><strong>{history.order_count}</strong></div><div><span>Delivered items</span><strong>{history.delivered_items}</strong></div><div><span>Returned items</span><strong>{history.returned_items}</strong></div><div><span>Recorded return rate</span><strong>{history.return_rate===null?'—':`${Math.round(history.return_rate*100)}%`}</strong></div></div>
    <p className="workflow-context">Only delivered items contribute to this history. These project orders do not collect payments or initiate shipping.</p>
    {error&&<div role="alert" className="workflow-error">{error}</div>}
    {orders===null&&!error&&<p role="status" className="workflow-loading">Loading your orders…</p>}
    {orders?.length===0&&<div className="workflow-empty"><Package size={35}/><h2>Your order history starts here.</h2><p>Place a project order from your bag. Merchant can mark it delivered, and you can record a return when needed.</p><button onClick={onShop}>Explore the collection <ArrowUpRight size={16}/></button></div>}
    <div className="workflow-orders">{orders?.map(order=><article key={order.id} className="workflow-order"><header><div><span>ORDER {order.id.slice(0,8).toUpperCase()}</span><p>{new Date(order.created_at).toLocaleDateString('en-IN',{day:'numeric',month:'short',year:'numeric'})}</p></div><span className={`workflow-status status-${order.status}`}>{order.status}</span><strong>{money(order.total)}</strong></header><div>{order.items.map(item=><div key={item.id} className="workflow-order-item">{products[item.sku_id]&&<ProductPhoto product={products[item.sku_id]} className="workflow-order-photo h-20 w-16 shrink-0 rounded-md"/>}<div><h3>{products[item.sku_id]?.product_name||item.name}</h3><p>Size {item.size} · Qty {item.quantity}</p><p>{money(item.price*item.quantity)}</p>{item.returned_quantity>0&&<span className="workflow-returned">{item.returned_quantity} of {item.quantity} returned</span>}</div>{order.status==='delivered'&&item.returned_quantity<item.quantity&&<button disabled={Boolean(pending)} onClick={()=>{setReturning(item);setQuantity(1);setReason('too_small');}} className="workflow-text-button">Record return</button>}
      {returning?.id===item.id&&<form onSubmit={saveReturn} className="workflow-return-form"><label>Quantity<input aria-label="Return quantity" type="number" min="1" max={item.quantity-item.returned_quantity} value={quantity} onChange={e=>setQuantity(e.target.value)} required/></label><label>Reason<select aria-label="Return reason" value={reason} onChange={e=>setReason(e.target.value)}>{reasons.map(([id,text])=><option key={id} value={id}>{text}</option>)}</select></label><button className="retail-primary" disabled={Boolean(pending)}>{pending===item.id?'Saving…':'Save return'}</button><button type="button" disabled={Boolean(pending)} onClick={()=>setReturning(null)}>Cancel</button></form>}
    </div>)}</div><footer>{order.status==='placed'?<><span>Awaiting Merchant delivery confirmation.</span><button disabled={Boolean(pending)} onClick={()=>cancelOrder(order.id)}>{pending===order.id?'Cancelling…':'Cancel order'}</button></>:<span>{order.status==='delivered'?'Delivered — return actions update your recorded profile.':'Cancelled — excluded from return history.'}</span>}</footer></article>)}</div>
  </section>;
}
