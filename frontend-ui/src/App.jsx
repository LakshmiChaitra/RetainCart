import {
  Activity,
  ArrowRight,
  Check,
  Layers,
  Minus,
  Plus,
  ShoppingBag,
  Tag,
  Trash2,
  TrendingUp,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import Home from "./Home";
import Catalog from "./components/Catalog";
import StoreHero from "./components/StoreHero";
import "./storefront.css";
import ProductPhoto from "./components/ProductPhoto";
import ShapChart from "./components/ShapChart";
import catalog from "./data/catalog.json";
import { authApi, customerApi, evaluateCart } from "./services/api";
import CartComparison from "./components/CartComparison";
import FitSizeSuggestion from "./components/FitSizeSuggestion";
import FitEvidence from "./components/FitEvidence";
import Connections from "./components/Connections";
import OrderWorkbench from "./components/OrderWorkbench";
import MerchantActivity from "./components/MerchantActivity";

const SIZES = ["XS", "S", "M", "L", "XL"];
const products = Object.fromEntries(catalog.map((p) => [p.sku_id, p]));
const money = (n) =>
  new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(
    n,
  );
const exampleCart = () =>
  ["M", "L"].map((size) => ({ sku_id: catalog[0].sku_id, size, quantity: 1 }));
const cartKey = (cart) => JSON.stringify(cart);
function readHistory() {
  try {
    const saved = sessionStorage.getItem("retaincart-history");
    const value = Number(saved);
    if (saved !== null && Number.isFinite(value) && value >= 0 && value <= 0.95)
      return value;
  } catch {
    /* Optional browser storage. */
  }
  return 0.45;
}
function readCart() {
  try {
    const saved = JSON.parse(sessionStorage.getItem("retaincart-bag"));
    if (
      Array.isArray(saved) &&
      saved.length <= catalog.length * SIZES.length &&
      saved.every(
        (i) =>
          products[i.sku_id] &&
          SIZES.includes(i.size) &&
          Number.isInteger(i.quantity) &&
          i.quantity > 0 &&
          i.quantity <= 99,
      ) &&
      new Set(saved.map((i) => `${i.sku_id}-${i.size}`)).size === saved.length
    )
      return saved;
  } catch {
    /* Storage is optional. */
  }
  return [];
}
function Panel({ children, className = "", id }) {
  return (
    <section
      id={id}
      className={`min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}
    >
      {children}
    </section>
  );
}
function Modal({ title, onClose, children, variant = "modal" }) {
  const ref = useRef(null);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="modal-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        if (
          e.target === e.currentTarget &&
          (e.clientX < rect.left ||
            e.clientX > rect.right ||
            e.clientY < rect.top ||
            e.clientY > rect.bottom)
        )
          onClose();
      }}
      className={`retail-dialog ${variant === "drawer" ? "retail-drawer" : variant === "product" ? "retail-product-dialog" : ""} m-auto max-h-[85vh] w-[calc(100%-2rem)] max-w-lg overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 text-slate-900 shadow-xl backdrop:bg-slate-900/40`}
    >
      <div className="mb-5 flex items-start justify-between gap-4">
        <h2 id="modal-title" className="text-xl font-semibold">
          {title}
        </h2>
        <button
          autoFocus
          onClick={onClose}
          aria-label="Close dialog"
          className="rounded-lg p-2 text-slate-500 hover:bg-slate-100"
        >
          <X size={18} />
        </button>
      </div>
      {children}
    </dialog>
  );
}

  function resetScroll() {
    window.history.replaceState(
      null,
      "",
      window.location.pathname + window.location.search,
    );
    requestAnimationFrame(() =>
      window.scrollTo({ top: 0, behavior: "instant" }),
    );
  }

export default function App() {
  const [merchantPage, setMerchantPage] = useState("dashboard");
  const [merchantAnalysis, setMerchantAnalysis] = useState(null);
  const [authReady, setAuthReady] = useState(false);
  const [authScreen, setAuthScreen] = useState(false);
  const [entryRole, setEntryRole] = useState("customer");
  const [cartReady, setCartReady] = useState(false);
  const [useRecordedHistory, setUseRecordedHistory] = useState(true);
  const [customerPage, setCustomerPage] = useState("shop");
  const [ordersRevision, setOrdersRevision] = useState(0);
  const [orderPending, setOrderPending] = useState(false);
  const [priceResult,setPriceResult]=useState(null);
  const [priceRetry,setPriceRetry]=useState(0);
  const [fitPending,setFitPending]=useState(false);
  const [fitError,setFitError]=useState("");
  const [orderError, setOrderError] = useState("");
  const [syncError, setSyncError] = useState("");
  const [activityError, setActivityError] = useState("");
  const cartQueue = useRef(Promise.resolve());
  const checkoutKey = useRef(null);
  const guestCart = useRef(null);
  const [bagOpen, setBagOpen] = useState(false);
  const [collectionCategory, setCollectionCategory] = useState("All");
  const [collection, setCollection] = useState("Women");
  function selectCollection(name) { setCollection(name); setCollectionCategory("All"); }
  const [profile, setProfile] = useState(null);
  const [view, setView] = useState("customer");
  const [cart, setCart] = useState(readCart);
  const [history, setHistory] = useState(readHistory);
  const [selectedSizes, setSelectedSizes] = useState({});
  const [result, setResult] = useState(null);
  const [retry, setRetry] = useState(0);
  const [dismissed, setDismissed] = useState([]);
  const [modal, setModal] = useState(null);
  const [notice, setNotice] = useState("");
  const [sessionId] = useState(() => crypto.randomUUID());
  const historySource = profile?.role === "customer" && !profile?.isGuest && useRecordedHistory ? "actual" : "simulated";
  const effectiveHistory = historySource === "actual" ? (profile?.history?.return_rate ?? 0.15) : history;
  const activeKey = `${profile?.id}:${sessionId}:${historySource}:${effectiveHistory}:${profile?.history?.delivered_items}:${profile?.history?.returned_items}:${cartKey(cart)}`;
  const isMerchant = view === "merchant";
  const current = result?.key === activeKey ? result : null;
  const evaluation = current?.data;
  const summary = evaluation?.cart_summary;
  const loading = Boolean(profile && cart.length && !current);
  const count = cart.reduce((n, item) => n + item.quantity, 0);
  const subtotal = cart.reduce(
    (n, item) => n + products[item.sku_id].price * item.quantity,
    0,
  );

  const priceKey = `${profile?.id}:${cartKey(cart)}`;
  const quote = priceResult?.key===priceKey ? priceResult.data : null;
  const priceError = priceResult?.key===priceKey ? priceResult.error : "";
  const discount = quote?.discount || 0;
  const total = quote?.total ?? subtotal;
  const bracketedSku = cart.find(item=>new Set(cart.filter(line=>line.sku_id===item.sku_id).map(line=>line.size)).size>1)?.sku_id;
  const modalBracketed = modal?.sku && new Set(cart.filter(item=>item.sku_id===modal.sku).map(item=>item.size)).size>1;
  useEffect(()=>{
    if(!profile?.id||profile?.isGuest||profile?.role!=="customer"||!cartReady||fitPending)return;
    const controller=new AbortController();
    const timer=setTimeout(()=>{
      customerApi.quote(cart,controller.signal).then(data=>{if(!controller.signal.aborted)setPriceResult({key:priceKey,data});})
        .catch(()=>{if(!controller.signal.aborted)setPriceResult({key:priceKey,error:"Your checkout price could not be verified. Please retry."});});
    },180);
    return()=>{clearTimeout(timer);controller.abort();};
  },[cart,cartReady,fitPending,priceKey,priceRetry,profile?.id,profile?.isGuest,profile?.role]);
  async function keepGuidedSize(sku,size){
    const bracketed=new Set(cart.filter(item=>item.sku_id===sku).map(item=>item.size)).size>1;
    if(profile.isGuest&&bracketed){guestCart.current=cart;setEntryRole("customer");setAuthScreen(true);setModal(null);resetScroll();return;}
    if(!bracketed){trackDecision("kept_size",sku,size);updateCart(cart.filter(item=>item.sku_id!==sku||item.size===size));setBagOpen(true);return;}
    setFitPending(true);setFitError("");
    try {
      cartQueue.current=cartQueue.current.catch(()=>{}).then(()=>customerApi.saveCart(cart,profile.id));
      await cartQueue.current;
      const applied=await customerApi.fitChoice({sku_id:sku,selected_size:size,evaluation_id:evaluation?.evaluation_id||null});
      updateCart(applied.items);
      setPriceResult({key:`${profile.id}:${cartKey(applied.items)}`,data:applied.quote});
      setNotice("One size kept. Your ₹50 fit guidance discount is ready at checkout.");setBagOpen(true);
    }catch(error){setFitError(error.message);}
    finally{setFitPending(false);}
  }

  const activateAccount = useCallback(async (user) => {
    const saved = user.role === "customer" ? await customerApi.cart() : { items: [] };
    const next = saved.items.filter(item => products[item.sku_id]);
    if (user.role === "customer" && guestCart.current) {
      for(const item of guestCart.current){const existing=next.find(line=>line.sku_id===item.sku_id&&line.size===item.size);if(existing)existing.quantity=Math.min(99,existing.quantity+item.quantity);else next.push({...item});}
      guestCart.current=null;
      try {sessionStorage.removeItem("retaincart-guest-bag");} catch { /* Optional storage. */ }
    }
    setCart(next);
    setMerchantAnalysis(null);
    setCartReady(user.role === "customer");
    try {sessionStorage.removeItem("retaincart-guest-view");} catch { /* Optional storage. */ }
    setProfile(user); setView(user.role); setEntryRole(user.role);
    setAuthScreen(false); setAuthReady(true); setCustomerPage("shop"); setMerchantPage("dashboard");
    setUseRecordedHistory(true); setBagOpen(false); setModal(null); setResult(null);
    setNotice(""); setSyncError(""); setActivityError(""); resetScroll();
  }, []);
  const exploreCustomer = useCallback(() => {
    setMerchantAnalysis(null);
    try {sessionStorage.setItem("retaincart-guest-view", "1");} catch { /* Optional storage. */ }
    setProfile({id:"guest",name:"Guest",role:"customer",isGuest:true,history:{order_count:0,delivered_items:0,returned_items:0,return_rate:null}});
    let browsingCart=[];
    try {const stored=JSON.parse(sessionStorage.getItem("retaincart-guest-bag")||"[]");if(Array.isArray(stored))browsingCart=stored.filter(item=>products[item.sku_id]&&SIZES.includes(item.size)&&Number.isInteger(item.quantity)&&item.quantity>0&&item.quantity<=99);} catch { /* Optional storage. */ }
    setCart(browsingCart); setCartReady(false); setUseRecordedHistory(false); setView("customer");
    setAuthScreen(false); setAuthReady(true); setCustomerPage("shop"); setModal(null); setBagOpen(false); setResult(null); resetScroll();
  }, []);
  useEffect(() => {
    let active = true;
    let restoreGuest = false;
    try {restoreGuest = sessionStorage.getItem("retaincart-guest-view")==="1";} catch { /* Optional storage. */ }
    const restore = restoreGuest ? Promise.resolve(null) : authApi.me();
    restore.then(user => { if (active) return restoreGuest ? exploreCustomer() : activateAccount(user); })
      .catch(() => {}).finally(() => { if (active) setAuthReady(true); });
    return () => { active = false; };
  }, [activateAccount, exploreCustomer]);
  useEffect(() => {
    if (!profile?.id || profile?.isGuest || profile?.role !== "customer" || !cartReady || fitPending) return;
    let active = true;
    const owner = profile.id;
    const snapshot = cart.map(item => ({ ...item }));
    const timer = setTimeout(() => {
      cartQueue.current = cartQueue.current.catch(() => {}).then(() => customerApi.saveCart(snapshot, owner));
      cartQueue.current.then(() => { if (active) setSyncError(""); })
        .catch(() => { if (active) setSyncError("Your bag could not be saved. Keep this page open and try again."); });
    }, 250);
    return () => { active = false; clearTimeout(timer); };
  }, [cart, cartReady, fitPending, profile?.id, profile?.isGuest, profile?.role]);
  async function refreshProfile() {
    const user = await customerApi.summary(); setProfile(user); return user;
  }
  async function signOut() {
    if (profile.isGuest) {guestCart.current=cart;setEntryRole("customer");setAuthScreen(true);resetScroll();return;}
    try {
      await authApi.logout(); setEntryRole(profile.role); setProfile(null); setAuthScreen(false);
      setCartReady(false); setCart([]); setBagOpen(false); setModal(null); setResult(null); resetScroll();
    } catch (error) { setNotice(error.message); }
  }
  function trackDecision(action, sku, size) {
    if (profile?.isGuest || profile?.role !== "customer" || !evaluation?.evaluation_id) return;
    customerApi.decision({evaluation_id:evaluation.evaluation_id,sku_id:sku,action,selected_size:size||null})
      .then(()=>setActivityError("")).catch(()=>setActivityError("Your choice was applied, but its activity record could not sync."));
  }
  async function beginCheckout() {
    if (profile.isGuest) {guestCart.current=cart;setBagOpen(false);setEntryRole("customer");setAuthScreen(true);resetScroll();return;}
    checkoutKey.current = crypto.randomUUID(); setOrderError(""); setBagOpen(false); setModal({type:"checkout"});
    setPriceResult(null);
    try {const data=await customerApi.quote(cart);setPriceResult({key:priceKey,data});}
    catch(error){setPriceResult({key:priceKey,error:error.message});}
  }
  async function placeProjectOrder() {
    if (orderPending || !quote) return;
    setOrderPending(true); setOrderError("");
    try {
      const order = await customerApi.placeOrder({items:cart,expected_total:quote.total,idempotency_key:checkoutKey.current||crypto.randomUUID(),session_id:sessionId,history_source:historySource,user_hist_return_rate:effectiveHistory});
      updateCart([]); setOrdersRevision(value=>value+1); setModal({type:"order-confirmed",order});
      await refreshProfile();
    } catch (error) { setOrderError(error.message);setPriceResult(null);setPriceRetry(value=>value+1); }
    finally { setOrderPending(false); }
  }
  useEffect(() => {
    try {
      sessionStorage.setItem("retaincart-history", String(history));
    } catch {
      /* Optional browser storage. */
    }
  }, [history]);
  useEffect(() => {
    try {
      sessionStorage.setItem("retaincart-bag", cartKey(cart));
      if(profile?.isGuest)sessionStorage.setItem("retaincart-guest-bag",cartKey(cart));
    } catch {
      /* Browsing works without storage. */
    }
  }, [cart, profile?.isGuest]);
  useEffect(() => {
    if (!profile || !cart.length) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      const started = performance.now();
      try {
        const data = await evaluateCart({
          sessionId,
          userId: profile.id,
          userHistReturnRate: effectiveHistory,
          historySource,
          items: cart,
          signal: controller.signal,
        });
        if (!controller.signal.aborted)
          setResult({
            key: activeKey,
            data,
            latency: Math.round(performance.now() - started),
          });
      } catch (error) {
        if (!controller.signal.aborted)
          setResult({
            key: activeKey,
            error:
              error.name === "TimeoutError"
                ? "The cart check took too long. Please try again."
                : "The cart check is unavailable. You can still edit your bag and continue.",
          });
      }
    }, 180);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [activeKey, cart, effectiveHistory, historySource, profile, retry, sessionId]);

  function updateCart(next) {
    setCart(next);
    setDismissed([]);
    setNotice("");
    setModal(null);
  }
  function add(sku, size) {
    const line = cart.find((i) => i.sku_id === sku && i.size === size);
    if (line?.quantity === 99) {
      setNotice("You can add up to 99 of the same item and size.");
      return;
    }
    updateCart(
      line
        ? cart.map((i) => (i === line ? { ...i, quantity: i.quantity + 1 } : i))
        : [...cart, { sku_id: sku, size, quantity: 1 }],
    );
    setNotice(
      `${products[sku].product_name}, size ${size}, added to your cart.`,
    );
    setBagOpen(true);
  }
  function changeQuantity(line, delta) {
    updateCart(
      cart.flatMap((i) =>
        i !== line
          ? [i]
          : i.quantity + delta > 0
            ? [{ ...i, quantity: Math.min(99, i.quantity + delta) }]
            : [],
      ),
    );
  }
  async function switchView(next) {
    if (profile && profile.role !== next) {
      if(next==="customer"){exploreCustomer();return;}
      if(profile.isGuest){try {const signedIn=await authApi.me();if(signedIn.role===next){await activateAccount(signedIn);return;}} catch { /* Sign-in is shown when no matching session exists. */ }}
      setEntryRole(next);setAuthScreen(true);setBagOpen(false);setModal(null);resetScroll();return;
    }
    setView(next);setCustomerPage("shop");setMerchantPage("dashboard");setNotice("");setModal(null);setBagOpen(false);resetScroll();
  }
  function loadExample() {
    if (isMerchant) {
      setMerchantAnalysis({example:true});
      setHistory(0.45);
      setUseRecordedHistory(false);
    }
    updateCart(exampleCart());
    setNotice("Two-size example loaded.");
  }

  const bagContent = (
    <Panel id="cart">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-xl font-semibold">
          <ShoppingBag size={18} className="shrink-0 text-indigo-600" />
          {isMerchant ? "Selected cart analysis" : "Your cart"}
          <span className="rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-500">
            {count}
          </span>
        </h2>
        {loading && (
          <span role="status" className="text-xs text-indigo-600">
            {isMerchant ? "Updating predictions…" : "Checking fit guidance…"}
          </span>
        )}
      </div>
      {!cart.length ? (
        <div className="py-8 text-center">
          <ShoppingBag size={30} className="mx-auto mb-3 text-slate-300" />
          <h3 className="text-sm font-semibold">{isMerchant ? "No customer cart selected" : "Your cart is empty"}</h3>
          <p className="mt-2 text-xs leading-relaxed text-slate-500">
            {isMerchant
              ? "Select a customer’s saved cart check above, or load a sample cart."
              : "Choose a product and size from the catalog to get started."}
          </p>
          {isMerchant && (
            <button
              onClick={loadExample}
              className="mt-4 text-sm font-semibold text-indigo-700"
            >
              Load example cart
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          {cart.map((line, index) => {
            const product = products[line.sku_id];
            const item = evaluation?.item_evaluations.find(
              (e) => e.sku_id === line.sku_id && e.size === line.size,
            );
            const firstForSku =
              cart.findIndex((i) => i.sku_id === line.sku_id) === index;
            const bracketed = new Set(cart.filter(entry=>entry.sku_id===line.sku_id).map(entry=>entry.size)).size>1;
            const showGuidance = !isMerchant && firstForSku && (bracketed || (item && item.recommended_nudge !== "NONE")) && !dismissed.includes(line.sku_id);
            return (
              <article
                key={`${line.sku_id}-${line.size}`}
                className={`min-w-0 rounded-xl border p-4 ${isMerchant && item?.is_high_risk ? "border-rose-200 bg-rose-50/30" : "border-slate-200"}`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex min-w-0 flex-1 items-start gap-3">
                    <ProductPhoto
                      product={product}
                      className="h-16 w-14 shrink-0 rounded-lg"
                    />
                    <div className="min-w-0">
                      <h3 className="text-sm font-bold">
                        {product.product_name}
                      </h3>
                      <p className="mt-1 text-xs text-slate-500">
                        Size {line.size} ·{" "}
                        {isMerchant ? `Qty ${line.quantity} · ` : ""}
                        {money(product.price * line.quantity)}
                      </p>
                    </div>
                  </div>
                  {isMerchant ? (
                    item && (
                      <span
                        className={`rounded-full px-2.5 py-1 text-xs font-semibold ${item.is_high_risk ? "bg-rose-100 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}
                      >
                        {(item.return_probability * 100).toFixed(1)}% risk
                      </span>
                    )
                  ) : (
                    <button
                      onClick={() => updateCart(cart.filter((i) => i !== line))}
                      aria-label={`Remove ${product.product_name} size ${line.size}`}
                      className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-rose-600"
                    >
                      <Trash2 size={16} />
                    </button>
                  )}
                </div>
                {!isMerchant && (
                  <div className="mt-3 inline-flex items-center rounded-lg border border-slate-200">
                    <button
                      onClick={() => changeQuantity(line, -1)}
                      aria-label={`Decrease ${product.product_name} size ${line.size} quantity`}
                      className="p-2 text-slate-500 hover:bg-slate-50"
                    >
                      <Minus size={14} />
                    </button>
                    <span
                      className="min-w-7 text-center text-xs tabular-nums"
                      aria-label={`Quantity ${line.quantity}`}
                    >
                      {line.quantity}
                    </span>
                    <button
                      disabled={line.quantity >= 99}
                      onClick={() => changeQuantity(line, 1)}
                      aria-label={`Increase ${product.product_name} size ${line.size} quantity`}
                      className="p-2 text-slate-500 hover:bg-slate-50 disabled:opacity-30"
                    >
                      <Plus size={14} />
                    </button>
                  </div>
                )}
                {showGuidance && (
                  <div className={bracketed?"fit-bracket-prompt":"mt-4 rounded-lg border border-indigo-100 bg-indigo-50 p-3"}>
                    <h4 className="text-xs font-semibold text-indigo-700">
                      {bracketed
                        ? "Choose one size. Get ₹50 off."
                        : "A quick fit note"}
                    </h4>
                    <p className="mt-2 text-xs leading-relaxed text-slate-600">
                      {product.top_fit_note}{" "}
                      {bracketed
                        ? "Fit recommendation: choose your usual size when fit notes say true to size. Review the guidance and keep one size to unlock ₹50 off this order. You can keep both without the offer."
                        : "Review the available fit information before you choose."}
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        onClick={() => {
                          trackDecision("viewed", line.sku_id);
                          setBagOpen(false);setFitError("");
                          setModal({ type: "fit", sku: line.sku_id });
                        }}
                        className="rounded-md border border-indigo-200 bg-white px-2 py-2 text-xs font-medium text-indigo-700"
                      >
                        {bracketed?"Review fit & save ₹50":"View fit guidance"}
                      </button>
                      <button
                        onClick={() => {trackDecision(bracketed ? "kept_choices" : "dismissed", line.sku_id);setDismissed([...dismissed, line.sku_id]);}}
                        className="px-2 py-2 text-xs text-slate-500"
                      >
                        {bracketed ? "Keep both sizes" : "Dismiss"}
                      </button>
                    </div>
                  </div>
                )}
                {isMerchant && item && (
                  <div className="mt-4 border-t border-slate-200 pt-3">
                    <p className="text-xs text-slate-500">
                      {item.is_high_risk ? "Above" : "Below"} decision threshold
                      {item.is_bracketed_item
                        ? " · Multiple sizes of this product"
                        : ""}
                    </p>
                    <details className="mt-3">
                      <summary className="cursor-pointer text-xs font-semibold text-indigo-700">
                        Why this prediction?
                      </summary>
                      <div className="pt-4">
                        <ShapChart drivers={item.top_drivers} />
                        <p className="mt-4 text-xs leading-relaxed text-slate-400">
                          TreeSHAP contributions describe the underlying tree
                          model in log-odds, not percentage points of the
                          calibrated score. Red increases risk; green reduces
                          it.
                        </p>
                      </div>
                    </details>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
      {!isMerchant && cart.length > 0 && (
        <div className="mt-5 border-t border-slate-200 pt-4">
          <div className="flex justify-between gap-3 font-semibold">
            <span>Subtotal</span>
            <span className="tabular-nums">{money(subtotal)}</span>
          </div>
          {discount>0 && <div className="fit-discount-summary"><span><Tag size={15}/>Fit guidance discount</span><strong>−{money(discount)}</strong><p>One size kept. Your ₹50 offer is applied to this order.</p></div>}
          <div className="fit-grand-total"><span>Total</span><strong>{money(total)}</strong></div>
          {!profile?.isGuest&&!quote&&!priceError&&<p className="fit-price-status" role="status">Checking checkout price…</p>}
          {priceError&&<p role="alert" className="workflow-error">{priceError}<button onClick={()=>setPriceRetry(value=>value+1)}>Retry price check</button></p>}
          <p className="mt-2 text-xs text-slate-400">Sample prices · Fit guidance is optional</p>
          <button
            onClick={beginCheckout}
            className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-3 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            {profile?.isGuest?"Sign in to checkout":"Review checkout"} <ArrowRight size={16} />
          </button>
        </div>
      )}
    </Panel>
  );

  if (!authReady) return <div className="account-loading" role="status"><ShoppingBag size={28}/><p>Restoring your account…</p></div>;
  if (!profile || authScreen) return <Home key={entryRole} backLabel={profile?.isGuest?"Return to the customer storefront":undefined} onExplore={exploreCustomer} onEnter={activateAccount} initialRole={entryRole} onBack={profile ? ()=>setAuthScreen(false) : undefined}/>;

  return (
    <div
      className={`retail-app ${isMerchant ? "retail-merchant" : "retail-customer"}`}
    >
      <a
        href="#workspace"
        className="sr-only focus:not-sr-only focus:block focus:p-3"
      >
        Skip to content
      </a>
      <div className="retail-topline">
        <span>THE EVERYDAY COLLECTION</span>
        <span>Thoughtful choices. A better fit.</span>
      </div>
      <header className="retail-header">
        <div className="retail-header-inner">
          <button
            className="retail-brand"
            aria-label="Retain Cart home"
            onClick={() => {
              setAuthScreen(true);
setEntryRole(profile.role);
              setBagOpen(false);
              resetScroll();
            }}
          >
            <span>
              <ShoppingBag size={22} />
            </span>
            Retain Cart<span className="retail-brand-dot">.</span>
          </button>
          <nav aria-label="Views" className="retail-view-switch">
            {["customer", "merchant"].map((role) => (
              <button
                key={role}
                aria-pressed={view === role}
                onClick={() => switchView(role)}
                className={view === role ? "active" : ""}
              >
                {role === "customer" ? "Customer" : "Merchant"}
              </button>
            ))}
          </nav>
          <div className="retail-header-actions">
<button className="retail-signout" onClick={signOut}>{profile.isGuest?"Sign in":"Sign out"}</button>
            <span title={profile.name} className="retail-greeting">
              {profile.isGuest?"Browsing as guest":`Hi, ${profile.name}`}
            </span>
            <button
              className="retail-home-link"
              onClick={() => {
                setAuthScreen(true);
setEntryRole(profile.role);
                setModal(null);
                setBagOpen(false);
                setNotice("");
                resetScroll();
              }}
              aria-label="Back to home"
            >
              Home
            </button>
            {!isMerchant && (
              <button
                className="retail-bag-button"
                onClick={() => setBagOpen(true)}
                aria-label={`Open bag, ${count} items`}
              >
                <ShoppingBag size={18} />
                <span>Bag</span>
                <b>{count}</b>
              </button>
            )}
          </div>
        </div>
      </header>
      {!isMerchant && <nav className="workflow-customer-nav" aria-label="Customer workspace"><button aria-pressed={customerPage==="shop"} onClick={()=>{setCustomerPage("shop");resetScroll();}}>Shop & fit profile</button><button aria-pressed={customerPage==="orders"} onClick={()=>{setCustomerPage("orders");resetScroll();}}>Orders & returns <span>{profile.history.order_count}</span></button><button aria-pressed={customerPage==="connections"} onClick={()=>{setCustomerPage("connections");resetScroll();}}>Connections</button><button aria-pressed={customerPage==="comparison"} onClick={()=>{setCustomerPage("comparison");resetScroll();}}>Cart comparison</button></nav>}
      {!isMerchant && customerPage==="orders" && !profile.isGuest && <OrderWorkbench profile={profile} onHistoryChange={refreshProfile} revision={ordersRevision} onShop={()=>{setCustomerPage("shop");resetScroll();}}/>}
      {isMerchant && <nav className="workflow-customer-nav" aria-label="Merchant workspace"><button aria-pressed={merchantPage==="dashboard"} onClick={()=>{setMerchantPage("dashboard");resetScroll();}}>Overview & orders</button><button aria-pressed={merchantPage==="connections"} onClick={()=>{setMerchantPage("connections");resetScroll();}}>Connections</button><button aria-pressed={merchantPage==="comparison"} onClick={()=>{setMerchantPage("comparison");resetScroll();}}>Cart comparison</button></nav>}
      {!isMerchant && customerPage==="orders" && profile.isGuest && <section className="workflow-page"><div className="workflow-empty"><ShoppingBag size={32}/><h2>Your orders, in one place.</h2><p>Sign in or create a customer account to save your bag, place project orders and record returns.</p><button onClick={()=>{setEntryRole("customer");setAuthScreen(true);resetScroll();}}>Sign in / create account <ArrowRight size={16}/></button></div></section>}
      {(isMerchant?merchantPage==="connections":customerPage==="connections") && <Connections key={profile.id} accountId={profile.id} isMerchant={isMerchant} onOpenStore={()=>switchView("customer")} onCompare={()=>{setMerchantPage("comparison");setCustomerPage("comparison");resetScroll();}} onBack={()=>{setMerchantPage("dashboard");setCustomerPage("shop");resetScroll();}}/>}
      {(isMerchant?merchantPage==="comparison":customerPage==="comparison") && <CartComparison key={profile.id} accountId={profile.id} isMerchant={isMerchant} onBack={()=>{setMerchantPage("dashboard");setCustomerPage("shop");resetScroll();}}/>}
      <div hidden={isMerchant && merchantPage!=="dashboard"} className="mx-auto max-w-7xl px-5 pt-6 sm:px-6">
        {isMerchant && <section className="merchant-purpose"><div className="merchant-purpose-copy"><p className="retail-kicker">RETAIN CART / MERCHANT WORKSPACE</p><h1>Understand return risk.<br/>Keep the choice with the customer.</h1><p>Identify uncertainty at checkout, offer optional fit guidance, and follow what happens after the order.</p><div className="merchant-purpose-actions"><button className="retail-primary" onClick={()=>{setMerchantPage("comparison");resetScroll();}}>Compare a cart <ArrowRight size={16}/></button><button className="workflow-outline" onClick={()=>{setMerchantPage("connections");resetScroll();}}>View connections</button></div></div><div className="merchant-purpose-flow"><div><span>01</span><strong>Check the cart</strong><p>Product fit signals + shopper history</p></div><div><span>02</span><strong>Offer a choice</strong><p>Keep one size or the original selection</p></div><div><span>03</span><strong>Follow the outcome</strong><p>Record deliveries and returns separately</p></div></div><footer><span>Predictions use synthetic training outcomes. Recorded activity below comes from project accounts.</span><button onClick={loadExample}>Load analysis example <ArrowRight size={13}/></button></footer></section>}
        <p role="status" aria-live="polite" className="sr-only">
          {notice}
        </p>
      </div>
      {!isMerchant && customerPage === "shop" && (
        <>
          <StoreHero
            onCategory={setCollectionCategory}
            onQuickView={(sku) => setModal({ type: "product", sku })}
            collection={collection}
            onCollection={selectCollection}
          />
          <section
            className="retail-shopper-profile"
            aria-labelledby="shopper-profile-heading"
          >
            <div>
              <p className="retail-kicker">YOUR SHOPPER PROFILE</p>
              <h2 id="shopper-profile-heading">
                Shopper Return Profile Simulator
              </h2>
              <p>
                Adjust simulated shopping history to see how the model responds
                to your cart.
              </p>
            </div>
            <div>
              <button className="workflow-history-toggle" aria-pressed={useRecordedHistory} disabled={profile.isGuest} onClick={()=>setUseRecordedHistory(!useRecordedHistory)}>{profile.isGuest?"Guest simulation":useRecordedHistory?"Using account history":"Use account history"}</button>
              <p className="workflow-history-source">{profile.isGuest?"Sample history only. Sign in to use your recorded order outcomes.":profile.history.return_rate===null?"No delivered orders yet. A 15% new-customer prior is used in account mode.":`${profile.history.returned_items} returned of ${profile.history.delivered_items} delivered items · ${Math.round(profile.history.return_rate*100)}% recorded rate`}</p>
              <label htmlFor="return-history">
                <span>Historical return rate</span>
                <strong>{Math.round(effectiveHistory * 100)}%</strong>
              </label>
              <input
                id="return-history"
                type="range"
                min="0"
                max="0.95"
                step="0.05"
                value={effectiveHistory}
                onChange={(e) => {setUseRecordedHistory(false);setHistory(Number(e.target.value));}}
              />
              <div className="retail-range-labels">
                <span>0%</span>
                <span>95%</span>
              </div>
            </div>
          </section>
        </>
      )}

      {isMerchant && merchantPage==="dashboard" && <MerchantActivity revision={ordersRevision} selectedCartId={merchantAnalysis?.id} onSelectCart={saved=>{setMerchantAnalysis(saved);setCart(saved.items);setHistory(saved.history_used);setUseRecordedHistory(false);setResult(null);requestAnimationFrame(()=>document.getElementById("workspace")?.scrollIntoView({block:"start"}));}}/>}
      {((isMerchant && merchantPage==="dashboard") || (!isMerchant && customerPage === "shop")) && <main
        id="workspace"
        className="mx-auto grid max-w-7xl grid-cols-1 items-start gap-6 p-5 sm:p-6 md:grid-cols-12"
      >
        <div
          className={`min-w-0 space-y-6 ${isMerchant ? "md:col-span-5" : "md:col-span-7 xl:col-span-8"}`}
        >
          {isMerchant ? (
            <>
              <Panel>
                <h2 className="text-lg font-semibold">Selected cart overview</h2>
                {merchantAnalysis && cart.length > 0 ? <section className="merchant-cart-customer" aria-label="Selected cart customer history">
                  <h3>{merchantAnalysis.example ? "Sample cart · no customer account" : `${merchantAnalysis.customer?.name || "Customer"} · ${merchantAnalysis.customer?.id?.slice(0,8).toUpperCase() || "saved cart"}`}</h3>
                  {!merchantAnalysis.example && <p>Cart check {merchantAnalysis.id.slice(0,8).toUpperCase()} · {new Date(merchantAnalysis.created_at).toLocaleString('en-IN')}</p>}
                  <dl><div><dt>{merchantAnalysis.example || merchantAnalysis.history_source === "simulated" ? "Simulated return history" : merchantAnalysis.history_source === "new_customer_prior" ? "New-customer starting estimate" : "Customer return history at this check"}</dt><dd>{Math.round(effectiveHistory * 100)}%</dd></div></dl>
                  <p>{merchantAnalysis.example ? "Sample history for this example only." : merchantAnalysis.history_source === "new_customer_prior" ? "No delivered-order history was available. This is the 15% starting estimate, not an observed return rate." : merchantAnalysis.history_source === "simulated" ? "A test value used for this cart check, not the customer’s recorded return rate." : "Saved history for this customer when the cart was checked; it may differ from their latest history."}</p>
                </section> : <p className="mt-3 text-sm text-slate-500">Select a saved customer cart above to see that customer’s history and analysis here.</p>}
                <dl className="mt-5 grid grid-cols-2 gap-4">
                  <div>
                    <dt className="text-xs text-slate-500">Items in cart</dt>
                    <dd className="mt-1 text-2xl font-bold">{count}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-500">Flagged items</dt>
                    <dd className="mt-1 text-2xl font-bold">
                      {!cart.length ? 0 : (summary?.flagged_items ?? "—")}
                    </dd>
                  </div>
                </dl>
                <p className="mt-4 text-xs leading-relaxed text-slate-500">
                  This analysis is read-only. Select a saved cart above to inspect a customer’s checkout.
                </p>
              </Panel>
              {evaluation && (
                <Panel>
                  <h2 className="text-sm font-semibold">Model details</h2>
                  <dl className="mt-3 space-y-3 text-xs">
                    <div className="flex justify-between gap-3">
                      <dt className="text-slate-500">Decision threshold</dt>
                      <dd className="font-semibold">
                        {(evaluation.threshold_used * 100).toFixed(1)}%
                      </dd>
                    </div>
                    <div className="flex justify-between gap-3">
                      <dt className="flex items-center gap-1 text-slate-500">
                        <Activity size={13} />
                        Last request
                      </dt>
                      <dd>{current.latency} ms</dd>
                    </div>
                  </dl>
                  <p className="mt-3 text-xs leading-relaxed text-slate-400">
                    Local request time includes network and model processing. It
                    is not a production latency benchmark.
                  </p>
                </Panel>
              )}
            </>
          ) : (
            <Catalog
              key={`${profile.id}:${collection}`}
              accountId={profile.id}
              products={catalog}
              selectedSizes={selectedSizes}
              onSizeChange={(sku, size) =>
                setSelectedSizes({ ...selectedSizes, [sku]: size })
              }
              onAdd={add}
              onQuickView={(sku) => setModal({ type: "product", sku })}
              category={collectionCategory}
              onCategory={setCollectionCategory}
              collection={collection}
              onCollection={selectCollection}
            />
          )}
        </div>
        {isMerchant && (
          <div className="min-w-0 space-y-6 md:col-span-7">
            {current?.error && (
              <div
                role="alert"
                className="rounded-xl border border-amber-200 bg-amber-50 p-4"
              >
                <p className="text-sm text-amber-900">{current.error}</p>
                <button
                  onClick={() => {
                    setResult(null);
                    setRetry((n) => n + 1);
                  }}
                  className="mt-3 rounded-lg border border-amber-300 px-3 py-2 text-xs font-semibold text-amber-900"
                >
                  Try again
                </button>
              </div>
            )}
            {isMerchant && summary && (
              <Panel>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <h2 className="flex items-center gap-2 text-xl font-semibold">
                    <TrendingUp
                      size={18}
                      className="shrink-0 text-emerald-600"
                    />
                    Merchant Margin Telemetry
                  </h2>
                  {summary.bracketing_detected && (
                    <span className="flex items-center gap-1 rounded-full bg-amber-100 px-3 py-1 text-xs font-medium text-amber-800">
                      <Layers size={14} />
                      Multiple sizes detected
                    </span>
                  )}
                </div>
                <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-3">
                  {[
                    ["Baseline Margin", summary.baseline_expected_margin],
                    ["Protected Margin", summary.protected_expected_margin],
                    ["Net Margin Lift", summary.net_margin_lift],
                  ].map(([label, value]) => (
                    <div key={label} className="rounded-xl bg-slate-50 p-3">
                      <p className="text-xs text-slate-500">{label}</p>
                      <p className="mt-2 text-lg font-bold tabular-nums">
                        {money(value)}
                      </p>
                    </div>
                  ))}
                </div>
                <p className="mt-4 text-xs leading-relaxed text-slate-500">
                  {summary.intervention_estimate_enabled
                    ? "Projected intervention effects use configured assumptions, not measured savings."
                    : "No intervention uplift is applied until its effectiveness and costs are configured."}{" "}
                  Assumptions: {money(summary.outbound_fulfilment_fee)} outbound cost, {Math.round(summary.inventory_recovery_rate * 100)}% unit-cost inventory recovery, and {money(summary.return_handling_cost)} return handling per item. Validate these before business use.
                </p>
              </Panel>
            )}
            {bagContent}
          </div>
        )}
      </main>}
      <footer className="retail-footer">
        <div>
          <span className="retail-brand-footer">Retain Cart.</span>
          <p>A little less guesswork. A little more you.</p>
        </div>
        <div>
          <span>EXPLORE</span>
          <button onClick={() => switchView("customer")}>The collection</button>
          <button onClick={() => switchView("merchant")}>
            Merchant insights
          </button>
        </div>
        <div>
          <span>YOUR CHOICE COMES FIRST</span>
          <p>
            Fit guidance is optional.
            <br />
            All prices are in INR.
          </p>
        </div>
        <p className="retail-footer-bottom">
          Retain Cart — The everyday collection
        </p>
      </footer>
      {!isMerchant && customerPage !== "connections" && customerPage !== "comparison" && count > 0 && (
        <button className="retail-mobile-bag" onClick={() => setBagOpen(true)}>
          <ShoppingBag size={18} />
          <span>View bag ({count})</span>
          <strong>{money(total)}</strong>
        </button>
      )}
      {!isMerchant && bagOpen && (
        <Modal
          variant="drawer"
          title={`Your bag (${count})`}
          onClose={() => setBagOpen(false)}
        >
          {loading && (
            <p className="mb-4 text-xs text-indigo-700" role="status">
              Checking fit guidance…
            </p>
          )}
          {current?.error && (
            <div className="mb-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">
              {current.error}
              <button
                className="ml-2 underline"
                onClick={() => {
                  setResult(null);
                  setRetry((n) => n + 1);
                }}
              >
                Try again
              </button>
            </div>
          )}
          {syncError && <p role="alert" className="workflow-error">{syncError}</p>}
          {activityError && <p role="alert" className="workflow-error">{activityError}</p>}
          {bagContent}
          <button
            onClick={() => setBagOpen(false)}
            className="retail-continue-shopping"
          >
            Continue shopping <ArrowRight size={15} />
          </button>
        </Modal>
      )}
      {modal?.type === "product" && (
        <Modal
          variant="product"
          title={products[modal.sku].product_name}
          onClose={() => setModal(null)}
        >
          <div className="retail-product-detail-grid">
            <ProductPhoto
              product={products[modal.sku]}
              className="aspect-square w-full rounded-md"
            />
            <div>
              <p className="retail-kicker">{products[modal.sku].category}</p>
              <h3>{products[modal.sku].product_name}</h3>
              <p className="retail-detail-price">
                {money(products[modal.sku].price)}
              </p>
              <FitEvidence product={products[modal.sku]} compact/>
              <label className="retail-detail-label">Choose your size</label>
              <div
                role="group"
                aria-label="Choose a size"
                className="retail-detail-sizes"
              >
                {SIZES.map((size) => (
                  <button
                    key={size}
                    aria-pressed={(selectedSizes[modal.sku] || "M") === size}
                    onClick={() =>
                      setSelectedSizes({ ...selectedSizes, [modal.sku]: size })
                    }
                    className={
                      (selectedSizes[modal.sku] || "M") === size ? "active" : ""
                    }
                  >
                    {size}
                  </button>
                ))}
              </div>
              <button
                onClick={() => add(modal.sku, selectedSizes[modal.sku] || "M")}
                className="retail-primary"
              >
                Add to bag <Plus size={17} />
              </button>
              <p className="retail-detail-note">
                Fit notes come from product reviews. You can review your choices
                before checkout.
              </p>
            </div>
          </div>
        </Modal>
      )}
      {modal?.type === "fit" && (
        <Modal title="Fit recommendation" onClose={() => {if(!fitPending)setModal(null);}}>
          <div className="flex items-center gap-3">
            <ProductPhoto
              product={products[modal.sku]}
              className="h-20 w-16 shrink-0 rounded-lg"
            />
            <h3 className="text-sm font-semibold">
              {products[modal.sku].product_name}
            </h3>
          </div>
          <FitEvidence product={products[modal.sku]}/>
          {modalBracketed&&<div className="fit-offer-banner"><Tag size={22}/><div><strong>₹50 off when you keep one size</strong><p>Use the fit notes to choose the size that suits you. {profile.isGuest?"Sign in to claim the offer.":"Choose below to apply the discount to this order."}</p></div></div>}
          {modalBracketed&&<FitSizeSuggestion product={products[modal.sku]} availableSizes={cart.filter(item=>item.sku_id===modal.sku).map(item=>item.size)} pending={fitPending} onChoose={size=>keepGuidedSize(modal.sku,size)}/>}
          {modalBracketed&&<details className="fit-offer-rules"><summary>Offer details</summary><p>One ₹50 discount per order, valid for 24 hours after your choice. The selected product must remain in your bag in only that size. Adding another size removes the discount while both are in the bag. Fit is not guaranteed; keeping both sizes is always allowed.</p></details>}
          {fitError&&<p role="alert" className="workflow-error">{fitError}</p>}
          <div className="mt-5 flex flex-wrap gap-2">
            {profile.isGuest&&modalBracketed ? <button className="retail-primary" onClick={()=>keepGuidedSize(modal.sku,cart.find(item=>item.sku_id===modal.sku).size)}>Sign in to unlock ₹50 <ArrowRight size={15}/></button> : cart.filter(item=>item.sku_id===modal.sku).map(item=><button key={item.size} disabled={fitPending} onClick={()=>keepGuidedSize(modal.sku,item.size)} className="fit-keep-size">{fitPending?"Applying your choice…":`Keep size ${item.size}`}{modalBracketed&&!fitPending&&<span>Save ₹50</span>}</button>)}
          </div>
          <button
            disabled={fitPending}
            onClick={() => {
              trackDecision("kept_choices", modal.sku);
              setDismissed([...dismissed, modal.sku]);
              setModal(null);
              setBagOpen(true);
            }}
            className="mt-4 text-sm text-slate-500"
          >
            Keep my current choices
          </button>
        </Modal>
      )}
      {modal?.type === "order-confirmed" && <Modal title="Your project order is saved" onClose={()=>setModal(null)}><div className="workflow-confirmation"><Check size={32}/><h3>Order {modal.order.id.slice(0,8).toUpperCase()}</h3><p>{money(modal.order.total)} · {modal.order.status}</p>{modal.order.discount>0&&<p className="fit-order-saving">₹50 fit guidance discount included</p>}<p>Merchant can now mark this order delivered. You can then record returns from your order history, which updates your account profile.</p>{!modal.order.analysis_available&&<p className="workflow-error">The model was unavailable; your order was still saved.</p>}<button className="retail-primary" onClick={()=>{setModal(null);setCustomerPage("orders");resetScroll();}}>View my orders <ArrowRight size={16}/></button></div></Modal>}
      {modal?.type === "checkout" && (
        <Modal title="Review your checkout" onClose={() => setModal(null)}>
          <ul className="divide-y divide-slate-100">
            {cart.map((i) => (
              <li
                key={`${i.sku_id}-${i.size}`}
                className="flex items-start justify-between gap-3 py-3 text-sm"
              >
                <ProductPhoto
                  product={products[i.sku_id]}
                  className="h-16 w-12 shrink-0 rounded-lg"
                />
                <span className="min-w-0 flex-1">
                  {products[i.sku_id].product_name}
                  <span className="mt-1 block text-xs text-slate-500">
                    Size {i.size} · Qty {i.quantity}
                  </span>
                </span>
                <span className="shrink-0">
                  {money(products[i.sku_id].price * i.quantity)}
                </span>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex justify-between border-t border-slate-200 pt-4 font-semibold">
            <span>Subtotal</span>
            <span>{money(subtotal)}</span>
          </div>
          {discount>0&&<div className="fit-discount-summary"><span><Tag size={15}/>Fit guidance discount</span><strong>−{money(discount)}</strong></div>}
          <div className="fit-grand-total"><span>Order total</span><strong>{money(total)}</strong></div>
          {bracketedSku&&discount===0&&<div className="fit-checkout-offer"><strong>You could save ₹50 on this order</strong><p>Choose one size of {products[bracketedSku].product_name} using the fit guidance. {products[bracketedSku].top_fit_note}</p><FitSizeSuggestion product={products[bracketedSku]} availableSizes={cart.filter(item=>item.sku_id===bracketedSku).map(item=>item.size)} pending={fitPending} onChoose={size=>keepGuidedSize(bracketedSku,size)}/><button onClick={()=>{trackDecision("viewed",bracketedSku);setFitError("");setModal({type:"fit",sku:bracketedSku});}}>Review fit recommendation <ArrowRight size={14}/></button></div>}
          {!quote&&!priceError&&<p role="status" className="fit-price-status">Verifying your checkout total…</p>}
          {priceError&&<p role="alert" className="workflow-error">{priceError}<button onClick={()=>setPriceRetry(value=>value+1)}>Retry price check</button></p>}
          <p className="mt-4 rounded-lg bg-slate-50 p-3 text-xs leading-relaxed text-slate-500">
            Saves a project order for return-risk testing. No payment is collected and no shipment is created.
          </p>
          {orderError && <p role="alert" className="workflow-error">{orderError}</p>}
          <button
            disabled={orderPending || !quote}
            onClick={placeProjectOrder}
            className="mt-5 flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-3 text-sm font-semibold text-white"
          >
            <Check size={17} />
            {orderPending ? "Saving order…" : "Place project order"}
          </button>
        </Modal>
      )}
    </div>
  );
}
