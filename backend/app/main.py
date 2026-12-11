import secrets
import hashlib
import hmac
import json
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Header, Request, Response, Cookie
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import get_db
from app.db.models import User, Category, Product, Address, Cart, CartItem, Order, OrderItem, Payment, DeliveryBatch, DeliveryBatchOrder, InventoryReservation, OrderStatusHistory, UserSession, InventoryMovement, OfflineSale, OfflineSaleItem, StoreSettings
from app.schemas import (
    AddressCreate,
    AddressUpdate,
    CartItemCreate,
    CartItemUpdate,
    CategoryCreate,
    CheckoutRequest,
    DeliveryBatchCreate,
    DeliveryFailure,
    DevLoginRequest,
    InventoryAdjustment,
    OrderStatusUpdate,
    OfflineSaleCreate,
    PaymentCreate,
    ProductCreate,
    ProfileUpdate,
    RefundCreate,
    StoreSettingsUpdate,
)


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normalize_indian_phone(value: str) -> str:
    digits = "".join(ch for ch in value if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise HTTPException(status_code=422, detail="Enter a valid Indian mobile number")
    if any(ch not in "0123456789" for ch in value if ch not in "+ -()"):
        raise HTTPException(status_code=422, detail="Enter a valid Indian mobile number")
    return f"+91{digits}"


def issue_session(user: User, db: Session, response: Response) -> None:
    token = secrets.token_urlsafe(48)
    session = UserSession(
        user_id=user.id,
        token_hash=token_digest(token),
        expires_at=datetime.utcnow() + timedelta(seconds=settings.session_expiry),
    )
    db.add(session)
    db.commit()
    secure = settings.is_production
    response.set_cookie("ak_session", token, httponly=True, secure=secure, samesite="lax", max_age=settings.session_expiry, path="/")
    response.set_cookie("ak_csrf", secrets.token_urlsafe(32), httponly=False, secure=secure, samesite="lax", max_age=settings.session_expiry, path="/")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_production_settings()
    yield


app = FastAPI(title="Apna Kirana API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

upload_directory = Path(settings.local_upload_directory).resolve()
upload_directory.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=upload_directory), name="uploads")


@app.middleware("http")
async def csrf_protection(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.cookies.get("ak_session"):
        csrf_cookie = request.cookies.get("ak_csrf")
        csrf_header = request.headers.get("x-csrf-token")
        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            return Response(status_code=403, content="CSRF validation failed")
        origin = request.headers.get("origin")
        if origin and origin.rstrip("/") != settings.frontend_url.rstrip("/"):
            return Response(status_code=403, content="Invalid request origin")
    return await call_next(request)


def session_user(session_cookie: str | None, db: Session) -> User | None:
    if not session_cookie:
        return None
    return db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(
            UserSession.token_hash == token_digest(session_cookie),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.utcnow(),
            User.is_active.is_(True),
        )
    )


def current_user(
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
) -> User:
    user = session_user(session_cookie, db)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid session")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/ready")
def ready(db: Session = Depends(get_db)):
    db.execute(select(User).limit(1))
    return {"status": "ready", "database": "connected"}


def delivery_quote(
    db: Session,
    village: str,
    pin_code: str | None,
    subtotal_paise: int,
    lock: bool = False,
) -> dict:
    stmt = select(StoreSettings).where(StoreSettings.id == 1)
    if lock:
        stmt = stmt.with_for_update()
    store = db.scalar(stmt)
    if not store or not store.online_orders_enabled:
        raise HTTPException(status_code=503, detail="Online ordering is temporarily unavailable")
    if store.delivery_fee_paise is None or store.minimum_order_paise is None:
        raise HTTPException(status_code=503, detail="The store has not configured delivery pricing")
    if not store.serviceable_villages_json and not store.serviceable_pin_codes_json:
        raise HTTPException(status_code=503, detail="The store has not configured delivery areas")
    villages = [entry.casefold() for entry in json.loads(store.serviceable_villages_json)]
    pins = json.loads(store.serviceable_pin_codes_json)
    if village.casefold() not in villages and (not pin_code or pin_code not in pins):
        raise HTTPException(status_code=422, detail="This address is outside the delivery area")
    if subtotal_paise < store.minimum_order_paise:
        raise HTTPException(status_code=422, detail="Cart is below the minimum order value")

    from zoneinfo import ZoneInfo

    local_now = datetime.now(ZoneInfo(settings.business_timezone))
    operational_days = set(json.loads(store.operational_days_json))
    holidays = set(json.loads(store.holidays_json))
    cutoff = datetime.strptime(store.order_cutoff_time, "%H:%M").time()
    closing = datetime.strptime(store.closing_time, "%H:%M").time()
    delivery_day = local_now.date()
    if local_now.time().replace(tzinfo=None) >= cutoff or local_now.time().replace(tzinfo=None) >= closing:
        delivery_day += timedelta(days=1)
    for _ in range(370):
        day_text = delivery_day.isoformat()
        if delivery_day.weekday() in operational_days and day_text not in holidays:
            active_count = db.scalar(
                select(func.count(Order.id)).where(
                    Order.delivery_date == day_text,
                    Order.status != "CANCELLED",
                )
            ) or 0
            if active_count < store.max_daily_orders:
                break
        delivery_day += timedelta(days=1)
    else:
        raise HTTPException(status_code=503, detail="No delivery date is currently available")

    fee = store.delivery_fee_paise
    if store.free_delivery_threshold_paise is not None and subtotal_paise >= store.free_delivery_threshold_paise:
        fee = 0
    return {
        "delivery_date": delivery_day.isoformat(),
        "delivery_start_time": store.delivery_start_time,
        "delivery_end_time": store.delivery_end_time,
        "delivery_fee_paise": fee,
        "minimum_order_paise": store.minimum_order_paise,
        "total_paise": subtotal_paise + fee,
    }


@app.post("/api/v1/auth/dev-login")
def dev_login(payload: DevLoginRequest, response: Response, db: Session = Depends(get_db)):
    if settings.app_env.strip().lower() not in {"development", "dev"} or not settings.dev_login_enabled:
        raise HTTPException(status_code=404, detail="Not found")
    email = str(payload.email).strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, full_name=payload.name or "Customer", role="customer")
        db.add(user)
        db.flush()
    else:
        # Hold the account write lock until session issuance, including during owner provisioning.
        eligible = db.execute(
            update(User)
            .where(User.id == user.id, User.role == "customer", User.is_active.is_(True))
            .values(is_active=True)
        )
        if eligible.rowcount != 1:
            raise HTTPException(status_code=403, detail="Development sign-in is unavailable for this account")
    guest_key = payload.guest_key
    if guest_key:
        guest_cart = db.scalar(select(Cart).where(Cart.guest_key == guest_key))
        if guest_cart:
            user_cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
            if not user_cart:
                guest_cart.user_id = user.id
                guest_cart.guest_key = None
            else:
                guest_items = db.scalars(select(CartItem).where(CartItem.cart_id == guest_cart.id)).all()
                for guest_item in guest_items:
                    user_item = db.scalar(select(CartItem).where(CartItem.cart_id == user_cart.id, CartItem.product_id == guest_item.product_id))
                    if user_item:
                        user_item.quantity += guest_item.quantity
                        db.delete(guest_item)
                    else:
                        guest_item.cart_id = user_cart.id
                db.flush()
                db.delete(guest_cart)
    issue_session(user, db, response)
    return {"user": {"id": user.id, "email": user.email, "name": user.full_name, "role": user.role}}


@app.post("/api/v1/auth/logout")
def logout(
    response: Response,
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    if session_cookie:
        session = db.scalar(select(UserSession).where(UserSession.token_hash == token_digest(session_cookie)))
        if session and not session.revoked_at:
            session.revoked_at = datetime.utcnow()
            db.commit()
    response.delete_cookie("ak_session", path="/", httponly=True, secure=settings.is_production, samesite="lax")
    response.delete_cookie("ak_csrf", path="/", secure=settings.is_production, samesite="lax")
    return {"message": "Logged out"}


@app.get("/api/v1/auth/me")
def auth_me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "name": user.full_name, "phone": user.phone, "phone_verified": user.phone_verified_at is not None, "role": user.role, "locale": user.locale}


@app.patch("/api/v1/users/me")
def update_profile(payload: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    phone = payload.phone
    if phone:
        existing_phone = db.scalar(select(User).where(User.phone == phone, User.id != user.id))
        if existing_phone:
            raise HTTPException(status_code=409, detail="This mobile number is already linked to another account")
        user.phone = phone
        user.phone_verified_at = None
    if payload.full_name:
        user.full_name = payload.full_name
    if payload.locale:
        user.locale = payload.locale
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This profile conflicts with an existing account")
    db.refresh(user)
    return {"id": user.id, "email": user.email, "name": user.full_name, "phone": user.phone, "phone_verified": user.phone_verified_at is not None, "role": user.role, "locale": user.locale}


@app.get("/api/v1/categories")
def categories(db: Session = Depends(get_db)):
    rows = db.scalars(select(Category).where(Category.is_active == True).order_by(Category.display_order)).all()
    return [{"id": r.id, "name_en": r.name_en, "name_hi": r.name_hi, "slug": r.slug, "image_url": r.image_url, "is_featured": r.is_featured} for r in rows]


@app.post("/api/v1/admin/categories")
def create_category(payload: CategoryCreate, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    name_en = payload.name_en.strip()
    name_hi = payload.name_hi.strip()
    slug = payload.slug or name_en.lower().replace(" ", "-")
    if db.scalar(select(Category).where(Category.slug == slug)):
        raise HTTPException(status_code=409, detail="Category slug already exists")
    if payload.parent_id and not db.get(Category, payload.parent_id):
        raise HTTPException(status_code=422, detail="Parent category does not exist")
    category = Category(name_en=name_en, name_hi=name_hi, slug=slug, parent_id=payload.parent_id, image_url=payload.image_url, display_order=payload.display_order, is_featured=payload.is_featured, is_active=payload.is_active)
    db.add(category)
    db.commit()
    db.refresh(category)
    return {"id": category.id, "slug": category.slug}


@app.get("/api/v1/products")
def products(category: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Product).where(Product.status == "published")
    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if not cat or not cat.is_active:
            raise HTTPException(status_code=404, detail="Category not found")
        stmt = stmt.where(Product.category_id == cat.id)
    if search:
        term = f"%{search.lower()}%"
        stmt = stmt.where((Product.name_en.ilike(term)) | (Product.name_hi.ilike(term)))
    rows = db.scalars(stmt.order_by(Product.is_featured.desc(), Product.id.desc())).all()
    return [{"id": r.id, "name_en": r.name_en, "name_hi": r.name_hi, "slug": r.slug, "pack_size": r.pack_size, "unit": r.unit, "price_paise": r.price_paise, "mrp_paise": r.mrp_paise, "stock": max(r.stock-r.reserved, 0), "image_url": r.image_url, "category_id": r.category_id} for r in rows]


@app.get("/api/v1/products/{slug}")
def product_detail(slug: str, db: Session = Depends(get_db)):
    r = db.scalar(select(Product).where(Product.slug == slug, Product.status == "published"))
    if not r:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"id": r.id, "name_en": r.name_en, "name_hi": r.name_hi, "slug": r.slug, "pack_size": r.pack_size, "unit": r.unit, "price_paise": r.price_paise, "mrp_paise": r.mrp_paise, "stock": max(r.stock-r.reserved, 0), "image_url": r.image_url, "description_en": r.description_en, "description_hi": r.description_hi}


@app.post("/api/v1/admin/products")
def create_product(payload: ProductCreate, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    if not db.get(Category, payload.category_id):
        raise HTTPException(status_code=422, detail="Category does not exist")
    if payload.mrp_paise is not None and payload.mrp_paise < payload.price_paise:
        raise HTTPException(status_code=422, detail="MRP cannot be lower than the selling price")
    if payload.status == "published" and not payload.image_url:
        raise HTTPException(status_code=422, detail="Upload a product image before publishing")
    sku = payload.sku or f"AK-{secrets.token_hex(4).upper()}"
    if db.scalar(select(Product).where(Product.sku == sku)):
        raise HTTPException(status_code=409, detail="SKU already exists")
    slug = payload.slug or payload.name_en.lower().replace(" ", "-")
    if db.scalar(select(Product).where(Product.slug == slug)):
        raise HTTPException(status_code=409, detail="Product slug already exists")
    product = Product(
        name_en=payload.name_en, name_hi=payload.name_hi or payload.name_en, slug=slug,
        category_id=payload.category_id, brand=payload.brand, sku=sku, barcode=payload.barcode,
        pack_size=payload.pack_size, unit=payload.unit, price_paise=payload.price_paise,
        mrp_paise=payload.mrp_paise, purchase_cost_paise=payload.purchase_cost_paise,
        stock=payload.stock, low_stock_threshold=payload.low_stock_threshold,
        image_url=payload.image_url, status=payload.status, is_featured=payload.is_featured,
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return {"id": product.id, "sku": product.sku, "slug": product.slug, "stock": product.stock}


@app.post("/api/v1/admin/inventory/adjustments")
def adjust_inventory(payload: InventoryAdjustment, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    product = db.scalar(select(Product).where(Product.id == payload.product_id).with_for_update())
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    quantity = -payload.quantity if payload.reason in {"sale", "damaged", "expired"} else payload.quantity
    if product.stock + quantity < product.reserved:
        raise HTTPException(status_code=409, detail="Insufficient unreserved stock")
    product.stock += quantity
    db.add(InventoryMovement(
        product_id=product.id, actor_user_id=admin.id, movement_type=payload.reason, quantity_delta=quantity,
    ))
    db.commit()
    return {"id": product.id, "stock": product.stock, "available": product.stock-product.reserved}


@app.get("/api/v1/users/me/addresses")
def list_addresses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Address).where(Address.user_id == user.id)).all()
    return [{"id": r.id, "label": r.label, "recipient_name": r.recipient_name, "recipient_phone": r.recipient_phone, "village": r.village, "landmark": r.landmark, "latitude": r.latitude, "longitude": r.longitude, "is_default": r.is_default} for r in rows]


@app.post("/api/v1/users/me/addresses")
def create_address(payload: AddressCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access required")
    if payload.is_default:
        db.query(Address).filter(Address.user_id == user.id).update({Address.is_default: False})
    address = Address(
        user_id=user.id,
        recipient_name=payload.recipient_name.strip(),
        recipient_phone=normalize_indian_phone(payload.recipient_phone),
        village=payload.village.strip(),
        mohalla=payload.mohalla,
        landmark=payload.landmark,
        district=payload.district,
        state=payload.state,
        pin_code=payload.pin_code,
        latitude=payload.latitude,
        longitude=payload.longitude,
        instructions=payload.instructions,
        label=payload.label,
        is_default=payload.is_default,
    )
    db.add(address)
    db.commit()
    db.refresh(address)
    return {"id": address.id, "village": address.village, "is_default": address.is_default}


@app.patch("/api/v1/users/me/addresses/{address_id}")
def update_address(
    address_id: int,
    payload: AddressUpdate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not address:
        raise HTTPException(status_code=404, detail="Address not found")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("is_default"):
        db.query(Address).filter(Address.user_id == user.id).update({Address.is_default: False})
    if "recipient_phone" in changes and changes["recipient_phone"]:
        changes["recipient_phone"] = normalize_indian_phone(changes["recipient_phone"])
    for field, value in changes.items():
        setattr(address, field, value)
    db.commit()
    return {"id": address.id, "village": address.village, "is_default": address.is_default}


@app.delete("/api/v1/users/me/addresses/{address_id}")
def delete_address(address_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not address:
        raise HTTPException(status_code=404, detail="Address not found")
    if db.scalar(select(Order.id).where(Order.address_id == address.id).limit(1)):
        raise HTTPException(status_code=409, detail="This address is used by an order and cannot be deleted")
    db.delete(address)
    db.commit()
    return {"message": "Address deleted"}


def store_settings_payload(store: StoreSettings | None) -> dict:
    if not store:
        return {"configured": False, "online_orders_enabled": False}
    return {
        "configured": True,
        "store_name": store.store_name,
        "shop_phone": store.shop_phone,
        "shop_village": store.shop_village,
        "serviceable_villages": json.loads(store.serviceable_villages_json),
        "serviceable_pin_codes": json.loads(store.serviceable_pin_codes_json),
        "delivery_fee_paise": store.delivery_fee_paise,
        "minimum_order_paise": store.minimum_order_paise,
        "free_delivery_threshold_paise": store.free_delivery_threshold_paise,
        "opening_time": store.opening_time,
        "closing_time": store.closing_time,
        "order_cutoff_time": store.order_cutoff_time,
        "delivery_start_time": store.delivery_start_time,
        "delivery_end_time": store.delivery_end_time,
        "operational_days": json.loads(store.operational_days_json),
        "holidays": json.loads(store.holidays_json),
        "max_daily_orders": store.max_daily_orders,
        "online_orders_enabled": store.online_orders_enabled,
    }


@app.get("/api/v1/admin/settings")
def get_store_settings(_admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    return store_settings_payload(db.get(StoreSettings, 1))


@app.patch("/api/v1/admin/settings")
def update_store_settings(
    payload: StoreSettingsUpdate,
    _admin: User = Depends(admin_user),
    db: Session = Depends(get_db),
):
    store = db.get(StoreSettings, 1)
    if not store:
        store = StoreSettings(id=1)
        db.add(store)
    values = payload.model_dump(exclude_unset=True)
    for field in ("serviceable_villages", "serviceable_pin_codes", "operational_days", "holidays"):
        if field in values and values[field] is not None:
            data = values.pop(field)
            if field == "serviceable_pin_codes":
                if any(len(pin) != 6 or not pin.isdigit() or pin[0] == "0" for pin in data):
                    raise HTTPException(status_code=422, detail="Enter valid six-digit PIN codes")
            if field == "operational_days" and any(day < 0 or day > 6 for day in data):
                raise HTTPException(status_code=422, detail="Operational days must be between 0 and 6")
            setattr(store, f"{field}_json", json.dumps(data))
    for field, value in values.items():
        setattr(store, field, value)
    if store.minimum_order_paise is not None and store.free_delivery_threshold_paise is not None:
        if store.free_delivery_threshold_paise < store.minimum_order_paise:
            raise HTTPException(status_code=422, detail="Free-delivery threshold cannot be below the minimum order")
    db.commit()
    return store_settings_payload(store)


@app.get("/api/v1/delivery/availability")
def check_delivery_availability(
    village: str,
    subtotal_paise: int = 0,
    pin_code: str | None = None,
    db: Session = Depends(get_db),
):
    if subtotal_paise < 0:
        raise HTTPException(status_code=422, detail="Subtotal cannot be negative")
    return {"serviceable": True, **delivery_quote(db, village.strip(), pin_code, subtotal_paise)}


@app.post("/api/v1/checkout/validate")
def validate_checkout(
    address_id: int,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access required")
    if not user.phone:
        raise HTTPException(status_code=422, detail="Mobile number is required")
    address = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not address:
        raise HTTPException(status_code=422, detail="Valid delivery address is required")
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    items = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all() if cart else []
    if not items:
        raise HTTPException(status_code=409, detail="Cart is empty")
    subtotal = 0
    for item in items:
        product = db.get(Product, item.product_id)
        if not product or product.status != "published" or item.quantity > product.stock - product.reserved:
            raise HTTPException(status_code=409, detail="Stock changed before checkout")
        subtotal += product.price_paise * item.quantity
    quote = delivery_quote(db, address.village, address.pin_code, subtotal)
    return {"subtotal_paise": subtotal, **quote}


@app.get("/api/v1/cart")
def get_cart(
    guest_key: str = Header(default="", alias="X-Guest-Key"),
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    cart = None
    user = session_user(session_cookie, db)
    if user:
        cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    elif guest_key:
        cart = db.scalar(select(Cart).where(Cart.user_id.is_(None), Cart.guest_key == guest_key))
    if not cart:
        return {"items": [], "subtotal_paise": 0}
    rows = db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()
    items = []
    subtotal = 0
    for item in rows:
        product = db.get(Product, item.product_id)
        if product:
            line = item.quantity * product.price_paise
            subtotal += line
            items.append({"id": item.id, "product_id": product.id, "name": product.name_en, "quantity": item.quantity, "price_paise": product.price_paise, "available": max(product.stock-product.reserved, 0)})
    return {"items": items, "subtotal_paise": subtotal}


@app.post("/api/v1/cart/items")
def add_cart_item(
    payload: CartItemCreate,
    guest_key: str = Header(default="", alias="X-Guest-Key"),
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    user = session_user(session_cookie, db)
    if user:
        cart = db.scalar(select(Cart).where(Cart.user_id == user.id)) or Cart(user_id=user.id)
    else:
        key = guest_key or secrets.token_hex(16)
        cart = db.scalar(select(Cart).where(Cart.user_id.is_(None), Cart.guest_key == key)) or Cart(guest_key=key)
    if cart.id is None:
        db.add(cart)
        db.flush()
    product = db.get(Product, payload.product_id)
    if not product or product.status != "published":
        raise HTTPException(status_code=404, detail="Product not found")
    item = db.scalar(select(CartItem).where(CartItem.cart_id == cart.id, CartItem.product_id == product.id))
    quantity = payload.quantity + (item.quantity if item else 0)
    if quantity > product.stock - product.reserved or quantity > 10000:
        raise HTTPException(status_code=409, detail="Insufficient stock or quantity limit exceeded")
    if item:
        item.quantity = quantity
    else:
        db.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=quantity))
    db.commit()
    return {"guest_key": cart.guest_key, "message": "Added to cart"}


def owned_cart_item(item_id: int, guest_key: str, session_cookie: str | None, db: Session) -> CartItem:
    user = session_user(session_cookie, db)
    stmt = select(CartItem).join(Cart, Cart.id == CartItem.cart_id).where(CartItem.id == item_id)
    item = None
    if user:
        item = db.scalar(stmt.where(Cart.user_id == user.id))
    elif guest_key:
        item = db.scalar(stmt.where(Cart.user_id.is_(None), Cart.guest_key == guest_key))
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    return item


@app.patch("/api/v1/cart/items/{item_id}")
def update_cart_item(
    item_id: int,
    payload: CartItemUpdate,
    guest_key: str = Header(default="", alias="X-Guest-Key"),
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    item = owned_cart_item(item_id, guest_key, session_cookie, db)
    product = db.get(Product, item.product_id)
    if not product or product.status != "published" or payload.quantity > product.stock - product.reserved:
        raise HTTPException(status_code=409, detail="Insufficient stock")
    item.quantity = payload.quantity
    db.commit()
    return {"id": item.id, "quantity": item.quantity}


@app.delete("/api/v1/cart/items/{item_id}")
def delete_cart_item(
    item_id: int,
    guest_key: str = Header(default="", alias="X-Guest-Key"),
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    item = owned_cart_item(item_id, guest_key, session_cookie, db)
    db.delete(item)
    db.commit()
    return {"message": "Removed from cart"}


@app.post("/api/v1/checkout/place-order")
def place_order(payload: CheckoutRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access required")
    if not user.phone:
        raise HTTPException(status_code=422, detail="Mobile number is required")

    # Serialize same-account retries before reading the cart, also on SQLite.
    db.execute(update(User).where(User.id == user.id).values(is_active=User.is_active))
    fingerprint = hashlib.sha256(payload.model_dump_json(exclude={"idempotency_key"}).encode()).hexdigest()
    existing = db.scalar(select(Order).where(Order.user_id == user.id, Order.idempotency_key == payload.idempotency_key))
    if existing:
        if existing.request_fingerprint != fingerprint:
            raise HTTPException(status_code=409, detail="This checkout key belongs to a different order")
        return checkout_result(existing)

    address = db.scalar(select(Address).where(Address.id == payload.address_id, Address.user_id == user.id))
    if not address:
        raise HTTPException(status_code=422, detail="Valid delivery address is required")
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    cart_items = db.scalars(
        select(CartItem).where(CartItem.cart_id == cart.id).order_by(CartItem.product_id).with_for_update()
    ).all() if cart else []
    if not cart_items:
        raise HTTPException(status_code=409, detail="Cart is empty")
    quantities = {item.product_id: item.quantity for item in cart_items}
    if quantities != {item.product_id: item.quantity for item in payload.items}:
        raise HTTPException(status_code=409, detail="Cart changed before checkout")
    products = db.scalars(
        select(Product).where(Product.id.in_(quantities)).order_by(Product.id).with_for_update()
    ).all()
    if len(products) != len(quantities):
        raise HTTPException(status_code=409, detail="Stock changed before checkout")
    subtotal = 0
    for product in products:
        quantity = quantities[product.id]
        if product.status != "published" or quantity > product.stock - product.reserved:
            raise HTTPException(status_code=409, detail="Stock changed before checkout")
        subtotal += product.price_paise * quantity
    quote = delivery_quote(db, address.village, address.pin_code, subtotal, lock=True)
    snapshot_fields = (
        "recipient_name", "recipient_phone", "village", "mohalla", "landmark", "district", "state",
        "pin_code", "latitude", "longitude", "instructions", "label",
    )
    order = Order(
        order_number=f"AK{datetime.utcnow():%y%m%d}{secrets.token_hex(8).upper()}",
        user_id=user.id, address_id=address.id, subtotal_paise=subtotal,
        delivery_fee_paise=quote["delivery_fee_paise"], total_paise=quote["total_paise"],
        delivery_date=quote["delivery_date"], idempotency_key=payload.idempotency_key,
        request_fingerprint=fingerprint,
        address_snapshot=json.dumps({field: getattr(address, field) for field in snapshot_fields}, ensure_ascii=False),
    )
    db.add(order)
    db.flush()
    for product in products:
        quantity = quantities[product.id]
        product.reserved += quantity
        db.add(OrderItem(
            order_id=order.id, product_id=product.id, quantity=quantity, unit_price_paise=product.price_paise,
            name_snapshot=product.name_hi if user.locale == "hi" else product.name_en,
        ))
        db.add(InventoryReservation(order_id=order.id, product_id=product.id, quantity=quantity))
    db.add(OrderStatusHistory(order_id=order.id, new_status="PLACED", actor_user_id=user.id))
    for item in cart_items:
        db.delete(item)
    db.commit()
    return checkout_result(order)


def checkout_result(order: Order) -> dict:
    return {
        "id": order.id, "order_number": order.order_number, "status": order.status,
        "subtotal_paise": order.subtotal_paise, "delivery_fee_paise": order.delivery_fee_paise,
        "total_paise": order.total_paise, "delivery_date": order.delivery_date,
    }


@app.get("/api/v1/orders")
def list_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())).all()
    return [{"id": r.id, "order_number": r.order_number, "status": r.status, "payment_status": r.payment_status, "total_paise": r.total_paise, "created_at": r.created_at.isoformat()} for r in rows]


ORDER_TRANSITIONS = {
    "PLACED": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PACKING", "CANCELLED"},
    "PACKING": {"READY_FOR_DELIVERY", "CANCELLED"},
    "READY_FOR_DELIVERY": {"OUT_FOR_DELIVERY", "CANCELLED"},
    "OUT_FOR_DELIVERY": {"DELIVERED", "DELIVERY_FAILED"},
    "DELIVERY_FAILED": {"RESCHEDULED", "CANCELLED"},
    "RESCHEDULED": {"READY_FOR_DELIVERY", "CANCELLED"},
}


@app.post("/api/v1/admin/orders/{order_id}/status")
def change_order_status(order_id: int, payload: OrderStatusUpdate, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    previous = order.status
    status = payload.status
    if status == previous:
        return {"id": order.id, "status": previous}
    if status not in ORDER_TRANSITIONS.get(previous, ()):
        raise HTTPException(status_code=409, detail="Invalid order status transition")
    if status in {"DELIVERED", "CANCELLED"}:
        reservations = db.scalars(
            select(InventoryReservation)
            .where(InventoryReservation.order_id == order.id, InventoryReservation.active.is_(True))
            .order_by(InventoryReservation.product_id)
            .with_for_update()
        ).all()
        items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).all()
        if not reservations or {r.product_id: r.quantity for r in reservations} != {i.product_id: i.quantity for i in items}:
            raise HTTPException(status_code=409, detail="Order has no matching inventory reservation")
        for reservation in reservations:
            product = db.scalar(select(Product).where(Product.id == reservation.product_id).with_for_update())
            if not product or product.reserved < reservation.quantity:
                raise HTTPException(status_code=409, detail="Inventory reservation is inconsistent")
            product.reserved -= reservation.quantity
            reservation.active = False
            reservation.settled_at = datetime.utcnow()
            if status == "DELIVERED":
                product.stock -= reservation.quantity
                db.add(InventoryMovement(
                    product_id=product.id, actor_user_id=admin.id, movement_type="fulfilment",
                    quantity_delta=-reservation.quantity, reference=order.order_number,
                ))
    order.status = status
    db.add(OrderStatusHistory(
        order_id=order.id, previous_status=previous, new_status=status, actor_user_id=admin.id, note=payload.note,
    ))
    db.commit()
    return {"id": order.id, "status": order.status}


@app.post("/api/v1/admin/orders/{order_id}/payments")
def record_payment(order_id: int, payload: PaymentCreate, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    payments = db.scalars(select(Payment).where(Payment.order_id == order.id, Payment.status == "CONFIRMED")).all()
    paid = sum(-payment.amount_paise if payment.kind == "REFUND" else payment.amount_paise for payment in payments)
    existing = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.operation_key == payload.operation_key))
    if existing:
        if (
            existing.kind != "RECEIPT" or existing.status != "CONFIRMED"
            or existing.amount_paise != payload.amount_paise or existing.method != payload.method
            or existing.reference != payload.reference
        ):
            raise HTTPException(status_code=409, detail="This payment key belongs to a different operation")
    else:
        if order.status == "CANCELLED" or payload.amount_paise > order.total_paise - paid:
            raise HTTPException(status_code=409, detail="Payment exceeds the collectible balance")
        db.add(Payment(
            order_id=order.id, method=payload.method, amount_paise=payload.amount_paise,
            reference=payload.reference, kind="RECEIPT", status="CONFIRMED",
            actor_user_id=admin.id, operation_key=payload.operation_key,
        ))
        paid += payload.amount_paise
        order.payment_status = "PAID" if paid == order.total_paise else "PARTIALLY_PAID"
        db.commit()
    return {"order_id": order.id, "payment_status": order.payment_status, "paid_paise": paid}


@app.post("/api/v1/admin/delivery/batches")
def create_delivery_batch(payload: dict, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    delivery_date = payload["delivery_date"]
    existing = db.scalar(select(DeliveryBatch).where(DeliveryBatch.delivery_date == delivery_date, DeliveryBatch.status != "COMPLETED"))
    if existing:
        raise HTTPException(status_code=409, detail="An active delivery batch already exists")
    batch = DeliveryBatch(delivery_date=delivery_date)
    db.add(batch)
    db.flush()
    eligible = db.scalars(select(Order).where(Order.status.in_(["CONFIRMED","PACKING","READY_FOR_DELIVERY"]))).all()
    for sequence, order in enumerate(eligible, start=1):
        db.add(DeliveryBatchOrder(batch_id=batch.id, order_id=order.id, sequence=sequence))
    db.commit()
    db.refresh(batch)
    return {"id": batch.id, "delivery_date": batch.delivery_date, "status": batch.status}


@app.get("/api/v1/admin/delivery/today")
def delivery_today(db: Session = Depends(get_db), _admin: User = Depends(admin_user)):
    rows = db.scalars(select(DeliveryBatch).order_by(DeliveryBatch.id.desc()).limit(1)).all()
    batch = rows[0] if rows else None
    if not batch:
        return {"batch": None, "stops": []}
    assignments = db.scalars(select(DeliveryBatchOrder).where(DeliveryBatchOrder.batch_id == batch.id).order_by(DeliveryBatchOrder.sequence)).all()
    stops = []
    for assignment in assignments:
        order = db.get(Order, assignment.order_id)
        address = db.get(Address, order.address_id)
        stops.append({"sequence": assignment.sequence, "order_id": order.id, "order_number": order.order_number, "status": assignment.delivery_status, "recipient": address.recipient_name, "phone": address.recipient_phone, "village": address.village, "landmark": address.landmark, "amount_paise": order.total_paise, "payment_status": order.payment_status})
    return {"batch": {"id": batch.id, "status": batch.status, "delivery_date": batch.delivery_date}, "stops": stops}
