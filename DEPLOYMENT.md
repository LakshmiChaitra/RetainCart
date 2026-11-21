# Deploy Retain Cart

The root Dockerfile serves React, product photos and FastAPI at one HTTPS address. The model and catalog CSV are bundled. Accounts, bags, evaluations, guidance events, orders and returns are database-backed.

## Hosting configuration

1. Sign in to Render with GitHub and grant its GitHub App access to `LakshmiChaitra/RetainCart`. Organization approval may be required.
2. Create a Blueprint using `render.yaml` on `main`. Both the web service and PostgreSQL database are declared Free in Singapore; no paid plan or disk is created.
3. The Blueprint connects `DATABASE_URL` to the private connection string of `retain-cart-db`. The application normalizes provider PostgreSQL URLs to the installed psycopg 3 driver. External database connections are blocked. The Blueprint provisions separate test Customer and Merchant identifiers and asks Render to generate their random passwords in private runtime environment variables. Retrieve those passwords from the service environment settings; never commit them. The `.local` addresses are sign-in identifiers, not mail destinations.
4. Keep `COOKIE_SECURE=1` on HTTPS (the Docker default). Requests and API share an origin; no frontend API URL is necessary. Set `ALLOWED_ORIGINS` only if a separate approved frontend origin is needed.
5. Confirm the selected plan, deploy, wait for `/health`, and open the generated address. Validate customer registration/sign-in, saved bag, fit guidance, project order, merchant delivery, customer return and history-driven predictions. Restart the service and confirm records survive before relying on hosted persistence.

SQLite is suitable for the local project workflow. A Free web container's filesystem is ephemeral, so its default SQLite file is unsuitable for hosted account/order persistence. The user approved the Free PostgreSQL preview, which expires 30 days after creation. It preserves data across application restarts until it expires. Export important project data before expiry; any paid upgrade requires separate approval. A hosting/database provider may require owner sign-in or plan approval. No public deployment is claimed until the hosted workflow is verified.

This private deployment copy was populated at the user’s explicit request from the reviewed team code. Team-source attribution is preserved in README.md. Keep the repository private; connect Render only to this repository.

## Runtime and scope

The service uses one worker, CPU-only XGBoost and native TreeSHAP. Free web services may sleep and have memory limits. Validate resource use on the actual host. Do not attach payment methods or upgrade plans without the owner's authorization.

This is an internship decision-support application. Project orders do not charge or ship; customer return outcomes and merchant deliveries are manually recorded. Email verification, password recovery, payment processing, shipping integration, causal intervention validation and production operational hardening are outside this implementation. Use test credentials and project data during review.

## Local deployment-shaped check

Build `frontend-ui` with `npm ci` and `npm run build`. From `backend-api`, set `FRONTEND_DIST` to the absolute frontend `dist` directory, `AUTO_INIT_DATABASE=1`, and a local SQLite `DATABASE_URL`; start Uvicorn. Verify HTML, photos, `/health` and authenticated API routes share the same origin. For local HTTP, set `COOKIE_SECURE=0`.

A Docker engine is required to run the actual container locally. Use `docker build -t retain-cart .`; inject database and bootstrap variables using an untracked environment file when running the container.
