# Codex takeover · 11 December 2026

## Repository and handoff

- Repository root is `D:\Projects\apna kirana`. The active branch is `dev` at `b3d63fa` (Initial project upload), tracking `origin/dev`. Local `dev`, `preprod`, `main` and their cached remote refs all point to this commit, with zero ahead/behind in each comparison. GitHub was unreachable during a read-only remote check, so current remote refs, issues and PRs could not be verified.
- Initial tracked edits were `.env.example`, `backend/app/core/config.py`, `docker-compose.yml` and `frontend/src/App.tsx`. `backend/tests/test_config.py` was untracked. Nothing was staged. These edits strengthen placeholder secret checks and Compose health checks and improve catalogue loading, checkout form, localization and owner screen states. The single commit does not identify their exact authorship or chronology.
- Requirements come from [the original handoff](chat-handoff/START_HERE.md), including its PRD, architecture, business rules, design references and audit checklist. Reviewed the [independent audit](AUDIT_REPORT.md), [proposed architecture](ARCHITECTURE.md), [database notes](DATABASE.md), [implementation plan](IMPLEMENTATION_PLAN.md), [Figma handoff](FIGMA_HANDOFF.md) and both READMEs. Several documents describe an earlier snapshot. This takeover uses the current source and tests for implementation claims.

## Current implementation

- React and TypeScript in Vite with React Router, Zustand, i18next, Lucide and CSS. TanStack Query, Tailwind, React Hook Form, Zod and Leaflet are dependencies. Their presence alone does not establish feature integration. The customer storefront, guest cart, basic checkout and owner shell are present. The original Figma reference and the earlier direct five-frame design review remain applicable. This backend repair requires no design changes.
- FastAPI with Pydantic and synchronous SQLAlchemy. SQLite is the local default and PostgreSQL is the Compose target. Alembic has one initial revision, which also branches for older prototype schemas. Startup no longer creates or seeds tables. Reference and demo seeds are explicit CLI commands. The API now has revocable session cookies, a CSRF check, address CRUD and a store settings and delivery quote API. Some endpoints still use earlier handler logic alongside newer models and schemas.
- Docker Compose provides persistent DB/uploads, loopback frontend access in development and a production Nginx TLS override. CI builds the frontend and runs backend tests, but its hand-written dependency list omits backend manifest dependencies such as `email-validator`. No configured E2E suite was found.
- Confirmed gaps include legacy bearer authorization surviving the cookie migration, development login lacking an existing-account role guard, cookie cart edit failures, checkout omitting mandatory new order fields and ignoring delivery quotes during placement, and unguarded stock writes and order transitions. Owner payment, delivery and inventory flows remain incomplete. See [bug tracker](BUG_TRACKER.md).

## Baseline before takeover edits

| Check | Result |
|---|---|
| Git | `dev`, no staged edits, pre-existing working-tree changes listed above |
| Local services | No listeners observed on usual frontend, API, PostgreSQL or Compose frontend ports |
| Backend dependencies | `pip check` passed in existing Python 3.10.11 venv. Declared project minimum is 3.11 |
| Backend tests | 6 passed, 2 failed on isolated SQLite. Old tests submitted a removed role field and expected the old bearer-token response |
| Migration and backend startup | Fresh disposable file-backed SQLite upgraded to `0001_initial`; explicit reference seed and ASGI startup passed health, readiness and 22 categories |
| Frontend dependencies and build | `npm ls --depth=0` and `npm run build` (TypeScript + Vite, temporary output) passed on Node 20.18.0 |
| Frontend lint | Blocked by missing Windows/Oxlint native and WASM bindings in the installed tree |
| PostgreSQL and deployment | Docker CLI present but daemon pipe unavailable. Existing DB/volumes were excluded; prototype upgrade and production deployment remain unverified |

## Priorities

1. **Immediate** · Complete the server-side session transition and enforce customer-only development login. Regress CSRF, revocation, owner denial, cart ownership and guest-to-customer merge. Repair CI's test dependency setup.
2. **Next** · Reconnect checkout to typed order and reservation models, apply delivery quotes, enforce order-scoped transactional stock settlement and test retries and races against PostgreSQL.
3. **Then** · Complete payment and delivery integrity and owner workflows, verify migration paths and full browser journeys, then address lower-priority responsive and localization gaps.

Production still needs implemented and configured Google OIDC/email OTP, TLS certificates and deployment secrets, plus verified PostgreSQL backup/restore. Storage and map integration remain incomplete. No production or persistent data was used.

## Initial fix outcome

AK-001 and AK-002 are verified in [the bug tracker](BUG_TRACKER.md). The backend suite passed 15 tests and local HTTP smoke passed through the Vite proxy. The smoke reproduced AK-004 on a fresh database: checkout returned 500 because the order insert omitted the required request fingerprint. The order was rolled back and the cart remained intact. The original development server ports and the local PostgreSQL port became occupied during the session, so the HTTP smoke used separate temporary ports and a disposable SQLite file. Changes remain uncommitted on `dev`.
