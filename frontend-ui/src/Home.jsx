import { useState } from "react";
import { authApi } from "./services/api";
import { ArrowRight, ShoppingBag, Store } from "lucide-react";

export default function Home({ onEnter, initialRole = "customer", onBack, onExplore, backLabel = "Return to your signed-in account" }) {
  const [role, setRole] = useState(initialRole);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mode, setMode] = useState("login");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  async function submit(event) {
    event.preventDefault(); setPending(true); setError("");
    try {
      const user = mode === "register" ? await authApi.register({ name: name.trim(), email, password }) : await authApi.login({ email, password });
      if(user.role!==role) {setError(`This email belongs to a ${user.role} account. Select ${user.role==='merchant'?'Merchant':'Customer'} to sign in, or explore the customer storefront below.`);return;}
      await onEnter(user);
    } catch (failure) { setError(failure.message || "Could not connect. Please try again."); }
    finally { setPending(false); }
  }
  return (
    <div className="entry-page">
      <header className="entry-header">
        <span className="retail-brand">
          <span>
            <ShoppingBag size={22} />
          </span>
          Retain Cart<span className="retail-brand-dot">.</span>
        </span>
        <span>STYLE, WITH A LITTLE MORE CERTAINTY.</span>
      </header>
      <main className="entry-main">
        <section className="entry-visual entry-abstract" aria-hidden="true">
          <svg
            viewBox="0 0 600 720"
            preserveAspectRatio="xMidYMid slice"
            focusable="false"
          >
            <rect width="600" height="720" fill="#edf4fc" />
            <path
              d="M-50 720V405C-50 236 64 120 205 120s245 116 245 285v315Z"
              fill="#3675ba"
            />
            <path
              d="M147 770V398c0-110 64-185 144-185s144 75 144 185v372Z"
              fill="#a3c7e9"
            />
            <path
              d="M276 770V393c0-66 39-111 86-111s86 45 86 111v377Z"
              fill="#f5f9fe"
            />
            <path
              d="M-30 278C91 25 348 9 526 167"
              fill="none"
              stroke="#c7dced"
              strokeWidth="2"
            />
            <circle cx="490" cy="173" r="51" fill="#c3d9ed" />
          </svg>
        </section>
        <section className="entry-form-section" aria-labelledby="entry-heading">
          <div className="entry-form">
            <p className="retail-kicker">SHOP WITH CONFIDENCE. UNDERSTAND YOUR RETURNS.</p>
            <h1 id="entry-heading">{mode === "register" ? "Make it yours." : "Welcome back."}</h1>
            <p className="entry-intro">{role === "merchant" ? "Sign in to your return-risk workspace." : "Your cart, your fit profile, and your order history."}</p>
            <form onSubmit={submit}>
              <fieldset disabled={pending}><legend>Account type</legend><div className="entry-roles">
                {[{id:"customer",label:"Customer",copy:"Shop, order & track returns.",icon:ShoppingBag},{id:"merchant",label:"Merchant",copy:"Review risk & order outcomes.",icon:Store}].map(({id,label,copy,icon:Icon})=><label key={id} className={role===id?"active":""}><span className="entry-role-top"><Icon size={22}/><input type="radio" name="role" value={id} checked={role===id} onChange={()=>{setRole(id);setMode("login");setError("");}}/></span><strong>{label}</strong><span>{copy}</span></label>)}
              </div></fieldset>
              <div className="entry-auth-tabs"><button type="button" disabled={pending} aria-pressed={mode === "login"} onClick={()=>{setMode("login");setError("");}}>Sign in</button>{role === "customer" && <button type="button" disabled={pending} aria-pressed={mode === "register"} onClick={()=>{setMode("register");setError("");}}>Create account</button>}</div>
              {mode === "register" && <><label htmlFor="account-name" className="entry-name-label">Your name</label><input id="account-name" className="entry-name-input" autoComplete="name" required maxLength={80} value={name} onChange={e=>setName(e.target.value)}/></>}
              <label htmlFor="account-email" className="entry-name-label">Email address</label><input id="account-email" className="entry-name-input" type="email" autoComplete="username" placeholder="you@example.com" required maxLength={254} value={email} onChange={e=>setEmail(e.target.value)}/>
              <label htmlFor="account-password" className="entry-name-label">Password{mode === "register" && <span>At least 8 characters</span>}</label><input id="account-password" className="entry-name-input" type="password" autoComplete={mode === "register" ? "new-password" : "current-password"} required minLength={8} maxLength={128} value={password} onChange={e=>setPassword(e.target.value)}/>
              {error && <p role="alert" className="entry-auth-error">{error}</p>}
              <button type="submit" className="retail-primary" disabled={pending}>{pending ? "Connecting…" : mode === "register" ? "Create customer account" : "Sign in"}<ArrowRight size={18}/></button>
              {role === "merchant" && <p className="entry-merchant-note">Merchant accounts are provisioned by the project administrator.</p>}
            </form>
            <button type="button" className="entry-explore" onClick={onExplore}>Explore Customer without signing in <ArrowRight size={16}/></button>
            {onBack && <button className="entry-back" onClick={onBack}>{backLabel}</button>}
            <div className="entry-form-footer">
              <span>Customer & merchant views</span>
              <i />
              One connected cart
            </div>
          </div>
        </section>
      </main>
      <footer className="entry-footer">
        <strong>Retain Cart</strong>
        <span>Find your fit. Keep your choice.</span>
        <span>The everyday collection / INR</span>
      </footer>
    </div>
  );
}
