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
        json={"email": f"{uuid4()}@example.com", "guest_key": guest_key},
    )
    assert login.status_code == 200
    auth_headers = {"X-CSRF-Token": client.cookies["ak_csrf"]}
    authenticated_cart = client.get("/api/v1/cart")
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
    assert client.get("/api/v1/cart").json()["items"] == []


def test_guest_cart_merge_with_existing_customer_cart():
    guest = TestClient(app)
    first_product, second_product, *_ = guest.get("/api/v1/products").json()
    email = f"{uuid4()}@example.com"
    assert client.post("/api/v1/auth/dev-login", json={"email": email}).status_code == 200
    csrf = {"X-CSRF-Token": client.cookies["ak_csrf"]}
    assert client.post("/api/v1/cart/items", json={"product_id": first_product["id"]}, headers=csrf).status_code == 200
    guest_cart = guest.post("/api/v1/cart/items", json={"product_id": first_product["id"]})
    assert guest_cart.status_code == 200
    key = guest_cart.json()["guest_key"]
    guest_headers = {"X-Guest-Key": key}
    assert guest.post("/api/v1/cart/items", json={"product_id": second_product["id"]}, headers=guest_headers).status_code == 200

    assert client.post("/api/v1/auth/logout", headers=csrf).status_code == 200
    merge = client.post("/api/v1/auth/dev-login", json={"email": email, "guest_key": key})
    assert merge.status_code == 200
    items = client.get("/api/v1/cart").json()["items"]
    assert {item["product_id"]: item["quantity"] for item in items} == {
        first_product["id"]: 2,
        second_product["id"]: 1,
    }
    assert guest.get("/api/v1/cart", headers=guest_headers).json()["items"] == []


def test_cart_item_edits_require_the_owning_session():
    other = TestClient(app)
    assert client.post("/api/v1/auth/dev-login", json={"email": f"{uuid4()}@example.com"}).status_code == 200
    product = client.get("/api/v1/products").json()[0]
    csrf = {"X-CSRF-Token": client.cookies["ak_csrf"]}
    assert client.post("/api/v1/cart/items", json={"product_id": product["id"]}, headers=csrf).status_code == 200
    item = client.get("/api/v1/cart").json()["items"][0]
    path = f"/api/v1/cart/items/{item['id']}"

    assert other.delete(path).status_code == 404
    assert other.post("/api/v1/auth/dev-login", json={"email": f"{uuid4()}@example.com"}).status_code == 200
    assert other.patch(path, json={"quantity": 2}, headers={"X-CSRF-Token": other.cookies["ak_csrf"]}).status_code == 404
    assert client.patch(path, json={"quantity": 2}).status_code == 403
    assert client.get("/api/v1/cart").json()["items"][0]["quantity"] == 1
    assert client.post("/api/v1/cart/items", json={"product_id": product["id"], "quantity": product["stock"]}, headers=csrf).status_code == 409


def test_duplicate_customer_phone_returns_conflict():
    other = TestClient(app)
    first = client.post(
        "/api/v1/auth/dev-login",
        json={"email": f"{uuid4()}@example.com"},
    )
    second = other.post(
        "/api/v1/auth/dev-login",
        json={"email": f"{uuid4()}@example.com"},
    )
    assert first.status_code == second.status_code == 200
    phone = "9" + str(uuid4().int)[-9:]
    first_profile = client.patch(
        "/api/v1/users/me",
        json={"phone": phone},
        headers={"X-CSRF-Token": client.cookies["ak_csrf"]},
    )
    assert first_profile.status_code == 200

    duplicate_profile = other.patch(
        "/api/v1/users/me",
        json={"phone": phone},
        headers={"X-CSRF-Token": other.cookies["ak_csrf"]},
    )
    assert duplicate_profile.status_code == 409
