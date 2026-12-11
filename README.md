# Apna Kirana / अपना किराना

Apna Kirana is a bilingual hyperlocal grocery e-commerce application for a village grocery store.

## Start locally

Backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
Copy-Item ..\.env.example ..\.env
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

The backend uses SQLite by default. Application startup does not create schema or seed demonstration products. Apply migrations and seed the reference categories explicitly; demo products are an optional development-only command.

## Development login and owner provisioning

Development login is disabled by default and is available only in non-production after setting `DEV_LOGIN_ENABLED=true`. It creates customer sessions only. Provision an owner account through the protected management command:

```powershell
python -m app.cli create-admin owner@example.com --name "Shop Owner"
```

Google OAuth and email OTP routes still need to be configured/implemented for production sign-in. Do not expose development login or use it for production.

## Production deployment

Set strong `APP_SECRET_KEY` and `POSTGRES_PASSWORD` values, set `APP_ENV=production`, and provide HTTPS `APP_BASE_URL`/`FRONTEND_URL`. Install TLS certificate files at `certs/fullchain.pem` and `certs/privkey.pem`, then run:

```powershell
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

The production backend refuses the development secret, demo login, and non-HTTPS base URLs. Port 80 redirects to HTTPS; PostgreSQL is not published.

## Key files

- API documentation: http://localhost:8000/docs
- Frontend routes in `frontend/src/App.tsx`
- Backend application in `backend/app/main.py`
- SQLAlchemy models in `backend/app/db/models.py`
- Docker configuration in `docker-compose.yml`

## Figma assets

Figma design access was not available in this workspace. The implementation follows the supplied specifications and brand tokens, with semantic fallback category artwork. Replace category and product images from the admin integrations when Figma exports are available.
