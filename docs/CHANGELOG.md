# Apna Kirana changelog

## Unreleased · 11 December 2026

- Changed the default database and container service to MySQL. Added MySQL migration and backend test runs to CI and kept SQLite available for isolated tests.
- Repaired checkout persistence, customer-scoped replay, and order-linked reservation settlement. Existing SQLite and PostgreSQL data requires a separately verified import.

- Restricted demo sign-in to opted-in development environments and active customers. Protected routes now use revocable cookie sessions, and customer sessions are revoked on owner promotion.
- Fixed cookie-authenticated cart editing, aggregate add limits and merging overlapping guest/customer cart items. Added ownership and session regression coverage.
- Aligned the CI backend install with the project manifest and limited Python package discovery to application modules.
- Added takeover documentation, a bug tracker and development progress. No database migration was required for this change.
