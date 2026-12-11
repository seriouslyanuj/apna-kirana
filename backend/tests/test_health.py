from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_categories_are_seeded():
    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    assert len(response.json()) == 22


def test_guest_cart_persists_across_add_and_read_requests():
    products = client.get("/api/v1/products").json()
    product_id = products[0]["id"]

    first_add = client.post(
        "/api/v1/cart/items",
        json={"product_id": product_id, "quantity": 1},
    )
    assert first_add.status_code == 200
    guest_key = first_add.json()["guest_key"]
    headers = {"X-Guest-Key": guest_key}

    second_add = client.post(
        "/api/v1/cart/items",
        json={"product_id": product_id, "quantity": 1},
        headers=headers,
    )
    assert second_add.status_code == 200

    cart = client.get("/api/v1/cart", headers=headers)
    assert cart.status_code == 200
    assert len(cart.json()["items"]) == 1
    assert cart.json()["items"][0]["quantity"] == 2

    login = client.post(
        "/api/v1/auth/dev-login",
        json={"email": f"{uuid4()}@example.com", "role": "customer", "guest_key": guest_key},
    )
    assert login.status_code == 200
    auth_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    authenticated_cart = client.get("/api/v1/cart", headers=auth_headers)
    assert authenticated_cart.json()["items"][0]["quantity"] == 2

    item_id = authenticated_cart.json()["items"][0]["id"]
    updated = client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 3},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["quantity"] == 3

    removed = client.delete(f"/api/v1/cart/items/{item_id}", headers=auth_headers)
    assert removed.status_code == 200
    assert client.get("/api/v1/cart", headers=auth_headers).json()["items"] == []


def test_duplicate_customer_phone_returns_conflict():
    first = client.post(
        "/api/v1/auth/dev-login",
        json={"email": f"{uuid4()}@example.com", "role": "customer"},
    ).json()
    second = client.post(
        "/api/v1/auth/dev-login",
        json={"email": f"{uuid4()}@example.com", "role": "customer"},
    ).json()
    phone = "9" + str(uuid4().int)[-9:]
    first_profile = client.patch(
        "/api/v1/users/me",
        json={"phone": phone},
        headers={"Authorization": f"Bearer {first['access_token']}"},
    )
    assert first_profile.status_code == 200

    duplicate_profile = client.patch(
        "/api/v1/users/me",
        json={"phone": phone},
        headers={"Authorization": f"Bearer {second['access_token']}"},
    )
    assert duplicate_profile.status_code == 409
