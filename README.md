# Apna Kirana / अपना किराना

Apna Kirana is a bilingual hyperlocal grocery e-commerce application for a village grocery store.

## Start locally

Backend uses MySQL. In your local MySQL instance, create the `apna_kirana` database with `utf8mb4` and grant a dedicated application account access to that database only. The account needs DDL permissions for Alembic and read/write permissions for the app. Keep credentials in the ignored root `.env` file.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
if (!(Test-Path ..\.env)) { Copy-Item ..\.env.example ..\.env }
# Set MYSQL_HOST, MYSQL_PORT, MYSQL_DATABASE, MYSQL_USER and MYSQL_PASSWORD as needed.
# Remove any obsolete DATABASE_URL override to use the MySQL settings.
# Local-only demo sign-in must be explicitly opted in:
# Set DEV_LOGIN_ENABLED=true in the copied .env file.
alembic upgrade head
python -m app.cli seed-categories
# Optional disposable demo catalogue:
python -m app.cli seed-demo
python -m uvicorn app.main:app --reload --port 8000
```

Frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

Application startup expects a migrated database. The first migration creates the schema in an empty MySQL database. SQLite remains available for isolated tests through a `DATABASE_URL=sqlite://...` override. To run the same backend tests against MySQL, migrate a dedicated schema named `apna_kirana_test`, set `APNA_TEST_MYSQL_URL` to its SQLAlchemy URL with `charset=utf8mb4`, then run `python -m pytest` from `backend/`. Tests roll back their fixture data.

Changing the connection creates no copy of data from an earlier SQLite or PostgreSQL database. For a database containing real records, keep a backup and validate a separate data import before moving traffic. An existing Compose PostgreSQL volume is separate from the new MySQL volume.

## Google sign-in for local development

1. In Google Cloud Console, open Google Auth Platform. Set up Branding and Audience, then add your account as a test user if the app is in Testing.
2. Create a **Web application** OAuth client. Under **Authorized redirect URIs**, add exactly `http://localhost:8000/api/v1/auth/google/callback`. The flow uses a backend code exchange, so it requires no browser-side Google client script.
3. In the ignored root `.env`, fill `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` and `GOOGLE_REDIRECT_URI`. Use `APP_BASE_URL=http://localhost:8000` and `FRONTEND_URL=http://localhost:5173`. Leave `DEV_LOGIN_ENABLED=false` when testing Google. Keep both development URLs on `localhost`.
4. From `backend/`, run `python -m alembic upgrade head` on the intended development database before restarting the backend. Open `http://localhost:5173/login` and choose **Sign in with Google**. Try adding an item before signing in, then verify it appears in the signed-in cart.
5. For staging, register its exact HTTPS callback with a separate client. Use the same hostname for the frontend and callback, inject the credentials into the service, and verify sign-in and logout through the deployed proxy.

Use a Google account whose email has no existing local account when testing first sign-in. The app will not attach Google to an existing account based on matching email. For a new owner, sign in with Google as a customer first, run the owner provisioning command below for that verified account, and then sign in again. Existing unlinked accounts need a separate verified linking flow.

## Development login and owner provisioning

Development login is disabled by default. It requires `APP_ENV=development` (or `dev`) and `DEV_LOGIN_ENABLED=true`. It serves active customer accounts only. Authenticated API requests use the session cookie. Send the `ak_csrf` cookie value as `X-CSRF-Token` for writes. Provision an owner account through the protected management command:

```powershell
python -m app.cli create-admin owner@example.com --name "Shop Owner"
```

Google sign-in requires environment-specific credentials and live verification. Passwordless email can run alongside Google when authenticated SMTP is configured.

## Email sign-in and notifications

Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` and `SMTP_USE_TLS=true` in the local `.env` or preproduction secrets. Use the sender address approved by your SMTP provider. Port 465 uses TLS from connection start. Other ports use STARTTLS. Restart the backend and check that `/api/v1/auth/providers` reports `email: true` before testing with a controlled inbox.

To send order notifications too, enable `EMAIL_NOTIFICATIONS_ENABLED=true` and run `python -m app.cli send-notifications --watch` from `backend/` as a separate worker. Save SMTP credentials in the environment used by both processes. The worker retries temporary failures. Order placement, status updates and payments complete independently of mail delivery.

## Browser regression tests

After installing frontend dependencies, install the backend browser extra and Chromium, then run the suite from the repository root.

```powershell
python -m pip install './backend[browser]'
python -m playwright install chromium
python -m pytest e2e
```

The suite starts its own Vite and FastAPI instances and migrates a disposable SQLite database. Set `APNA_BROWSER_EXECUTABLE` to use an installed Chrome binary. The map test uses local fixture tiles. To enable the optional checkout and address map in a deployment, set `VITE_APNA_MAP_TILE_URL` and `VITE_APNA_MAP_ATTRIBUTION` in the frontend environment before building. Manual landmark and PIN entry and permission-based GPS are available independently of the tile provider.

## Production deployment

Set strong `APP_SECRET_KEY` and `MYSQL_PASSWORD` values, and provide HTTPS `APP_BASE_URL`/`FRONTEND_URL`. Install TLS certificate files at `certs/fullchain.pem` and `certs/privkey.pem`, then run:

```powershell
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

The production backend refuses the development secret, demo login, and non-HTTPS base URLs. Port 80 redirects to HTTPS. MySQL 8.4 runs on the private Compose network with a persistent `mysql_data` volume.

## Key files

- API documentation: http://localhost:8000/docs
- Frontend routes in `frontend/src/App.tsx`
- Backend application in `backend/app/main.py`
- SQLAlchemy models in `backend/app/db/models.py`
- Docker configuration in `docker-compose.yml`

## Figma assets

The storefront includes the original Figma category illustrations and supports shop-specific product images. See the [original Figma reference](docs/chat-handoff/docs/FIGMA_HANDOFF.md).

For current findings and release checks, see the [codebase audit](docs/CODEBASE_AUDIT_2026-12-18.md).
