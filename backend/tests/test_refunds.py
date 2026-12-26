from contextlib import ExitStack
from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.responses import Response

from app.core.config import settings
from app.db.models import Address, InventoryReservation, Order, OrderItem, Payment, Product, User
from app.main import app, issue_session


@pytest.fixture
def refund_shop(isolated_database):
    def create_order(customer_id):
        with isolated_database() as db:
            address = Address(user_id=customer_id, recipient_name="Test customer", recipient_phone="9876543210", village="Rampur")
            db.add(address)
            db.flush()
            order = Order(
                user_id=customer_id, address_id=address.id, order_number=f"TEST-{uuid4().hex[:12]}",
                subtotal_paise=1000, total_paise=1000, status="PLACED", idempotency_key=uuid4().hex,
                request_fingerprint=uuid4().hex, address_snapshot="{}",
            )
            db.add(order)
            db.flush()
            product = db.scalar(select(Product).order_by(Product.id).limit(1))
            product.reserved += 1
            db.add_all([
                OrderItem(order_id=order.id, product_id=product.id, name_snapshot="Test product", unit_price_paise=1000, quantity=1),
                InventoryReservation(order_id=order.id, product_id=product.id, quantity=1),
            ])
            db.commit()
            return order.id

    with ExitStack() as clients:
        def sign_in(role):
            response = Response()
            with isolated_database() as db:
                user = User(role=role, email=f"{role}@example.com", full_name=role.title())
                db.add(user)
                db.flush()
                user_id = user.id
                issue_session(user, db, response)
            client = clients.enter_context(TestClient(app))
            for header, value in response.raw_headers:
                if header == b"set-cookie":
                    name, token = value.decode().split(";", 1)[0].split("=", 1)
                    client.cookies.set(name, token)
            client.headers["X-CSRF-Token"] = client.cookies["ak_csrf"]
            return client, user_id

        customer, customer_id = sign_in("customer")
        shopkeeper, _ = sign_in("shopkeeper")
        admin, _ = sign_in("admin")
        yield customer, shopkeeper, admin, lambda: create_order(customer_id)


def record_collection(shopkeeper, order_id, amount=1000):
    path = f"/api/v1/shopkeeper/orders/{order_id}"
    response = shopkeeper.post(f"{path}/payments", json={"operation_key": uuid4().hex, "amount_paise": amount, "method": "cash"})
    assert response.status_code == 200, response.text
    return shopkeeper.get(f"{path}/refunds").json()["receipts"][-1]["id"]


def refund_intent(receipt_id, amount, method="cash"):
    return {
        "receipt_id": receipt_id, "amount_paise": amount, "reason": "Returned merchandise",
        "method": method, "operation_key": uuid4().hex,
    }


def test_refund_resumes_after_reload_and_does_not_reopen_paid_balance(refund_shop, isolated_database):
    customer, shopkeeper, admin, create_order = refund_shop
    order_id = create_order()
    receipt_id = record_collection(shopkeeper, order_id)
    path = f"/api/v1/shopkeeper/orders/{order_id}/refunds"
    payload = refund_intent(receipt_id, 250)
    for client in (admin, customer):
        assert client.post(path, json=payload).status_code == 403
        assert client.get(path).status_code == 403
    assert shopkeeper.get("/api/v1/admin/refunds").status_code == 403
    assert shopkeeper.post(path, json={**payload, "amount_paise": 1001}).status_code == 409

    response = shopkeeper.post(path, json=payload)
    assert response.status_code == 200, response.text
    pending = response.json()
    assert pending["status"] == "PENDING"
    assert shopkeeper.post(path, json=payload).json() == pending
    assert shopkeeper.post(path, json={**payload, "operation_key": uuid4().hex}).status_code == 409
    options = shopkeeper.get(path).json()
    assert options["pending_refund"] == pending
    assert options["receipts"][0]["refundable_paise"] == 750
    assert customer.get(f"/api/v1/orders/{order_id}").json()["refunded_paise"] == 0

    payout = f"{path}/{pending['id']}/confirm"
    assert admin.post(payout, json={}).status_code == 403
    with isolated_database() as db:
        # The ledger counts a payout on its confirmation day.
        db.get(Payment, pending["id"]).created_at = datetime.utcnow() - timedelta(days=2)
        db.commit()
    confirmed = shopkeeper.post(payout, json={}).json()
    assert confirmed["status"] == "CONFIRMED"
    assert shopkeeper.post(payout, json={}).json() == confirmed
    assert shopkeeper.post(f"{path}/{pending['id']}/cancel").status_code == 409
    assert shopkeeper.get(path).json()["history"] == [confirmed]
    receipt = customer.get(f"/api/v1/orders/{order_id}").json()
    assert receipt["payment_status"] == "PARTIALLY_REFUNDED"
    assert receipt["status"] == "PLACED"
    assert receipt["adjusted_total_paise"] == 750
    assert receipt["outstanding_paise"] == 0
    today = datetime.now(ZoneInfo(settings.business_timezone)).date().isoformat()
    totals = shopkeeper.get(f"/api/v1/shopkeeper/reconciliation?day={today}").json()["methods"]["cash"]
    assert totals == {"received_paise": 1000, "refunded_paise": 250}

    [audit] = admin.get("/api/v1/admin/refunds").json()
    assert audit["actor"] == audit["processed_by"] == "Shopkeeper"
    assert audit["receipt_id"] == receipt_id
    assert audit["reason"] == "Returned merchandise"
    assert audit["processed_at"] is not None
    with isolated_database() as db:
        reservation = db.scalar(select(InventoryReservation).where(InventoryReservation.order_id == order_id))
        assert reservation.active and reservation.quantity == 1
    assert shopkeeper.post(f"/api/v1/shopkeeper/orders/{order_id}/payments", json={
        "operation_key": uuid4().hex, "amount_paise": 1, "method": "cash",
    }).status_code == 409


def test_refund_receipt_cap_cancelled_intents_and_duplicate_upi_reference(refund_shop):
    _, shopkeeper, _, create_order = refund_shop
    first, second = create_order(), create_order()
    first_receipt = record_collection(shopkeeper, first, 500)
    record_collection(shopkeeper, first, 500)
    second_receipt = record_collection(shopkeeper, second)
    first_path = f"/api/v1/shopkeeper/orders/{first}/refunds"
    second_path = f"/api/v1/shopkeeper/orders/{second}/refunds"
    assert shopkeeper.post(first_path, json=refund_intent(second_receipt, 1)).status_code == 404
    assert shopkeeper.post(first_path, json=refund_intent(first_receipt, 501)).status_code == 409

    pending = shopkeeper.post(first_path, json=refund_intent(first_receipt, 500)).json()
    cancelled = shopkeeper.post(f"{first_path}/{pending['id']}/cancel").json()
    assert cancelled["status"] == "CANCELLED"
    assert shopkeeper.post(f"{first_path}/{pending['id']}/confirm", json={}).status_code == 409
    refund = shopkeeper.post(first_path, json=refund_intent(first_receipt, 500, "upi")).json()
    payout = f"{first_path}/{refund['id']}/confirm"
    assert shopkeeper.post(payout, json={"reference": " "}).status_code == 422
    assert shopkeeper.post(payout, json={"reference": "Test-Abc-1"}).status_code == 200
    assert shopkeeper.post(first_path, json=refund_intent(first_receipt, 1)).status_code == 409

    other_refund = shopkeeper.post(second_path, json=refund_intent(second_receipt, 1000, "upi")).json()
    other_payout = f"{second_path}/{other_refund['id']}/confirm"
    assert shopkeeper.post(other_payout, json={"reference": "test-abc-1 "}).status_code == 409
    assert shopkeeper.post(other_payout, json={"reference": "Test-Abc-2"}).status_code == 200
    summary = next(order for order in shopkeeper.get("/api/v1/shopkeeper/orders").json() if order["id"] == second)
    assert summary["payment_status"] == "REFUNDED"
    assert summary["adjusted_total_paise"] == summary["outstanding_paise"] == 0


def test_existing_refunds_keep_their_amount_and_reference(refund_shop, isolated_database):
    _, shopkeeper, admin, create_order = refund_shop
    order_id = create_order()
    receipt_id = record_collection(shopkeeper, order_id)
    with isolated_database() as db:
        receipt = db.get(Payment, receipt_id)
        db.add(Payment(
            order_id=order_id, method="upi", amount_paise=300, reference="Old-UPI-1", note="Legacy refund",
            kind="REFUND", status="CONFIRMED", actor_user_id=receipt.actor_user_id, operation_key=uuid4().hex,
        ))
        db.get(Order, order_id).payment_status = "PARTIALLY_REFUNDED"
        db.commit()

    path = f"/api/v1/shopkeeper/orders/{order_id}/refunds"
    options = shopkeeper.get(path).json()
    assert options["receipts"][0]["refundable_paise"] == 700
    assert options["history"][0]["receipt_id"] is None
    assert admin.get("/api/v1/admin/refunds").json()[0]["reference"] == "Old-UPI-1"
    assert shopkeeper.post(path, json=refund_intent(receipt_id, 701)).status_code == 409
    pending = shopkeeper.post(path, json=refund_intent(receipt_id, 700, "upi")).json()
    response = shopkeeper.post(f"{path}/{pending['id']}/confirm", json={"reference": "old-upi-1"})
    assert response.status_code == 409
