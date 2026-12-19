# Apna Kirana development progress

**11 December 2026 · Bug-fixing phase · `dev` at `b3d63fa`**

## Google sign-in

Implemented the Google authorization-code flow with PKCE, one-time browser-bound state, verified ID tokens, a permanent Google subject binding, and the existing revocable session cookie. Customer carts merge after sign-in. Existing accounts are not linked just because email matches. The local configuration and owner provisioning steps are in [README.md](../README.md#google-sign-in-for-local-development).

All 29 backend tests passed on disposable SQLite and MySQL 9.1. Alembic upgrade, rollback to the preceding revision, re-upgrade and schema comparison passed on both. Chrome passed the mocked Google redirect, session cookie and guest cart transfer. The callback code was absent from Uvicorn access logs. The frontend build passed, with six existing lint warnings. Live Google sign-in still needs the local OAuth client configuration and a manual consent pass. SMTP and email OTP remain pending.

The local OAuth client was subsequently configured. A Google-shaped token exchange reproduced the live sign-in failure because JWT verification did not receive the accompanying access token for the signed `at_hash` claim. The verifier now checks the token pair, and the regression tests cover both a matching and a mismatched hash. The suite passed 30 tests on isolated SQLite. The live retry still needs confirmation.

On 12 December, the user confirmed Google sign-in on local MySQL after revision `0002_google_login` was applied. The account menu and profile page now show verified session details. The [frontend audit](FRONTEND_AUDIT.md) records the browser verification and the open customer and owner workflows.

Follow-up Chrome checks verified icons and accessible names, desktop hover and Escape, touch portrait, profile wrapping, role-specific links, retry after a session-load error and profile removal at sign-out. Short landscape, search focus, page language, image fallbacks and other open UI defects are tracked in the [non-functional audit](FRONTEND_AUDIT.md#non-functional-browser-checks) and [UI fix plan](UI_FIX_PLAN.md#non-functional-release-checks). Signed-in responses used synthetic profiles. Physical Android, TalkBack, browser zoom, full contrast and throttled performance are pending.

## Frontend and owner workflows · 12 December 2026

- Fixed the account panel in short landscape, focus styling in search, localized page language and navigation label, broken product photos, language control size, tab branding and sign-out routing. Added a desktop Cart count and restored the original Figma category illustrations. Added search aliases and pagination, customer profile and saved address editing, and separate quote and order placement. Order details retain the delivery window and recover a lost placement response using the same order key after reload.
- Implemented owner category and catalogue editing, product photo uploads, restock and shop sale, packing, batch selection by delivery date, manual stop order, dispatch and close, and cash and UPI receipts, refunds and reconciliation. Added opt-in SMTP email OTP and queued order notifications. Verified OTP expiry, retry cap and single use, and a recoverable notification failure with simulated mail.
- Backend suite passed 33 tests on disposable SQLite and 33 on disposable MySQL 9.1. MySQL fresh upgrade, schema comparison, downgrade to `0002_google_login` and re-upgrade passed. Local development MySQL advanced to `0007_email_notifications`. The product, user and order counts matched before and after migration. The development API was restarted and no test records were written to the local shop schema.
- Frontend type checking, production build, lint and five Chrome Playwright scenarios passed. Tests covered desktop, tablet, narrow portrait and short landscape, the email verification screen, and a seeded owner and customer journey through upload, restock/sale, guest merge, GPS denial, map pin selection with fixture tiles, quote review, checkout recovery after reload, receipts, UPI collection/refund, dispatch, close-out and reconciliation. The live MySQL-backed storefront served all 22 category illustrations without horizontal overflow at 320, 390, 768 and 1440 px. The remote CI run remains pending.
- Lot/expiry stock tracking and rescheduling a failed stop into a later batch remain open. Real Android, TalkBack, browser zoom, slow networks, full contrast, a live map provider, SMTP mail and OCI preproduction still require environment verification. The local browser suite uses fixtures and does not send real email.

## Three roles and Shopkeeper refunds · 19 December 2026

- Admin handles staff and audit access, Shopkeeper runs catalogue, inventory, delivery, and payments, and Customer retains access to their own shopping records. Staff roles use verified Google accounts. Changes to staff access revoke existing sessions and record the actor and affected account.
- Shopkeeper can prepare a receipt-linked cash or UPI refund, recover it after reload, and confirm the actual payout. Duplicate UPI payout references are rejected. A confirmed refund reduces the adjusted order total and leaves inventory and delivery status independent. Admin can review refunds and daily collection totals.
- Fresh MySQL migration and upgrade from the actual `0007_email_notifications` code passed on disposable databases. The upgrade preserved synthetic order and payment history, reassigned the legacy shop operator, and revoked its old session. Local development MySQL advanced to `0009_audited_refunds` with 49 existing products and the original user, order, and payment counts preserved.
- Provisioned the first local Admin after a real Google sign-in. Verified the bootstrap audit record and revocation of the earlier session. The first Shopkeeper still needs to be enrolled through Staff management.
- All 40 backend tests passed on both SQLite and disposable MySQL. Frontend lint, production build, and six Chrome scenarios passed. Browser checks covered Admin staff grant/revoke, separate Shopkeeper and Customer sessions, and refund confirmation, review, and collection summaries. OCI and live payments remain outside this verification.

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
