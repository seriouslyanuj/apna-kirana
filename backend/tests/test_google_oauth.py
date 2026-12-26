from base64 import urlsafe_b64encode
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from jose import jwk, jwt
from sqlalchemy import update

from app.core import google_oauth
from app.core.config import settings
from app.db.models import GoogleIdentity, GoogleLoginAttempt, User
from app.main import app, token_digest


@pytest.fixture
def google_config(monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "local-test-client")
    monkeypatch.setattr(settings, "google_client_secret", "synthetic")
    monkeypatch.setattr(settings, "frontend_url", "http://localhost:5173")
    monkeypatch.setattr(settings, "google_redirect_uri", "http://localhost:8000/api/v1/auth/google/callback")


def start_login(client, guest_key=None):
    payload = {"guest_key": guest_key} if guest_key else {}
    response = client.post("/api/v1/auth/google/start", json=payload)
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"]
    parsed = urlsplit(response.json()["authorization_url"])
    assert parsed.hostname == "accounts.google.com"
    query = parse_qs(parsed.query)
    assert query["code_challenge_method"] == ["S256"]
    assert query["redirect_uri"] == [settings.google_redirect_uri]
    return query["state"][0]


def callback(client, state):
    return client.get(
        "/api/v1/auth/google/callback", params={"state": state, "code": "synthetic-callback-code"},
        follow_redirects=False,
    )


def test_google_creates_customer_merges_cart_and_accepts_same_subject_on_return(google_config, monkeypatch):
    monkeypatch.setattr(google_oauth, "verified_profile", lambda *_: ("google-subject", "google@example.com", "Shop Customer"))
    with TestClient(app, base_url="http://localhost:8000") as client:
        product_id = client.get("/api/v1/products").json()[0]["id"]
        guest = client.post("/api/v1/cart/items", json={"product_id": product_id}).json()["guest_key"]
        state = start_login(client, guest)
        response = callback(client, state)
        assert response.headers["location"] == "http://localhost:5173/checkout"
        user = client.get("/api/v1/auth/me").json()
        assert user["role"] == "customer"
        assert client.get("/api/v1/cart").json()["items"][0]["quantity"] == 1
        assert callback(client, state).headers["location"].endswith("?google=failed")

        client.cookies.clear()
        assert client.post("/api/v1/auth/dev-login", json={"email": "google@example.com"}).status_code == 403
        monkeypatch.setattr(google_oauth, "verified_profile", lambda *_: ("google-subject", "renamed@example.com", None))
        assert callback(client, start_login(client)).headers["location"].endswith("/checkout")
        assert client.get("/api/v1/auth/me").json()["id"] == user["id"]


def test_google_does_not_link_an_existing_account_by_email(google_config, monkeypatch, isolated_database):
    with isolated_database() as db:
        db.add(User(email="existing@example.com", role="admin"))
        db.commit()
    monkeypatch.setattr(google_oauth, "verified_profile", lambda *_: ("new-google-subject", "existing@example.com", None))
    with TestClient(app, base_url="http://localhost:8000") as client:
        assert callback(client, start_login(client)).headers["location"].endswith("?google=account")
        assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize(("role", "destination"), [("admin", "/admin"), ("shopkeeper", "/shopkeeper")])
def test_google_staff_redirect_uses_persisted_role(google_config, monkeypatch, isolated_database, role, destination):
    subject, email = "verified-staff-subject", "verified-staff@example.com"
    with isolated_database() as db:
        user = User(email=email, role=role)
        db.add(user)
        db.flush()
        db.add(GoogleIdentity(subject=token_digest(subject), user_id=user.id))
        db.commit()
    monkeypatch.setattr(google_oauth, "verified_profile", lambda *_: (subject, email, None))
    with TestClient(app, base_url="http://localhost:8000") as client:
        assert callback(client, start_login(client)).headers["location"] == settings.frontend_url + destination
        assert client.get("/api/v1/auth/me").json()["role"] == role


def test_google_requires_original_browser_and_unexpired_state(google_config, monkeypatch, isolated_database):
    def unexpected_exchange(*_):
        pytest.fail("Invalid OAuth attempts must not reach Google")

    monkeypatch.setattr(google_oauth, "verified_profile", unexpected_exchange)
    with TestClient(app, base_url="http://localhost:8000") as client:
        with TestClient(app, base_url="http://localhost:8000") as other:
            state = start_login(client)
            start_login(other)
            assert callback(other, state).headers["location"].endswith("?google=failed")
        with isolated_database() as db:
            db.execute(update(GoogleLoginAttempt).values(expires_at=datetime.utcnow() - timedelta(seconds=1)))
            db.commit()
        assert callback(client, state).headers["location"].endswith("?google=failed")


@pytest.mark.parametrize(("overrides", "valid"), [
    ({}, True),
    ({"email_verified": False}, False),
    ({"nonce": "different"}, False),
    ({"aud": "other-client"}, False),
    ({"iss": "https://other.example"}, False),
    ({"exp": 1}, False),
    ({"at_hash": "different"}, False),
])
def test_google_verifies_signed_id_token(google_config, monkeypatch, overrides, valid):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    public_pem = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    public_jwk = jwk.construct(public_pem, "RS256").to_dict() | {"kid": "test"}
    now = int(datetime.now(timezone.utc).timestamp())
    access_token = "synthetic-google-access-token"
    access_hash = urlsafe_b64encode(sha256(access_token.encode()).digest()[:16]).decode().rstrip("=")
    claims = {
        "sub": "google-subject", "email": "Google@example.com", "email_verified": True,
        "nonce": "expected", "iss": "https://accounts.google.com", "aud": settings.google_client_id,
        "iat": now, "exp": now + 300, "at_hash": access_hash,
    } | overrides
    token = jwt.encode(claims, private_pem, algorithm="RS256", headers={"kid": "test"})

    def handle(request):
        if str(request.url) == google_oauth.GOOGLE_TOKEN:
            assert parse_qs(request.content.decode())["code_verifier"] == ["test-verifier"]
            return httpx.Response(200, json={"id_token": token, "access_token": access_token})
        assert str(request.url) == google_oauth.GOOGLE_KEYS
        return httpx.Response(200, json={"keys": [public_jwk]})

    real_client = httpx.Client
    monkeypatch.setattr(google_oauth.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handle), **kwargs))
    if valid:
        assert google_oauth.verified_profile("code", "test-verifier", "expected") == ("google-subject", "google@example.com", None)
    else:
        with pytest.raises(google_oauth.GoogleLoginError):
            google_oauth.verified_profile("code", "test-verifier", "expected")
