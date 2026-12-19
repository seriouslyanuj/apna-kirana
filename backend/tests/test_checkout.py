from uuid import uuid4
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.responses import Response

from app.core import email_login, notifications
from app.core.config import settings
from app.db.models import EmailNotification, InventoryReservation, Order, OrderStatusHistory, Product, StoreSettings, User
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


def test_reviewed_checkout_rejects_price_changes_before_persisting(customer_checkout, isolated_database):
    client, headers, payload, product = customer_checkout
    validate = "/api/v1/checkout/validate"
    order_path = "/api/v1/checkout/place-order"
    params = {"address_id": payload["address_id"]}

    def reviewed_quote():
        response = client.post(validate, params=params, headers=headers)
        assert response.status_code == 200
        return {key: value for key, value in response.json().items() if key not in {"items", "minimum_order_paise"}}

    quote = reviewed_quote()
    with isolated_database() as db:
        db.get(Product, product["id"]).price_paise += 150
        db.commit()
    stale = client.post(order_path, json={**payload, "expected_quote": quote}, headers=headers)
    assert stale.status_code == 409
    assert client.get("/api/v1/orders").json() == []
    fresh = reviewed_quote()
    ordered = client.post(order_path, json={**payload, "expected_quote": fresh}, headers=headers)
    assert ordered.status_code == 200
    with isolated_database() as db:
        db.get(StoreSettings, 1).delivery_start_time = '21:00'
        db.commit()
    receipt = client.get(f"/api/v1/orders/{ordered.json()['id']}")
    assert receipt.status_code == 200
    assert receipt.json()["delivery_start_time"] == fresh["delivery_start_time"]
    assert receipt.json()["total_paise"] == fresh["total_paise"]


def test_notification_retries_without_replacing_order(customer_checkout, isolated_database, monkeypatch):
    client, headers, payload, _ = customer_checkout
    monkeypatch.setattr(settings, "email_notifications_enabled", True)
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from_email", "shop@example.com")
    monkeypatch.setattr(settings, "smtp_username", "fixture")
    monkeypatch.setattr(settings, "smtp_password", "fixture-only")
    monkeypatch.setattr(notifications, "SessionLocal", isolated_database)
    sent = []

    def simulate_mail(message):
        sent.append(message)
        if len(sent) == 1:
            raise OSError("Temporary fixture failure")

    monkeypatch.setattr(email_login, "send_mail", simulate_mail)
    path = "/api/v1/checkout/place-order"
    first = client.post(path, json=payload, headers=headers)
    assert first.status_code == 200
    assert client.post(path, json=payload, headers=headers).json() == first.json()
    assert notifications.deliver_next()
    assert not notifications.deliver_next()
    with isolated_database() as db:
        [notice] = db.scalars(select(EmailNotification)).all()
        assert notice.sent_at is None and notice.attempts == 1
        notice.available_at = datetime.utcnow() - timedelta(seconds=1)
        db.commit()
    assert notifications.deliver_next()
    assert not notifications.deliver_next()
    assert "ऑर्डर मिला" == str(sent[-1]["Subject"])
    assert first.json()["order_number"] in sent[-1].get_content()


@pytest.fixture
def owner_session(isolated_database):
    with isolated_database() as db:
        shopkeeper = User(email="owner@example.com", role="shopkeeper")
        db.add(shopkeeper)
        db.flush()
        cookies = Response()
        issue_session(shopkeeper, db, cookies)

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
    path = f"/api/v1/shopkeeper/orders/{order_id}/status"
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
    path = f"/api/v1/shopkeeper/orders/{order['id']}/payments"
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
