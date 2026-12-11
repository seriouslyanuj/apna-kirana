import sys
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import cli
from app.core.config import settings
from app.db.models import User
from app.main import app


def test_development_login_issues_revocable_customer_session():
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/dev-login",
            json={"email": f"{uuid4()}@example.com"},
        )

        assert response.status_code == 200
        assert response.json()["user"]["role"] == "customer"
        assert "ak_session" in client.cookies
        assert client.get("/api/v1/auth/me").status_code == 200

        csrf = client.cookies.get("ak_csrf")
        unsafe_without_csrf = client.patch(
            "/api/v1/users/me",
            json={"full_name": "Test Customer"},
        )
        assert unsafe_without_csrf.status_code == 403

        logout = client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": csrf},
        )
        assert logout.status_code == 200
        assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(("role", "active"), [("admin", True), ("customer", False)])
def test_development_sign_in_is_for_active_customers_only(isolated_database, role, active):
    email = f"{uuid4()}@example.com"
    with isolated_database() as db:
        db.add(User(email=email, role=role, is_active=active))
        db.commit()

    with TestClient(app) as client:
        response = client.post("/api/v1/auth/dev-login", json={"email": email})
        assert response.status_code == 403
        assert "ak_session" not in client.cookies
        assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(("environment", "enabled"), [("preprod", True), ("development", False)])
def test_development_sign_in_requires_development_environment_and_opt_in(monkeypatch, environment, enabled):
    monkeypatch.setattr(settings, "app_env", environment)
    monkeypatch.setattr(settings, "dev_login_enabled", enabled)
    with TestClient(app) as client:
        response = client.post("/api/v1/auth/dev-login", json={"email": f"{uuid4()}@example.com"})
        assert response.status_code == 404
        assert "ak_session" not in client.cookies


def test_owner_provisioning_revokes_existing_customer_session(monkeypatch, isolated_database):
    email = f"{uuid4()}@example.com"
    with TestClient(app) as client:
        assert client.post("/api/v1/auth/dev-login", json={"email": email}).status_code == 200
        assert client.get("/api/v1/auth/me").json()["role"] == "customer"

        monkeypatch.setattr(cli, "SessionLocal", isolated_database)
        monkeypatch.setattr(sys, "argv", ["apna-kirana", "create-admin", email])
        cli.main()

        assert client.get("/api/v1/auth/me").status_code == 401
