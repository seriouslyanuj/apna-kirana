# Implementation plan

## Completed in the MVP foundation

- React/Vite bilingual responsive storefront
- FastAPI backend with REST, seed data and OpenAPI
- SQLAlchemy models for users, catalogue, cart, orders, payments and delivery
- SQLite development mode and PostgreSQL configuration
- Mandatory mobile-number profile update
- Guest cart and authenticated checkout reservation flow
- Manual payment recording and delivery batch API
- Owner and customer screens
- Docker-ready environment template

## Integration work before public launch

1. Configure Google OIDC and SMTP email OTP.
2. Add provider-specific image uploads and actual image validation/compression.
3. Complete inventory ledger, purchase receipts and physical sales.
4. Add database migrations and PostgreSQL production schema.
5. Complete route guards and production cookie sessions.
6. Add automated Playwright and backend concurrency tests.
7. Export Figma illustrations or replace fallback artwork.
8. Configure HTTPS, backup, restore and Nginx.
