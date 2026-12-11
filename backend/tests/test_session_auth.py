from uuid import uuid4

from fastapi.testclient import TestClient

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
