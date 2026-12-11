# Apna Kirana development progress

**11 December 2026 · Bug-fixing phase · `dev` at `b3d63fa`**

## MySQL transition · 11 December 2026

- MySQL is the default for local development, Compose and CI. This user-approved change supersedes the PostgreSQL target in the original handoff. MySQL 9.1.0 on Windows was verified with InnoDB and `utf8mb4`. Compose and CI configure MySQL 8.4.
- Fresh upgrade, schema comparison, downgrade and re-upgrade passed on a disposable MySQL instance. The same 20 backend tests passed on MySQL and SQLite, including checkout persistence, stock conflict rollback, customer-scoped replay, cancellation, fulfilment and manual receipts.
- Headless Chrome passed the Hindi/English storefront, search, guest cart, quantity editing, development sign-in, checkout and order history against MySQL. The storefront fit at 320, 360, 390, 430, 768, 1024 and 1440 CSS px. One of two competing checkouts succeeded for the last unit. A checkout competing with a physical sale also produced one success and one stock conflict. Owner settings and a partial cash receipt passed API smoke.
- Frontend type checking and build passed. Lint ran with six existing React warnings and zero errors. Production Compose configuration validation passed. Container startup and remote CI remain unverified. Real Android, verified OAuth/email sign-in, refunds and full owner delivery workflows remain open.
- Persistent data was excluded from testing and no SQLite or PostgreSQL records were imported. The running local MySQL service was left intact. Local setup for the persistent shop database is in [README.md](../README.md).

## Earlier takeover baseline

## Current state

- Existing implementation includes the bilingual storefront, database categories, guest and customer carts, address CRUD, a scheduling quote, owner UI shell, session cookies, manual-payment scaffolding and an Alembic baseline. Fresh SQLite migration, reference seed and API readiness were verified.
- Verified the first takeover fixes for customer-only development sign-in, revocable cookie authorization, cart editing and guest merge. Owner provisioning now revokes sessions from a customer account when it is promoted.
- Aligned backend package discovery and CI dependency installation with the documented editable install. The clean dependency install and remote CI run remain pending.
- Checkout placement still fails on fresh migrated schema, and transactional inventory, verified sign-in, owner intake/delivery/payment and production verification are outstanding. Track defects in [BUG_TRACKER.md](BUG_TRACKER.md) and refer to [CODEX_TAKEOVER.md](CODEX_TAKEOVER.md) for the baseline.

## Verification and blockers

- Backend regression suite passed 15 tests on disposable SQLite. Vite-proxied HTTP smoke covered development login and cart add/edit/remove using a separate migrated SQLite database.
- Frontend TypeScript and Vite build passed. Oxlint could not load the installed platform binding. Browser rendering and Android device testing remain outstanding.
- The merged production Compose configuration passed quiet validation with synthetic configuration. Docker runtime was unavailable. Existing local listeners were left alone, and no existing PostgreSQL database was used. PostgreSQL concurrency, legacy migration compatibility and runtime deployment remain open.
- Production requires verified Google OIDC and email OTP, TLS certificates, deployment secrets and backup/restore verification. Package index and GitHub access were unavailable during this session.
- Next development task is the checkout and inventory transaction, starting with the reproducible schema mismatch and ending with PostgreSQL race and rollback tests.
