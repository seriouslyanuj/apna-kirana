from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.responses import Response

from app.db.models import InventoryReservation, Order, OrderStatusHistory, Product, StoreSettings, User
from app.main import app, issue_session


@pytest.fixture
def customer_checkout(isolated_database):
    with isolated_database() as db:
        db.add(StoreSettings(
            id=1, serviceable_villages_json='["रामपुर"]', delivery_fee_paise=2500,
            minimum_order_paise=0, online_orders_enabled=True,
        ))
        db.commit()

    with TestClient(app) as client:
        assert client.post("/api/v1/auth/dev-login", json={"email": "checkout@example.com"}).status_code == 200
        headers = {"X-CSRF-Token": client.cookies["ak_csrf"]}
        assert client.patch("/api/v1/users/me", json={"phone": "9876543201"}, headers=headers).status_code == 200
        address = client.post("/api/v1/users/me/addresses", json={
            "recipient_name": "Test Customer", "recipient_phone": "9876543201",
            "village": "रामपुर", "landmark": "प्राथमिक विद्यालय",
        }, headers=headers)
        assert address.status_code == 200
        product = client.get("/api/v1/products").json()[0]
        assert client.post("/api/v1/cart/items", json={"product_id": product["id"], "quantity": 2}, headers=headers).status_code == 200
        payload = {
            "address_id": address.json()["id"], "idempotency_key": uuid4().hex,
            "items": [{"product_id": product["id"], "quantity": 2}],
        }
        yield client, headers, payload, product


def test_checkout_persists_quote_stock_and_address_and_replays(customer_checkout, isolated_database):
    client, headers, payload, product = customer_checkout
    quote = client.post("/api/v1/checkout/validate", params={"address_id": payload["address_id"]}, headers=headers)
    assert quote.status_code == 200
    placed = client.post("/api/v1/checkout/place-order", json=payload, headers=headers)
    assert placed.status_code == 200
    order = placed.json()
    assert order["total_paise"] == quote.json()["total_paise"] == 2 * product["price_paise"] + 2500
    assert order["delivery_date"] == quote.json()["delivery_date"]
    assert client.get("/api/v1/cart").json()["items"] == []
    assert client.get("/api/v1/orders").json()[0]["payment_status"] == "PENDING"
    assert client.post("/api/v1/checkout/place-order", json=payload, headers=headers).json() == order
    different = {**payload, "items": [{"product_id": product["id"], "quantity": 1}]}
    assert client.post("/api/v1/checkout/place-order", json=different, headers=headers).status_code == 409
    with isolated_database() as db:
        stock = db.get(Product, product["id"])
        assert (stock.stock, stock.reserved) == (product["stock"], 2)
        assert "प्राथमिक विद्यालय" in db.get(Order, order["id"]).address_snapshot
        reservation = db.scalar(select(InventoryReservation).where(InventoryReservation.order_id == order["id"]))
        assert reservation.active and reservation.quantity == 2


def test_checkout_rejects_changed_stock_and_keeps_cart(customer_checkout, isolated_database):
    client, headers, payload, product = customer_checkout
    with isolated_database() as db:
        db.get(Product, product["id"]).stock = 0
        db.commit()
    assert client.post("/api/v1/checkout/place-order", json=payload, headers=headers).status_code == 409
    assert client.get("/api/v1/orders").json() == []
    assert client.get("/api/v1/cart").json()["items"][0]["quantity"] == 2


@pytest.fixture
def owner_session(isolated_database):
    with isolated_database() as db:
        admin = User(email="owner@example.com", role="admin")
        db.add(admin)
        db.flush()
        cookies = Response()
        issue_session(admin, db, cookies)

    with TestClient(app) as owner:
        for header, value in cookies.raw_headers:
            if header == b"set-cookie":
                name, token = value.decode().split(";", 1)[0].split("=", 1)
                owner.cookies.set(name, token)
        yield owner, {"X-CSRF-Token": owner.cookies["ak_csrf"]}


@pytest.mark.parametrize("terminal", ["CANCELLED", "DELIVERED"])
def test_order_settles_its_reservation_only_once(customer_checkout, isolated_database, owner_session, terminal):
    client, headers, payload, product = customer_checkout
    placed = client.post("/api/v1/checkout/place-order", json=payload, headers=headers)
    assert placed.status_code == 200
    order_id = placed.json()["id"]
    owner, csrf = owner_session
    path = f"/api/v1/admin/orders/{order_id}/status"
    assert owner.post(path, json={"status": "DELIVERED"}, headers=csrf).status_code == 409
    if terminal == "DELIVERED":
        for status in ("CONFIRMED", "PACKING", "READY_FOR_DELIVERY", "OUT_FOR_DELIVERY"):
            assert owner.post(path, json={"status": status}, headers=csrf).status_code == 200
    for _ in range(2):
        assert owner.post(path, json={"status": terminal}, headers=csrf).status_code == 200

    with isolated_database() as db:
        stock = db.get(Product, product["id"])
        assert stock.reserved == 0
        assert stock.stock == product["stock"] - (2 if terminal == "DELIVERED" else 0)
        assert len(db.scalars(select(OrderStatusHistory).where(
            OrderStatusHistory.order_id == order_id, OrderStatusHistory.new_status == terminal,
        )).all()) == 1


def test_payment_recording_is_idempotent_and_separate_from_delivery(customer_checkout, owner_session):
    client, headers, payload, _ = customer_checkout
    placed = client.post("/api/v1/checkout/place-order", json=payload, headers=headers)
    assert placed.status_code == 200
    order = placed.json()
    owner, csrf = owner_session
    path = f"/api/v1/admin/orders/{order['id']}/payments"
    first = {"operation_key": uuid4().hex, "amount_paise": 100, "method": "cash"}
    for _ in range(2):
        receipt = owner.post(path, json=first, headers=csrf)
        assert receipt.status_code == 200
        assert receipt.json()["paid_paise"] == 100
        assert receipt.json()["payment_status"] == "PARTIALLY_PAID"
    assert owner.post(path, json={**first, "amount_paise": 200}, headers=csrf).status_code == 409
    final = {"operation_key": uuid4().hex, "amount_paise": order["total_paise"], "method": "upi"}
    assert owner.post(path, json=final, headers=csrf).status_code == 409
    final["amount_paise"] -= 100
    receipt = owner.post(path, json=final, headers=csrf)
    assert receipt.status_code == 200 and receipt.json()["payment_status"] == "PAID"
    assert client.get("/api/v1/orders").json()[0]["status"] == "PLACED"
