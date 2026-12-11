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

## Development login and owner provisioning

Development login is disabled by default. It requires `APP_ENV=development` (or `dev`) and `DEV_LOGIN_ENABLED=true`. It serves active customer accounts only. Authenticated API requests use the session cookie. Send the `ak_csrf` cookie value as `X-CSRF-Token` for writes. Provision an owner account through the protected management command:

```powershell
python -m app.cli create-admin owner@example.com --name "Shop Owner"
```

Google OAuth and email OTP routes still need to be configured/implemented for production sign-in. Do not expose development login or use it for production.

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

Figma design access was not available in this workspace. The implementation follows the supplied specifications and brand tokens, with semantic fallback category artwork. Replace category and product images from the admin integrations when Figma exports are available.
