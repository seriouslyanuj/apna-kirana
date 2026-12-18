import sys
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.responses import Response

from app import cli
from app.core.config import settings
from app.db.models import GoogleIdentity, Role, User
from app.main import app, issue_session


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


@pytest.mark.parametrize(("role", "active"), [("admin", True), ("shopkeeper", True), ("customer", False)])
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


def test_admin_bootstrap_requires_verified_google_and_revokes_session(monkeypatch, isolated_database):
    email = f"{uuid4()}@example.com"
    with TestClient(app) as client:
        assert client.post("/api/v1/auth/dev-login", json={"email": email}).status_code == 200
        assert client.get("/api/v1/auth/me").json()["role"] == "customer"

        monkeypatch.setattr(cli, "SessionLocal", isolated_database)
        monkeypatch.setattr(sys, "argv", ["apna-kirana", "bootstrap-admin", email])
        with isolated_database() as db:
            if not db.scalar(select(Role.id).where(Role.name == "admin")):
                db.add(Role(name="admin"))
                db.commit()
        with pytest.raises(SystemExit) as unverified:
            cli.main()
        assert unverified.value.code == 2
        assert client.get("/api/v1/auth/me").json()["role"] == "customer"

        with isolated_database() as db:
            user_id = db.scalar(select(User.id).where(User.email == email))
            db.add(GoogleIdentity(user_id=user_id, subject=uuid4().hex))
            db.commit()
        cli.main()

        assert client.get("/api/v1/auth/me").status_code == 401
        with pytest.raises(SystemExit) as second_bootstrap:
            cli.main()
        assert second_bootstrap.value.code == 2


def set_test_session(client, isolated_database, user_id):
    response = Response()
    with isolated_database() as db:
        issue_session(db.get(User, user_id), db, response)
    for header, value in response.raw_headers:
        if header == b"set-cookie":
            name, token = value.decode().split(";", 1)[0].split("=", 1)
            client.cookies.set(name, token)
    return {"X-CSRF-Token": client.cookies["ak_csrf"]}


def test_staff_permissions_grant_revoke_and_audit(isolated_database):
    with isolated_database() as db:
        admin = User(email="test-admin@example.com", role="admin")
        candidate = User(email="test-shopkeeper@example.com")
        db.add_all((admin, candidate))
        db.flush()
        db.add(GoogleIdentity(user_id=candidate.id, subject=uuid4().hex))
        admin_id, candidate_id, candidate_email = admin.id, candidate.id, candidate.email
        db.commit()

    with TestClient(app) as admin, TestClient(app) as shopkeeper:
        admin_headers = set_test_session(admin, isolated_database, admin_id)
        customer_headers = set_test_session(shopkeeper, isolated_database, candidate_id)
        assert shopkeeper.get("/api/v1/cart").status_code == 200
        assert shopkeeper.get("/api/v1/shopkeeper/products").status_code == 403
        assert shopkeeper.post("/api/v1/admin/staff/shopkeepers", headers=customer_headers, json={"email": candidate_email}).status_code == 403
        for path in ("/api/v1/shopkeeper/products", "/api/v1/admin/products", "/api/v1/cart", "/api/v1/orders"):
            assert admin.get(path).status_code == 403
        assert admin.get("/api/v1/admin/staff").status_code == 200
        assert admin.post("/api/v1/admin/staff/shopkeepers", headers=admin_headers, json={"email": "absent@example.com"}).status_code == 404

        grant_path = "/api/v1/admin/staff/shopkeepers"
        granted = admin.post(grant_path, headers=admin_headers, json={"email": candidate_email})
        assert granted.status_code == 200 and granted.json()["role"] == "shopkeeper"
        assert shopkeeper.get("/api/v1/auth/me").status_code == 401
        staff_headers = set_test_session(shopkeeper, isolated_database, candidate_id)
        assert shopkeeper.get("/api/v1/shopkeeper/products").status_code == 200
        assert shopkeeper.get("/api/v1/admin/products").status_code == 200
        for path in ("/api/v1/admin/staff", "/api/v1/admin/audit", "/api/v1/cart", "/api/v1/orders", "/api/v1/users/me/addresses"):
            assert shopkeeper.get(path).status_code == 403
        assert shopkeeper.post(grant_path, headers=staff_headers, json={"email": "absent@example.com"}).status_code == 403
        assert admin.delete(f"{grant_path}/{admin_id}", headers=admin_headers).status_code == 404
        assert admin.delete(f"{grant_path}/{candidate_id}", headers=admin_headers).status_code == 200
        assert shopkeeper.get("/api/v1/auth/me").status_code == 401
        set_test_session(shopkeeper, isolated_database, candidate_id)
        assert shopkeeper.get("/api/v1/auth/me").json()["role"] == "customer"

        events = admin.get("/api/v1/admin/audit").json()
        assert [(entry["event"], entry["actor_id"], entry["subject_id"]) for entry in events] == [
            ("SHOPKEEPER_REVOKED", admin_id, candidate_id), ("SHOPKEEPER_GRANTED", admin_id, candidate_id),
        ]
