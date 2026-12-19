# Apna Kirana codebase audit

**18 December 2026 · `dev` at `0676dc0` · clean working tree at start**

## Release assessment

The storefront, ordering, inventory, delivery, and payment flows are implemented and pass their local regression suites. **Use the current build for controlled preproduction testing. Fix the P1 findings before accepting live orders.** The main gaps concern the integrity of a reviewed checkout, duplicate owner operations after a lost response, delivery state enforcement, and safe upgrades from earlier schemas.

This audit covers tracked application code, schema migrations, tests, infrastructure, and relevant documentation. It uses the [product requirements](chat-handoff/docs/PRD.md), [business rules](chat-handoff/docs/BUSINESS_RULES.md), and [acceptance checklist](chat-handoff/docs/AUDIT_CHECKLIST.md). The [independent baseline audit](AUDIT_REPORT.md) and [frontend audit](FRONTEND_AUDIT.md) retain historical evidence. The locally cached `origin/preprod` and `origin/main` refs both pointed to `b3d63fa`. Remote CI status and OCI deployment state were outside the local evidence.

## Verification performed

| Check | Result |
|---|---|
| Backend regression suite | 33 passed on disposable SQLite and 33 passed on an isolated MySQL 9.1 instance. The local Python runtime was 3.10.11. CI and the backend container target Python 3.11. |
| Migrations | `alembic upgrade head` and `alembic check` passed on fresh MySQL. A separate SQLite probe showed that `upgrade 0001_initial` creates tables and columns introduced in revisions 0002–0007. See P1-07. |
| Frontend build and lint | Both passed with installed dependencies. The build reports about 128 kB gzip for the entry JS and 45 kB gzip for the separately loaded map JS. |
| npm advisories | The production dependency audit reported zero advisories. The full audit reported critical Vite and moderate esbuild development-tool advisories. See P1-10. |
| Browser workflows | Five Playwright tests passed in local Chrome with an isolated database and fixture providers. Cases cover the guest-to-customer flow, photo upload, stock changes, checkout review and recovery, map selection, delivery, receipts, refunds, and reconciliation. Additional Chrome probes reproduced P1-01 and P1-02 with intercepted API responses and synthetic addresses and orders. |
| Targeted API tests | Disposable SQLite probes reproduced a lost cart increment, duplicate UPI receipts, unreviewed placement, unassigned dispatch, failed-stop reassignment rejection, changed packing instructions, a reversed delivery window, and server errors on specific PATCH requests. The cart concurrency probe used independent connections. |
| Compose | The merged configuration resolved with synthetic values. The Docker daemon pipe was unavailable for a container runtime check. |
| Credentials | Git ignore, index, and locally available pathname history checks confirmed that the active Google OAuth JSON, root `.env`, and frontend `.env.local` were excluded. A Git search for obvious Google client-secret and private-key patterns produced no matches. These checks used filenames and patterns and did not read local secrets. |

Live Google, SMTP, map providers, OCI, backup restoration, physical Android, TalkBack, and throttled-network performance still need verification. This pass includes an npm advisory scan. A Python dependency advisory scan remains pending. Synthetic test data was isolated from the shop database.

## P0 · Critical

No P0 finding was established by the reviewed source and executed checks.

## P1 · High

### P1-01 · A delayed GPS result can overwrite another saved address

**Reproduced in Chrome with synthetic data.** Start GPS on saved address A, switch to saved address B, and let the first result arrive. When Review is clicked, the browser sends a PATCH for address B with address A’s fields and coordinates. The GPS callback outlives its address editor and writes to the shared checkout draft even after the component is keyed to a new address. The address-book editor has the same callback pattern. [GPS callback](../frontend/src/App.tsx#L733) · [checkout PATCH](../frontend/src/App.tsx#L849) · [address selector](../frontend/src/App.tsx#L938) · [address-book editor](../frontend/src/App.tsx#L1071)

Bind the result to the address selection and request generation. Ignore results when the editor closes or the selection changes. Add a delayed-GPS regression for both checkout and the address book. Assert that address B keeps its original fields and receives no write from A.

### P1-02 · A lost response followed by reload can duplicate an owner operation

**Reproduced in Chrome and the API.** After a simulated lost collection response and reload, submitting the same collection generated a different operation key. Two requests with distinct keys and the same synthetic UPI reference then both recorded a receipt in a disposable database. The key lives in the form component and is cleared by reload or navigation. Refund and stock forms use the same pattern. A genuinely committed first request may therefore be recorded again when enough balance or stock remains. [Owner operation key](../frontend/src/OwnerPortal.tsx#L113) · [stock form](../frontend/src/OwnerPortal.tsx#L280) · [payment form](../frontend/src/OwnerPortal.tsx#L305) · [receipt endpoint](../backend/app/main.py#L1222) · [refund endpoint](../backend/app/main.py#L1252)

Persist an unresolved operation and its key before submitting, with owner and target scoping. On return, show whether the original operation committed before accepting another. Add a business rule for deduplicating reliable UPI references. Test timeout after commit, reload, and retry for a receipt, a refund, and a stock adjustment.

### P1-03 · Checkout review is optional at the API and does not bind the address

**Missing quote reproduced on disposable SQLite. Address binding gap confirmed in source.** `expected_quote` is optional, so the placement API can create an order without a reviewed quote. When a quote is present, the comparison covers pricing and scheduling fields. The address snapshot is taken from the saved address at placement time. An edit to the same address after review can therefore change the destination without changing the quoted amount or window. [Request schema](../backend/app/schemas.py#L128) · [quote response](../backend/app/main.py#L849) · [placement and snapshot](../backend/app/main.py#L995)

Require a server-issued quote or equivalent authenticated digest for new placements. Bind customer, cart lines, address revision or canonical snapshot, prices and promised window. Keep retries of previously committed orders compatible. Test missing quote, address edits with unchanged pricing, price changes, expired quotes, and idempotent replay.

### P1-04 · The owner cannot inspect order lines before packing

**Confirmed in the API and owner UI.** The owner order view shows the order number, status, date, and amounts. Its API supplies no line items. The picking list appears only after the owner creates a batch. Batch creation requires orders to be marked ready for delivery already. [Owner Orders UI](../frontend/src/OwnerPortal.tsx#L377) · [owner orders API](../backend/app/main.py#L1136) · [batch eligibility](../backend/app/main.py#L1291) · [picking list](../frontend/src/OwnerPortal.tsx#L425)

Expose an owner-only order detail with ordered quantities, SKU and pack size before the packing action. Verify that the owner can select, pack, and print each order using the app from the moment the order is received.

### P1-05 · Delivery state can bypass dispatch rules and failed stops cannot be redelivered

**Reproduced on disposable SQLite.** The status endpoint checks for a started batch only when an assignment exists. An unassigned order can move to `OUT_FOR_DELIVERY` and then `DELIVERED`. The batch start check also admits past dates. After a failed stop moved through `RESCHEDULED` and `READY_FOR_DELIVERY`, the replacement batch returned 409 and the reservation stayed active. The model allows one lifetime batch assignment and the planner excludes any previous assignment. [Order transitions](../backend/app/main.py#L1125) · [dispatch guard](../backend/app/main.py#L1176) · [batch planner and start](../backend/app/main.py#L1278) · [assignment constraint](../backend/app/db/models.py#L323)

Require a valid active assignment for dispatch, with an explicit policy for past promises and after-closing operation. Store historical attempts separately from the active assignment. Make redelivery and cancellation explicit for failed stops. Verify dispatch denial before batch start, one active assignment, redelivery in a later batch, and one stock settlement across attempts.

### P1-06 · Editing a stocked SKU can change the unit already reserved or purchased

**Reproduced on disposable SQLite.** Editing a reserved SKU from `1 piece` to `5 kg` changed the existing order’s picking list to `5 kg`. Stock, cart, and reservations continue to count the same product ID. Order lines snapshot name, quantity and price, while the picking list reads the current pack size and unit from the product table. [Product update](../backend/app/main.py#L649) · [order item model](../backend/app/db/models.py#L185) · [picking query](../backend/app/main.py#L1370)

Require a new variant/SKU or an explicit, audited stock conversion when changing the unit of existing stock. Snapshot SKU, pack and unit in the order line. Test a product edit after a reservation and confirm the original order still prints and settles the original item.

### P1-07 · Fresh database checks can hide failures upgrading existing data

**Reproduced with an isolated SQLite schema.** The baseline migration calls current ORM metadata, so a database at revision 0001 already contains later tables and columns. Later migrations conditionally skip existing objects. The CI fresh-upgrade check can pass without testing the data transitions that an existing shop needs. The legacy branch also uses SQLite-style payment key concatenation. MySQL normally interprets `||` as logical OR. Some legacy order snapshots are added as nullable columns while receipt and delivery readers deserialize the snapshot directly. [Baseline migration](../backend/alembic/versions/0001_initial_schema.py#L19) · [conditional revision](../backend/alembic/versions/0002_google_login.py#L12) · [receipt reader](../backend/app/main.py#L1067) · [delivery reader](../backend/app/main.py#L1364) · [MySQL operator reference](https://dev.mysql.com/doc/refman/8.4/en/logical-operators.html)

Add a frozen prior-release schema fixture with representative order, payment, and reservation rows. Exercise each upgrade from that fixture in MySQL CI. Add explicit legacy backfill or a controlled migration path for older records and verify their receipts and fulfilment. Preserve the published migration chain and use forward corrective revisions for existing deployments.

### P1-08 · Cart mutations use inconsistent locking across tabs and sign-in

**Lost update reproduced on disposable SQLite.** Two independent requests each successfully added one unit. The cart went from one unit to two instead of three. Cart writes read quantity and then update or insert without the consistent lock protocol used by checkout. Incoming guest rows are read and merged under a different locking pattern from live cart edits. The corresponding MySQL races still need an independent-connection test. [Guest merge](../backend/app/main.py#L232) · [cart mutation handlers](../backend/app/main.py#L907) · [checkout locks](../backend/app/main.py#L988) · [cart constraints](../backend/app/db/models.py#L143)

Use one cart ownership and locking protocol across mutation, merge and checkout. Handle expected uniqueness conflicts with retries or an atomic update. Run independent MySQL connections against concurrent adds, checkout versus cart mutation, and sign-in merge versus guest mutation.

### P1-09 · Compose omits email configuration and collapses per-client OTP limits

**Environment omission confirmed in resolved Compose. Proxy behavior confirmed in deployed source and Uvicorn defaults.** The Compose backend receives Google credentials but no SMTP settings or notification toggle. There is also no worker service. If SMTP is enabled by a separate override, the OTP limits use the ASGI peer IP. The Nginx container forwards the visitor IP, and the Uvicorn command leaves the trust list at its loopback default, so the backend would count different visitors against the Nginx peer’s shared limit. [Compose backend environment](../docker-compose.yml#L19) · [production override](../docker-compose.prod.yml#L1) · [OTP limits](../backend/app/main.py#L266) · [Nginx proxy](../frontend/nginx.production.conf#L31) · [Uvicorn trust rules](https://uvicorn.dev/settings/#http)

If email is in the release scope, wire the SMTP variables and worker, configure trust for the actual ingress, and verify client separation and real mail on preproduction. Keep the backend private and test that client-supplied forwarding headers cannot change the identity seen by rate limiting. A Google-only preproduction pilot can exercise the other flows while email remains disabled.

### P1-10 · The Vite version is affected if the development server is exposed to the network

**Confirmed by the npm advisory scan.** The locked Vite 5.4.19 and esbuild 0.21.5 versions are in reported affected ranges. The critical Vite advisory applies to explicitly network-exposed development servers. The project scripts and current configuration use Vite’s local default, the E2E server binds loopback, and the production image copies the build into Nginx. Treat this as a development-environment blocker before LAN testing. [Vite version](../frontend/package.json#L36) · [Vite config](../frontend/vite.config.ts#L5) · [production image](../frontend/Dockerfile#L1) · [Vite advisory](https://github.com/advisories/GHSA-p4f5-76q4-ffq7) · [esbuild advisory](https://github.com/evanw/esbuild/security/advisories/GHSA-67mh-4wv8-2f99)

Upgrade Vite and compatible plugins to a supported patched release, regenerate the lockfile, and rerun `npm audit`, build, lint, and the browser suite. Keep this checkout’s development server on loopback until that upgrade is complete.

## P2 · Medium

| ID | Finding and evidence | Fix and verification |
|---|---|---|
| P2-01 | **Required PATCH fields accept null and schedules lack cross-field validation.** Disposable API probes returned 500 for a null address village and null closing time. A reversed delivery window was accepted and saved with an order. [Schemas](../backend/app/schemas.py#L113) · [address write](../backend/app/main.py#L731) · [settings write](../backend/app/main.py#L804) | Reject explicit null for required fields, trim and validate names and places, and validate schedule relationships under a documented overnight-window policy. Verify invalid input returns 4xx without changing persisted state. |
| P2-02 | **Refund balance and batch close policies are incomplete.** A delivered, fully refunded test order displayed `REFUNDED` with the original total outstanding. A batch can close when stop states are terminal with no collection reconciliation or failed-stop disposition. [Outstanding calculation](../backend/app/main.py#L1136) · [payment and refund](../backend/app/main.py#L1222) · [batch close](../backend/app/main.py#L1340) | Define when a refund is a payment reversal or a credit that reduces the amount owed. Make that choice auditable. Verify delivered-unpaid, partial return, full credit, and balanced close-out separately. |
| P2-03 | **Inventory coverage stops at single-SKU adjustments.** The available routes adjust one integer SKU at a time. Atomic purchase receipts with supplier/invoice, lot/expiry and FEFO, multi-line physical sales, shared loose-goods base quantities and owner ledger history remain incomplete. [Stock adjustment](../backend/app/main.py#L663) · [offline sale models](../backend/app/db/models.py#L214) | Implement transactional purchase and sale records linked to ledger entries. Exercise partial failure, duplicate receipt, expiry, and concurrent physical sale against online reservations. |
| P2-04 | **Hindi, saved addresses, and map accessibility are incomplete.** The header switch persists in the browser while backend order and notification text follows profile locale. API messages and unit labels can remain English in Hindi mode. The address form omits supported fields such as label, hamlet, district and state, and the map pin depends on a pointer. [Language switch](../frontend/src/App.tsx#L246) · [saved locale on profile](../frontend/src/App.tsx#L985) · [API errors](../frontend/src/App.tsx#L153) · [units](../frontend/src/OwnerPortal.tsx#L180) · [address schema](../backend/app/schemas.py#L97) · [map input](../frontend/src/AddressMap.tsx#L6) | Persist the signed-in language at the time of switching, translate API error codes and units, expose rural fields progressively, and provide an accessible coordinate alternative if tiles or pointer input are unavailable. Verify on physical Android and TalkBack. |
| P2-05 | **Container builds drop map settings and health checks miss database outages.** The frontend image excludes `.env*` and passes no Vite tile variables at build time. Compose uses `/health`, which can remain green while MySQL is unavailable. [Docker context](../frontend/.dockerignore#L3) · [frontend build](../frontend/Dockerfile#L1) · [Compose health check](../docker-compose.yml#L40) · [readiness route](../backend/app/main.py#L166) | Wire public map build inputs, use database readiness for dependent services, and run an OCI-equivalent container smoke test with HTTPS. Verify map selection and simulate a database outage. |
| P2-06 | **Deployment, recovery and dependency controls are incomplete.** Docker and CI use the end-of-life Node 20 build line. Backend dependencies resolve without version bounds or a lockfile. CI exercises Python/npm and Chromium directly, while database and photos persist on local VM volumes without a checked-in tested restore procedure. [CI](../.github/workflows/ci.yml#L23) · [frontend image](../frontend/Dockerfile#L1) · [backend dependency list](../backend/pyproject.toml#L9) · [Compose volumes](../docker-compose.yml#L56) · [Node.js release status](https://nodejs.org/en/about/previous-releases) | Move to a supported Node LTS, pin the backend build inputs, smoke-test the actual images, and rehearse restoration of database and media from an off-VM backup. Match local verification to CI’s Python version. |
| P2-07 | **Search, owner lists, and notification operations need limits and visibility.** Product pagination is optional at the API and search uses substring scans. Owner catalogue and order responses fetch all records. The outbox stops retrying after eight attempts with no terminal-failure view or alert. Performance at representative data volume is unverified. [Product query](../backend/app/main.py#L537) · [owner catalogue](../backend/app/main.py#L602) · [owner orders](../backend/app/main.py#L1136) · [outbox claims](../backend/app/core/notifications.py#L37) | Bound list sizes, test indexing with representative data, and expose dead-letter counts and authorized retry. Measure slow-network page loads and queue behavior with an unavailable mail provider. |
| P2-08 | **Long product names push cart controls off a narrow mobile screen.** With a valid unbroken product name at a 320 CSS px viewport, Chrome measured a 623 px document width and the quantity increment button overflowed. [Cart layout](../frontend/src/App.css#L72) · [cart row](../frontend/src/App.tsx#L583) | Let the name column shrink and wrap while preserving usable quantity controls. Cover long Hindi and Latin text at 320 px and browser zoom. |

## P3 · Low

- **Setup documentation has drifted.** `.env.example` labels Google and SMTP as planned and lists map and routing keys the app never reads. The older OCI plan evaluates non-SQL systems, while the current repository and CI run MySQL. The README says original category art is unavailable despite the checked-in illustration sheet. Update the setup and date historical decisions. [Environment template](../.env.example#L17) · [current map key](../frontend/src/App.tsx#L11) · [OCI plan](OCI_IMPLEMENTATION_PLAN.md#L7) · [README artwork section](../README.md#L96)
- **Core application modules combine many domains.** `main.py`, `App.tsx`, and `OwnerPortal.tsx` combine unrelated routes, state and UI. Separate business services and UI features as the associated regressions are added, keeping endpoint contracts stable. [API entry point](../backend/app/main.py#L103) · [storefront entry point](../frontend/src/App.tsx#L1) · [owner entry point](../frontend/src/OwnerPortal.tsx#L1)

## Requirements coverage

| Handoff checks | Status on this revision | Evidence and remaining scope |
|---|---|---|
| A01–A02 · Roles and identity | Partial | Session revocation, owner/customer separation, OAuth token/state and OTP retry are covered by local tests. Live OCI sign-in and email ingress remain to be verified. |
| A03–A06 · Locale, responsive UI, Figma assets and photos | Partial | Playwright covers responsive samples, illustrated categories and product photo upload. Full locale coverage, physical Android and TalkBack remain. |
| A07–A09 · Stock and checkout | Partial | Tests cover adjustment, reservation, repeat placement and quote changes. Add mixed MySQL concurrency tests, stock-lot coverage, stable variant snapshots and mandatory quote binding. |
| A10–A11 · Address and delivery schedule | Partial | Manual landmark, GPS-denial and fixture map selection work. The GPS race, validation, real tiles, and cutoff/capacity boundary cases remain. |
| A12–A14 · Packing, orders and delivery | Partial | Tested a packed batch, dispatch, delivery and stock settlement. Close the packing information, dispatch enforcement and failed-stop retry gaps. |
| A15–A16 · Payments, reporting and settings | Partial | Tested partial UPI, cash refund and daily totals. Durable owner operation retries, credit policy and richer inventory/sales reports remain. |
| A17–A18 · Notifications and privacy | Partial | Fixture mail verifies OTP and worker retry. Credential paths are excluded. Verify ingress and delivery on OCI, and review private-data retention and cache rules against the actual reverse proxy. |
| A19–A20 · Performance and rollout | Partial | Build, lint, local browser, MySQL and fresh migrations passed. OCI container runtime, data-bearing upgrades, restore and representative slow-network performance remain unverified. |

## Remediation order

1. Patch the development toolchain before LAN testing. Prevent address corruption and duplicate owner writes, and require a quote bound to the order destination and contents.
2. Make packing and delivery enforceable. Provide order lines before packing, immutable pack snapshots, and a verified failed-stop workflow.
3. Build the data-bearing MySQL upgrade and concurrency tests. Exercise the actual production images and restore the database and media in OCI preproduction.
4. Verify the enabled identity and map providers over HTTPS and repeat the complete Hindi and English journeys, including a physical Android device, before promoting `preprod` to `main`.
