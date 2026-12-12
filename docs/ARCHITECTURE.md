# Architecture

## Runtime

The application is a monorepo with a React/Vite frontend and FastAPI backend. MySQL is the development and deployment database. SQLite remains available for isolated tests.

## Backend boundaries

- `app/main.py`: composition root and REST routes
- `app/db/models.py`: normalized SQLAlchemy persistence
- `app/db/session.py`: engine, session and database dependency
- `app/core/config.py`: environment configuration
- `app/core/security.py`: session and OTP primitives

Currency is stored as integer paise and inventory quantities are exact integer base units. Reservations are separate from physical stock.

## Frontend

The frontend uses React Router, Zustand, i18next and TanStack-ready API boundaries. Bilingual UI defaults to Hindi and stores the locale locally.

## Authentication

Production authentication should use verified Google OIDC or six-digit email OTP. The development login endpoint is for local implementation only and must remain disabled outside development.

## Inventory

Available stock is calculated as sellable stock minus active reservations. Checkout reserves stock atomically. Fulfilment deducts physical stock and settles its order's reservation. The MySQL engine uses READ COMMITTED, and checkout locks product rows in ID order and locks the store settings row for delivery capacity.
