# Independent audit checklist

Record commit/branch, working tree state, scope, tools and commands, environment and limitations. Review existing PRD, progress, migrations, API contracts, tests and source. No edits to application code on initial audit. No real payment, production data mutations, secret disclosure or external cost. Use isolated local/test DB and mocked external providers. Do not run destructive commands. If another agent is editing, audit a stable snapshot/commit or record that results may be stale.

| ID | Verify | Evidence/test expected |
|---|---|---|
| A01 | Guest vs CUSTOMER vs ADMIN, protected backend routes | Cross-account/role/IDOR denial tests |
| A02 | OAuth and email OTP, mandatory unverified phone | State/linking/expiry/retry/single-use/phone tests |
| A03 | Hindi/English all UI incl owner | Locale coverage, no state loss, translated validation/status |
| A04 | Mobile Chrome, tablet/laptop | 320–1920 viewport, keyboard, zoom, real-device test status |
| A05 | Figma fidelity and 22 illustrated categories/8 featured | Actual assets, DB-backed category selection and controls |
| A06 | Product photo and quantity | Upload actual bytes, preview, one variant quantity 20, invalid file denial |
| A07 | Restock/variants/loose goods | No duplicates, unit conversion, receipt retry, expiry |
| A08 | Physical and online inventory | Race test checkout vs checkout and offline sale; ledger invariants |
| A09 | Cart/checkout | Server pricing, merge, invalid stock, idempotency, reservation rollback |
| A10 | Address/map | HTTPS, permission denial, rural landmark fallback, privacy/access control |
| A11 | Serviceability and scheduling | Zones, fees, cutoff boundary, holidays, capacity, timezone |
| A12 | Order state/history | Legal transitions, cancellation release, immutable snapshots |
| A13 | Consolidated delivery | Packed-only batch, duplicate prevention, manual start, sequence, failures |
| A14 | Hindi owner mobile delivery | Call/map links, large actions, status persistence, no fake tracking |
| A15 | Manual payment and refunds | Partial receipt, over-refund/duplicate prevention, independent statuses |
| A16 | Reports and settings | Real persisted metrics, correct cost/revenue/collection, config changes |
| A17 | Notifications | Outbox, retry, localization, no SMS/WhatsApp live integration |
| A18 | Security/privacy | CSRF, cookies, CORS, upload validation, logs/cache, secrets, DB exposure |
| A19 | Performance/PWA | Images, lazy load, slow network, safe offline and no fake success |
| A20 | Deployment and maintainability | Build/lint/typecheck, migration up/down where safe, CI, health, backup/restore |

For each finding: P0 critical / P1 high / P2 medium / P3 low, file:line, reproducible evidence, impact, fix, regression test. Distinguish confirmed issue, suspected issue, not tested, and external blocker. Requirements traceability matrix: ID, requirement, pass/partial/fail/not verified, implementation refs, test refs/results, gap. Never infer working behavior just from endpoint/model/UI existence. Save report in docs/AUDIT_REPORT.md (or agreed alternate to preserve existing reports). Include prioritized remediation for Copilot and re-audit criteria.
