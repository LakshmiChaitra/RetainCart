# Retain Cart local application

Retain Cart connects customer shopping to merchant return-risk decisions. Customers have authenticated accounts, saved bags, optional fit guidance, project orders and recorded returns. Merchants sign in separately to inspect saved cart checks, explanations, orders and observed outcomes. Roles are enforced by the API.

## Run locally

Use Python 3.12 with `backend-api/requirements-runtime.txt`, and Node with `npm ci` in `frontend-ui`. Existing local environment: `.demo-venv`.

In `backend-api`, create an ignored `.env` containing merchant bootstrap email, name and a unique password of at least 12 characters:

- `BOOTSTRAP_MERCHANT_EMAIL`
- `BOOTSTRAP_MERCHANT_NAME`
- `BOOTSTRAP_MERCHANT_PASSWORD`

Optional matching `BOOTSTRAP_CUSTOMER_*` variables provision a testing customer. Customers may also register through the interface. Bootstrap creates missing accounts; it does not reset existing passwords. Never commit credentials, sessions or database files.

Start the API from `backend-api`:

```sh
AUTO_INIT_DATABASE=1 DATABASE_URL=sqlite:///./retaincart-demo.db ../.demo-venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8088
```

On this Mac, prefix the command with `DYLD_LIBRARY_PATH=../.demo-venv/lib/python3.12/site-packages/sklearn/.dylibs` if the native OpenMP library is needed.

Start Vite from `frontend-ui`:

```sh
npm run dev -- --host 127.0.0.1 --port 5180 --strictPort
```

Open http://127.0.0.1:5180/. Vite proxies `/api` to 8088, preserving same-origin HTTP-only session cookies. Do not set an external API URL for the standard local setup.

## Demonstration flow

1. Sign in as Customer; search products, choose sizes and add them to the bag. Refreshing or signing back in restores the saved bag.
2. Multiple sizes may trigger optional fit guidance. Keep one size or retain the current choices; guidance events are saved.
3. Review checkout and place a project order. Prices are calculated by the server, repeat submissions use an idempotency key, and model unavailability does not prevent order creation.
4. Sign in with the Merchant account. Review saved activity and mark the order delivered.
5. Sign back in as Customer, open Orders & returns and record a return with quantity and reason. Only delivered items count toward account return history.
6. Account mode derives the next prediction's history on the server. A customer without completed history uses a 15% prior. The editable Customer simulator remains available as an explicitly simulated scenario; its value cannot override recorded history in account mode.
7. Merchant sees recorded orders, returns, guidance actions and recent cart checks. Select a saved cart to inspect its current model predictions and native TreeSHAP explanations.

Project checkout collects no payment and initiates no shipment. Outcomes are manually recorded for the internship workflow. Training cart outcomes are synthetic; recorded application activity does not establish model accuracy or causal profit uplift.

## Economics and assets

Expected contribution uses `P - C - F - p(P + R - V)`, accounting for refunds and inventory recovery. Defaults: outbound fulfilment F=0, return handling R=220 INR, recovered value V=unit cost. Configure `OUTBOUND_FULFILMENT_FEE`, `INVENTORY_RECOVERY_RATE`, `REVERSE_SHIPPING_FEE` and `RESTOCKING_REFURBISHMENT_LOSS` for validated economics. Intervention effectiveness and incentive default to zero, so no assumed protection benefit is applied.

Twelve storefront prices/costs match the backend SKU CSV. Product photos are illustrative generated assets; provenance is recorded in `frontend-ui/PRODUCT_IMAGES.json`. Risk scores and SHAP explanations appear only in Merchant; shopper guidance remains optional.

## Verification

Run frontend `npm run build` and `npm run lint`. From `backend-api`, run `../.demo-venv/bin/python -m pytest tests -q` with the local runtime environment above. Seventeen tests cover model/API compatibility, return-state economics, account permissions, isolated bags, immutable evaluations, order idempotency, delivery/return authorization, history-derived predictions and checkout during model failure.

Hosting instructions are in `DEPLOYMENT.md`. Local SQLite persists across local restarts; deployment storage must be configured explicitly.

## Store connection preview

Customer opens directly for guest browsing. Account sign-in remains required for saved orders and recorded returns; the guest bag is merged with the saved bag after customer sign-in. Switching from a Merchant session to Customer opens the storefront without granting Merchant access to a customer account. Returning to Merchant restores the existing Merchant session when it is still valid.

Connections is available in both workspaces. Open the Myntra-style sandbox, change the sample shopper history or size combination, and run a cart check. The sample fashion bag renders optional fit guidance based on the real project API response; Merchant also sees the returned probability and threshold. Changes invalidate previous results. The preview creates no order and sends nothing to Myntra. Integration sandbox evaluations are excluded from persisted customer cart-check activity; the isolation and changed predictions for one/two sizes are tested.

No external store is connected. Myntra partner integration documentation is at https://mmip.myntrainfo.com/. A live store requires approved credentials, catalog mapping, completed-order data, and a supported way to embed guidance in that store's checkout. This preview is independent and does not imply Myntra endorsement or access to its customer checkout.

## Local review: comparison and fit evidence

The Merchant introduction now explains the workflow and links to Cart comparison and Connections. Cart comparison is a separate sample cart: check the original M/L selection, choose one size or both, and compare immutable API snapshots with the same SKU and simulated history. Merchant sees per-item predicted risk, expected returned units (sum of item probabilities), cart value and expected contribution. Customer sees the cart selection/value comparison without merchant risk scores. Keeping both preserves identical inputs and should give identical model output. Changing the sample product/history resets the current comparison. The last five completed walkthrough choices are scoped to the account and stored only in browser sessionStorage; they do not enter order/return statistics.

Fit information now identifies the summary as generated from aggregated dataset signals. No review quotes, review counts, confidence levels or measurement charts are invented. Display garments/images remain illustrative, so the panel explicitly states that the dataset fit signal is not independently validated against the photographed garment.

Connections separates the built-in project storefront, Myntra-style sandbox and external access requirements. The built-in card checks `/health`, reports backend/model status and allows a manual retry. This health status does not assert an external store connection. These refinements were reviewed locally before Git publication. Deployment remains a separate step.

## Single-size recommendation and ₹50 fit offer

A customer's bag and checkout now show a size-guidance offer whenever the same product appears in different sizes, independently of the model threshold or availability. Customers can enter their usual size for a clearly qualified starting-point suggestion from the existing aggregate fit note. Guidance is not a guarantee of fit. Keeping both sizes remains available.

A signed-in customer earns a single-use ₹50 order discount after choosing one size through the guidance. The server verifies the saved multi-size cart, updates it to the chosen size and issues a 24-hour offer. Checkout revalidates that the product is still present in only that size. Other sizes remove eligibility while present; ordinary cart removal does not create an offer. Discounts are capped at ₹50 per order, never supplied as a trusted client amount, and redemption is atomic. The frontend sends its reviewed total, so a changed or expired offer requires another review rather than silently placing a higher-priced order.

New offer and order-discount tables are additive; existing order schemas and records are preserved. Receipts and Merchant activity show applied fit discounts. The order stores the discounted total and a separate immutable discount record. Model telemetry still uses catalog-price economics; applied discounts are recorded separately and are not evidence of prevented returns or profit uplift. Project checkout continues to collect no payment or create a shipment.
