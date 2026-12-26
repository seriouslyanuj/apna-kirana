import secrets
import hashlib
import hmac
import json
import logging
import re
from datetime import date, datetime, time, timedelta, timezone
from contextlib import asynccontextmanager
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, FastAPI, Depends, HTTPException, Header, Request, Response, Cookie, File, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session, aliased
from sqlalchemy import case, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.core import email_login, google_oauth
from app.core.notifications import enqueue_order_update
from app.core.security import generate_otp, hash_otp
from app.core.staff import change_staff_role, verified_staff_candidate
from app.db.session import get_db
from app.db.models import User, Category, Product, Address, Cart, CartItem, Order, OrderItem, Payment, DeliveryBatch, DeliveryBatchOrder, InventoryReservation, OrderStatusHistory, UserSession, InventoryMovement, OfflineSale, OfflineSaleItem, StoreSettings
from app.db.models import EmailLoginRate, GoogleIdentity, GoogleLoginAttempt, OTPCode, StaffAccessEvent
from app.schemas import (
    AddressCreate,
    AddressUpdate,
    CartItemCreate,
    CartItemUpdate,
    CategoryCreate,
    CheckoutRequest,
    DeliveryBatchCreate,
    DeliveryFailure,
    DeliverySequence,
    DevLoginRequest,
    EmailLoginStart,
    EmailLoginVerify,
    GoogleLoginRequest,
    InventoryAdjustment,
    OrderStatusUpdate,
    OfflineSaleCreate,
    PaymentCreate,
    ProductCreate,
    ProductEdit,
    ProfileUpdate,
    RefundConfirmation,
    RefundCreate,
    ShopkeeperGrant,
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
    secure = settings.secure_cookies
    response.set_cookie("ak_session", token, httponly=True, secure=secure, samesite="lax", max_age=settings.session_expiry, path="/")
    response.set_cookie("ak_csrf", secrets.token_urlsafe(32), httponly=False, secure=secure, samesite="lax", max_age=settings.session_expiry, path="/")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_production_settings()
    access_log = logging.getLogger("uvicorn.access")
    access_log.addFilter(omit_google_callback)
    try:
        yield
    finally:
        access_log.removeFilter(omit_google_callback)


def omit_google_callback(record: logging.LogRecord) -> bool:
    # Uvicorn's access message arguments include the request target with its query string.
    return not (
        isinstance(record.args, tuple) and len(record.args) > 2
        and str(record.args[2]).split("?", 1)[0] == "/api/v1/auth/google/callback"
    )


app = FastAPI(title="Apna Kirana API", version="1.0.0", lifespan=lifespan)
shopkeeper_router = APIRouter()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url.rstrip("/")],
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


def shopkeeper_user(user: User = Depends(current_user)) -> User:
    if user.role != "shopkeeper":
        raise HTTPException(status_code=403, detail="Shopkeeper access required")
    return user


def customer_user(user: User = Depends(current_user)) -> User:
    if user.role != "customer":
        raise HTTPException(status_code=403, detail="Customer access required")
    return user


def customer_or_guest(session_cookie: str | None, db: Session) -> User | None:
    user = session_user(session_cookie, db)
    return customer_user(user) if user is not None else None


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


def merge_guest_cart(db: Session, user: User, guest_key: str | None) -> None:
    if guest_key:
        guest_cart = db.scalar(
            select(Cart).where(Cart.user_id.is_(None), Cart.guest_key == guest_key).with_for_update()
        )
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


@app.get("/api/v1/auth/providers")
def auth_providers():
    return {"google": settings.google_login_available, "development": settings.dev_login_available, "email": settings.email_login_available}


def check_auth_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin != settings.frontend_url.rstrip("/"):
        raise HTTPException(status_code=403, detail="Invalid request origin")


@app.post("/api/v1/auth/email/start", status_code=202)
def request_email_code(payload: EmailLoginStart, request: Request, background: BackgroundTasks, db: Session = Depends(get_db)):
    if not settings.email_login_available:
        raise HTTPException(status_code=404, detail="Email sign-in is unavailable")
    check_auth_origin(request)
    now = datetime.utcnow()
    email = str(payload.email).strip().lower()
    client = request.client.host if request.client else "unknown"
    if email_login.take_attempt(db, "send-client", client, now, 20) and email_login.take_attempt(db, "send-address", email, now, 4, cooldown=60):
        db.execute(delete(EmailLoginRate).where(EmailLoginRate.last_requested < now - timedelta(days=1)))
        db.execute(delete(OTPCode).where(OTPCode.expires_at < now - timedelta(days=1)))
        db.execute(update(OTPCode).where(OTPCode.email == email, OTPCode.used.is_(False)).values(used=True))
        user = db.scalar(select(User).where(User.email == email))
        if not user or (user.is_active and user.role == "customer" and not db.scalar(select(GoogleIdentity.user_id).where(GoogleIdentity.user_id == user.id))):
            code = generate_otp()
            db.add(OTPCode(email=email, code_hash=hash_otp(email + ':' + code), expires_at=now + timedelta(seconds=settings.otp_expiry)))
            background.add_task(email_login.send_verification_code, email, code, payload.locale)
    db.commit()
    return {"accepted": True}


@app.post("/api/v1/auth/email/verify")
def verify_email_code(payload: EmailLoginVerify, request: Request, response: Response, db: Session = Depends(get_db)):
    if not settings.email_login_available:
        raise HTTPException(status_code=404, detail="Email sign-in is unavailable")
    check_auth_origin(request)
    email = str(payload.email).strip().lower()
    client = request.client.host if request.client else "unknown"
    now = datetime.utcnow()
    invalid = HTTPException(status_code=400, detail="Invalid or expired sign-in code")
    if not email_login.take_attempt(db, "verify-client", client, now, 60):
        db.commit()
        raise invalid
    challenge = db.scalar(select(OTPCode).where(OTPCode.email == email, OTPCode.used.is_(False)).order_by(OTPCode.id.desc()).limit(1))
    if not challenge:
        db.commit()
        raise invalid
    matches = hmac.compare_digest(challenge.code_hash, hash_otp(email + ':' + payload.code))
    claimed = db.execute(update(OTPCode).where(
        OTPCode.id == challenge.id, OTPCode.used.is_(False), OTPCode.expires_at > now, OTPCode.attempts < settings.otp_max_attempts,
    ).values(attempts=OTPCode.attempts + 1, used=matches)).rowcount
    if not matches or not claimed:
        db.commit()
        raise invalid
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if user and (not user.is_active or user.role != "customer" or db.scalar(select(GoogleIdentity.user_id).where(GoogleIdentity.user_id == user.id))):
        db.commit()
        raise invalid
    try:
        if not user:
            user = User(email=email, full_name="Customer", role="customer")
            db.add(user)
            db.flush()
        if user.role == "customer":
            merge_guest_cart(db, user, payload.guest_key)
        issue_session(user, db, response)
    except IntegrityError as exc:
        db.rollback()
        raise invalid from exc
    response.headers["Cache-Control"] = "no-store"
    return {"role": user.role}


GOOGLE_LOGIN_COOKIE = "ak_google_login"
GOOGLE_LOGIN_TTL = 600


@app.post("/api/v1/auth/google/start")
def google_login_start(payload: GoogleLoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    if not settings.google_login_available:
        raise HTTPException(status_code=404, detail="Google sign-in is unavailable")
    check_auth_origin(request)
    state, browser_key, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
    now = datetime.utcnow()
    db.execute(delete(GoogleLoginAttempt).where(GoogleLoginAttempt.expires_at <= now))
    db.add(GoogleLoginAttempt(
        state_hash=token_digest(state), browser_hash=token_digest(browser_key),
        nonce=nonce, verifier=verifier, guest_key=payload.guest_key, return_to=payload.return_to,
        expires_at=now + timedelta(seconds=GOOGLE_LOGIN_TTL),
    ))
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        GOOGLE_LOGIN_COOKIE, browser_key, max_age=GOOGLE_LOGIN_TTL, httponly=True, samesite="lax",
        secure=settings.secure_cookies, path="/api/v1/auth/google/callback",
    )
    return {"authorization_url": google_oauth.authorization_url(state, nonce, verifier)}


def google_redirect(path: str) -> RedirectResponse:
    response = RedirectResponse(
        settings.frontend_url.rstrip("/") + path, status_code=303,
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )
    response.delete_cookie(
        GOOGLE_LOGIN_COOKIE, httponly=True, samesite="lax",
        secure=settings.secure_cookies, path="/api/v1/auth/google/callback",
    )
    return response


@app.get("/api/v1/auth/google/callback")
def google_login_callback(
    state: str = "",
    code: str = "",
    error: str = "",
    browser_key: str | None = Cookie(default=None, alias=GOOGLE_LOGIN_COOKIE),
    db: Session = Depends(get_db),
):
    auth_logger = logging.getLogger("uvicorn.error")
    if not settings.google_login_available or not browser_key or len(state) != 43:
        auth_logger.warning("Google sign-in callback arrived without a valid browser context.")
        return google_redirect("/login?google=failed")
    key = token_digest(state)
    attempt = db.get(GoogleLoginAttempt, key)
    if not attempt or not hmac.compare_digest(attempt.browser_hash, token_digest(browser_key)):
        auth_logger.warning("Google sign-in callback did not match an active browser attempt.")
        return google_redirect("/login?google=failed")
    verifier, nonce, guest_key, return_to = attempt.verifier, attempt.nonce, attempt.guest_key, attempt.return_to
    consumed = db.execute(delete(GoogleLoginAttempt).where(
        GoogleLoginAttempt.state_hash == key,
        GoogleLoginAttempt.expires_at > datetime.utcnow(),
    )).rowcount
    db.commit()
    if consumed != 1 or not code or len(code) > 4096:
        reason = error if error in ("access_denied", "login_required", "interaction_required", "temporarily_unavailable") else "missing code or expired attempt"
        auth_logger.warning("Google sign-in callback could not continue: %s.", reason)
        return google_redirect("/login?google=failed")
    try:
        subject, email, name = google_oauth.verified_profile(code, verifier, nonce)
    except google_oauth.GoogleLoginError:
        return google_redirect("/login?google=failed")

    subject_key = token_digest(subject)
    identity = db.get(GoogleIdentity, subject_key)
    try:
        if identity:
            user = db.scalar(select(User).where(User.id == identity.user_id).with_for_update())
            if not user or not user.is_active:
                auth_logger.warning("Google sign-in found an unavailable local account.")
                return google_redirect("/login?google=failed")
        else:
            if db.scalar(select(User.id).where(User.email == email)):
                return google_redirect("/login?google=account")
            user = User(email=email, full_name=name or "Customer", role="customer")
            db.add(user)
            db.flush()
            db.add(GoogleIdentity(subject=subject_key, user_id=user.id))
        if user.role == "customer":
            merge_guest_cart(db, user, guest_key)
        staff_destinations = {"admin": "/admin", "shopkeeper": "/shopkeeper"}
        destination = staff_destinations.get(user.role) or return_to or "/checkout"
        response = google_redirect(destination)
        issue_session(user, db, response)
        return response
    except IntegrityError:
        db.rollback()
        auth_logger.warning("Google sign-in could not persist the local identity or session.")
        return google_redirect("/login?google=failed")


@app.post("/api/v1/auth/dev-login")
def dev_login(payload: DevLoginRequest, response: Response, db: Session = Depends(get_db)):
    if not settings.dev_login_available:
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
        if eligible.rowcount != 1 or db.scalar(select(GoogleIdentity.user_id).where(GoogleIdentity.user_id == user.id)):
            raise HTTPException(status_code=403, detail="Development sign-in is unavailable for this account")
    merge_guest_cart(db, user, payload.guest_key)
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
    response.delete_cookie("ak_session", path="/", httponly=True, secure=settings.secure_cookies, samesite="lax")
    response.delete_cookie("ak_csrf", path="/", secure=settings.secure_cookies, samesite="lax")
    return {"message": "Logged out"}


@app.get("/api/v1/auth/me")
def auth_me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "name": user.full_name, "phone": user.phone, "phone_verified": user.phone_verified_at is not None, "role": user.role, "locale": user.locale}


def staff_summary(user: User) -> dict:
    return {"id": user.id, "name": user.full_name, "email": user.email, "role": user.role, "is_active": user.is_active}


@app.get("/api/v1/admin/staff")
def list_staff(response: Response, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    users = db.scalars(select(User).where(User.role.in_(("admin", "shopkeeper"))).order_by(User.role, User.id))
    return [staff_summary(user) for user in users]


@app.post("/api/v1/admin/staff/shopkeepers")
def grant_shopkeeper(payload: ShopkeeperGrant, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    user = verified_staff_candidate(db, str(payload.email))
    if user is None:
        raise HTTPException(status_code=404, detail="Ask the shopkeeper to sign in with Google first")
    if user.role == "admin":
        raise HTTPException(status_code=409, detail="Use a separate account for shopkeeper access")
    change_staff_role(db, user, "shopkeeper", "SHOPKEEPER_GRANTED", admin.id)
    db.commit()
    return staff_summary(user)


@app.delete("/api/v1/admin/staff/shopkeepers/{user_id}")
def revoke_shopkeeper(user_id: int, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.id == user_id, User.role == "shopkeeper").with_for_update())
    if user is None:
        raise HTTPException(status_code=404, detail="Shopkeeper not found")
    change_staff_role(db, user, "customer", "SHOPKEEPER_REVOKED", admin.id)
    db.commit()
    return {"message": "Shopkeeper access removed"}


@app.get("/api/v1/admin/audit")
def staff_audit(response: Response, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    actor, subject = aliased(User), aliased(User)
    rows = db.execute(select(StaffAccessEvent, actor.email, subject.email)
                      .outerjoin(actor, actor.id == StaffAccessEvent.actor_user_id)
                      .join(subject, subject.id == StaffAccessEvent.subject_user_id)
                      .order_by(StaffAccessEvent.id.desc()).limit(200))
    return [{
        "id": event.id, "actor": actor_email, "subject": subject_email, "event": event.event,
        "actor_id": event.actor_user_id, "subject_id": event.subject_user_id,
        "previous_role": event.previous_role, "new_role": event.new_role,
        "created_at": event.created_at.isoformat() + "Z",
    } for event, actor_email, subject_email in rows]


@app.patch("/api/v1/users/me")
def update_profile(payload: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    phone = payload.phone
    if phone and phone != user.phone:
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


@shopkeeper_router.post("/categories")
def create_category(payload: CategoryCreate, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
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


@shopkeeper_router.get("/categories")
def admin_categories(_admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Category).order_by(Category.display_order, Category.id)).all()
    return [{"id": row.id, "name_en": row.name_en, "name_hi": row.name_hi, "slug": row.slug,
             "image_url": row.image_url, "is_featured": row.is_featured, "is_active": row.is_active, "display_order": row.display_order,
             "parent_id": row.parent_id} for row in rows]


@shopkeeper_router.put("/categories/{category_id}")
def edit_category(category_id: int, payload: CategoryCreate, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    category = db.scalar(select(Category).where(Category.id == category_id).with_for_update())
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    if not payload.is_active and db.scalar(select(Product.id).where(Product.category_id == category_id, Product.status == "published").limit(1)):
        raise HTTPException(status_code=409, detail="Move or unpublish products before archiving this category")
    changes = payload.model_dump(exclude={"slug", "parent_id"})
    for field, value in changes.items():
        setattr(category, field, value)
    db.commit()
    return {"id": category.id, "slug": category.slug}


@app.get("/api/v1/products")
def products(
    category: str | None = None, search: str | None = Query(default=None, max_length=255),
    offset: int = Query(default=0, ge=0), limit: int | None = Query(default=None, ge=1, le=100),
    db: Session = Depends(get_db),
):
    stmt = select(Product).join(Category).where(Product.status == "published", Category.is_active.is_(True))
    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if not cat or not cat.is_active:
            raise HTTPException(status_code=404, detail="Category not found")
        stmt = stmt.where(Product.category_id == cat.id)
    if search:
        term = search.strip()
        stmt = stmt.where(
            Product.name_en.icontains(term, autoescape=True) | Product.name_hi.icontains(term, autoescape=True)
            | Product.brand.icontains(term, autoescape=True) | Product.search_aliases.icontains(term, autoescape=True)
        )
    stmt = stmt.order_by(Product.is_featured.desc(), Product.id.desc())
    if offset or limit is not None:
        stmt = stmt.offset(offset).limit(limit or 24)
    rows = db.scalars(stmt).all()
    return [{"id": r.id, "name_en": r.name_en, "name_hi": r.name_hi, "slug": r.slug, "pack_size": r.pack_size, "unit": r.unit, "price_paise": r.price_paise, "mrp_paise": r.mrp_paise, "stock": max(r.stock-r.reserved, 0), "image_url": r.image_url, "category_id": r.category_id} for r in rows]


@app.get("/api/v1/products/{slug}")
def product_detail(slug: str, db: Session = Depends(get_db)):
    r = db.scalar(select(Product).join(Category).where(Product.slug == slug, Product.status == "published", Category.is_active.is_(True)))
    if not r:
        raise HTTPException(status_code=404, detail="Product not found")
    return {"id": r.id, "name_en": r.name_en, "name_hi": r.name_hi, "slug": r.slug, "pack_size": r.pack_size, "unit": r.unit, "price_paise": r.price_paise, "mrp_paise": r.mrp_paise, "stock": max(r.stock-r.reserved, 0), "image_url": r.image_url, "description_en": r.description_en, "description_hi": r.description_hi}


@shopkeeper_router.post("/product-images")
def upload_product_image(file: UploadFile = File(...), _admin: User = Depends(shopkeeper_user)):
    limit = min(settings.max_upload_size, 6 * 1024 * 1024)
    contents = file.file.read(limit + 1)
    if len(contents) > limit:
        raise HTTPException(status_code=413, detail="Choose a photo smaller than 6 MB")
    try:
        with Image.open(BytesIO(contents), formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > 20_000_000 or min(source.size) < 32 or getattr(source, "is_animated", False):
                raise HTTPException(status_code=422, detail="Choose a still photo between 32 pixels and 20 megapixels")
            photo = ImageOps.exif_transpose(source).convert("RGB")
            photo.thumbnail((1200, 1200))
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=422, detail="Choose a valid JPEG, PNG or WebP photo") from exc
    output = BytesIO()
    photo.save(output, "WEBP", quality=84, exif=b"", icc_profile=None, xmp=b"")
    filename = f"product-{secrets.token_hex(16)}.webp"
    with (upload_directory / filename).open("xb") as image_file:
        image_file.write(output.getvalue())
    return {"image_url": f"/uploads/{filename}"}


def validate_product(payload: ProductEdit, db: Session) -> None:
    category = db.scalar(select(Category).where(Category.id == payload.category_id).with_for_update())
    if not category or (payload.status == "published" and not category.is_active):
        raise HTTPException(status_code=422, detail="Category does not exist")
    if payload.mrp_paise is not None and payload.mrp_paise < payload.price_paise:
        raise HTTPException(status_code=422, detail="MRP cannot be lower than the selling price")
    if payload.status == "published" and not payload.image_url:
        raise HTTPException(status_code=422, detail="Upload a product image before publishing")


@shopkeeper_router.get("/products")
def admin_products(_admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Product).order_by(Product.id.desc())).all()
    return [{
        "id": row.id, "name_en": row.name_en, "name_hi": row.name_hi, "slug": row.slug, "sku": row.sku,
        "brand": row.brand, "search_aliases": row.search_aliases, "description_en": row.description_en, "description_hi": row.description_hi,
        "category_id": row.category_id, "pack_size": row.pack_size, "unit": row.unit,
        "price_paise": row.price_paise, "mrp_paise": row.mrp_paise, "stock": row.stock, "reserved": row.reserved,
        "available": row.stock - row.reserved, "status": row.status, "image_url": row.image_url,
        "purchase_cost_paise": row.purchase_cost_paise, "low_stock_threshold": row.low_stock_threshold,
        "barcode": row.barcode, "is_featured": row.is_featured,
    } for row in rows]


@shopkeeper_router.post("/products")
def create_product(payload: ProductCreate, admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    validate_product(payload, db)
    sku = payload.sku or f"AK-{secrets.token_hex(4).upper()}"
    if db.scalar(select(Product).where(Product.sku == sku)):
        raise HTTPException(status_code=409, detail="SKU already exists")
    default_slug = re.sub(r"[^a-z0-9]+", "-", payload.name_en.lower()).strip("-") or sku.lower()
    slug = payload.slug or default_slug
    if db.scalar(select(Product).where(Product.slug == slug)):
        if payload.slug:
            raise HTTPException(status_code=409, detail="Product slug already exists")
        slug = f"{default_slug[:238]}-{secrets.token_hex(5)}"
    product = Product(
        name_en=payload.name_en, name_hi=payload.name_hi or payload.name_en, slug=slug,
        category_id=payload.category_id, brand=payload.brand, search_aliases=payload.search_aliases, sku=sku, barcode=payload.barcode,
        description_en=payload.description_en, description_hi=payload.description_hi,
        pack_size=payload.pack_size, unit=payload.unit, price_paise=payload.price_paise,
        mrp_paise=payload.mrp_paise, purchase_cost_paise=payload.purchase_cost_paise,
        stock=payload.stock, low_stock_threshold=payload.low_stock_threshold,
        image_url=payload.image_url, status=payload.status, is_featured=payload.is_featured,
    )
    db.add(product)
    try:
        db.flush()
        if product.stock:
            db.add(InventoryMovement(product_id=product.id, actor_user_id=admin.id, movement_type="initial", quantity_delta=product.stock))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Product SKU or slug already exists") from exc
    return {"id": product.id, "sku": product.sku, "slug": product.slug, "stock": product.stock}


@shopkeeper_router.put("/products/{product_id}")
def edit_product(product_id: int, payload: ProductEdit, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    product = db.scalar(select(Product).where(Product.id == product_id).with_for_update())
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    validate_product(payload, db)
    changes = payload.model_dump(exclude={"sku", "slug"})
    changes["name_hi"] = payload.name_hi or payload.name_en
    for field, value in changes.items():
        setattr(product, field, value)
    db.commit()
    return {"id": product.id, "sku": product.sku, "slug": product.slug, "stock": product.stock}


@shopkeeper_router.post("/inventory/adjustments")
def adjust_inventory(payload: InventoryAdjustment, admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    product = db.scalar(select(Product).where(Product.id == payload.product_id).with_for_update())
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    quantity = -payload.quantity if payload.reason in {"sale", "damaged", "expired"} else payload.quantity
    if payload.operation_key:
        existing = db.scalar(select(InventoryMovement).where(
            InventoryMovement.product_id == product.id, InventoryMovement.actor_user_id == admin.id,
            InventoryMovement.reference == payload.operation_key,
        ).limit(1))
        if existing:
            if existing.quantity_delta != quantity or existing.movement_type != payload.reason:
                raise HTTPException(status_code=409, detail="This operation key belongs to a different stock adjustment")
            return {"id": product.id, "stock": product.stock, "available": product.stock - product.reserved}
    if product.stock + quantity < product.reserved:
        raise HTTPException(status_code=409, detail="Insufficient unreserved stock")
    product.stock += quantity
    db.add(InventoryMovement(
        product_id=product.id, actor_user_id=admin.id, movement_type=payload.reason, quantity_delta=quantity,
        reference=payload.operation_key,
    ))
    db.commit()
    return {"id": product.id, "stock": product.stock, "available": product.stock-product.reserved}


@app.get("/api/v1/users/me/addresses")
def list_addresses(user: User = Depends(customer_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Address).where(Address.user_id == user.id)).all()
    return [{"id": r.id, **address_snapshot(r), "is_default": r.is_default} for r in rows]


def address_snapshot(address: Address) -> dict:
    fields = (
        "recipient_name", "recipient_phone", "village", "mohalla", "landmark", "district", "state",
        "pin_code", "latitude", "longitude", "instructions", "label",
    )
    return {field: getattr(address, field) for field in fields}


@app.post("/api/v1/users/me/addresses")
def create_address(payload: AddressCreate, user: User = Depends(customer_user), db: Session = Depends(get_db)):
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
    user: User = Depends(customer_user),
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
def delete_address(address_id: int, user: User = Depends(customer_user), db: Session = Depends(get_db)):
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


@shopkeeper_router.get("/settings")
def get_store_settings(_admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    return store_settings_payload(db.get(StoreSettings, 1))


@app.get("/api/v1/store")
def public_store(db: Session = Depends(get_db)):
    store = db.get(StoreSettings, 1)
    if not store:
        return {"online_orders_enabled": False}
    public_fields = ("shop_phone", "shop_village", "opening_time", "closing_time", "order_cutoff_time", "delivery_start_time", "delivery_end_time", "online_orders_enabled")
    return {field: getattr(store, field) for field in public_fields}


@shopkeeper_router.patch("/settings")
def update_store_settings(
    payload: StoreSettingsUpdate,
    _admin: User = Depends(shopkeeper_user),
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
            if field == "holidays":
                try:
                    data = sorted({date.fromisoformat(value).isoformat() for value in data})
                except ValueError as exc:
                    raise HTTPException(status_code=422, detail="Enter holiday dates as YYYY-MM-DD") from exc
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
    user: User = Depends(customer_user),
    db: Session = Depends(get_db),
):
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
    quoted_items = []
    for item in items:
        product = db.get(Product, item.product_id)
        if not product or product.status != "published" or item.quantity > product.stock - product.reserved:
            raise HTTPException(status_code=409, detail="Stock changed before checkout")
        subtotal += product.price_paise * item.quantity
        quoted_items.append({
            "product_id": product.id, "name_en": product.name_en, "name_hi": product.name_hi,
            "price_paise": product.price_paise, "quantity": item.quantity,
        })
    quote = delivery_quote(db, address.village, address.pin_code, subtotal)
    return {"subtotal_paise": subtotal, "items": quoted_items, "unit_prices": {item["product_id"]: item["price_paise"] for item in quoted_items}, **quote}


@app.get("/api/v1/cart")
def get_cart(
    guest_key: str = Header(default="", alias="X-Guest-Key"),
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    cart = None
    user = customer_or_guest(session_cookie, db)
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
            items.append({"id": item.id, "product_id": product.id, "slug": product.slug, "name": product.name_en, "name_en": product.name_en, "name_hi": product.name_hi, "quantity": item.quantity, "price_paise": product.price_paise, "available": max(product.stock-product.reserved, 0), "image_url": product.image_url})
    return {"items": items, "subtotal_paise": subtotal}


@app.post("/api/v1/cart/items")
def add_cart_item(
    payload: CartItemCreate,
    guest_key: str = Header(default="", alias="X-Guest-Key"),
    session_cookie: str | None = Cookie(default=None, alias="ak_session"),
    db: Session = Depends(get_db),
):
    user = customer_or_guest(session_cookie, db)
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
    user = customer_or_guest(session_cookie, db)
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
def place_order(payload: CheckoutRequest, user: User = Depends(customer_user), db: Session = Depends(get_db)):
    if not user.phone:
        raise HTTPException(status_code=422, detail="Mobile number is required")

    # Serialize same-account retries before reading the cart, also on SQLite.
    db.execute(update(User).where(User.id == user.id).values(is_active=User.is_active))
    fingerprint = hashlib.sha256(payload.model_dump_json(exclude={"idempotency_key"}, exclude_none=True).encode()).hexdigest()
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
    if payload.expected_quote:
        current_quote = {"subtotal_paise": subtotal, "unit_prices": {product.id: product.price_paise for product in products}, **quote}
        if any(current_quote[field] != expected for field, expected in payload.expected_quote.model_dump(exclude_none=True).items()):
            raise HTTPException(status_code=409, detail="The price or delivery window changed. Review a new quote.")
    order = Order(
        order_number=f"AK{datetime.utcnow():%y%m%d}{secrets.token_hex(8).upper()}",
        user_id=user.id, address_id=address.id, subtotal_paise=subtotal,
        delivery_fee_paise=quote["delivery_fee_paise"], total_paise=quote["total_paise"],
        delivery_date=quote["delivery_date"], idempotency_key=payload.idempotency_key,
        delivery_start_time=quote["delivery_start_time"], delivery_end_time=quote["delivery_end_time"],
        request_fingerprint=fingerprint,
        address_snapshot=json.dumps(address_snapshot(address), ensure_ascii=False),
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
    enqueue_order_update(db, order, "PLACED")
    for item in cart_items:
        db.delete(item)
    db.commit()
    return checkout_result(order)


def checkout_result(order: Order) -> dict:
    return {
        "id": order.id, "order_number": order.order_number, "status": order.status,
        "subtotal_paise": order.subtotal_paise, "delivery_fee_paise": order.delivery_fee_paise,
        "total_paise": order.total_paise, "delivery_date": order.delivery_date,
        "delivery_start_time": order.delivery_start_time, "delivery_end_time": order.delivery_end_time,
    }


@app.get("/api/v1/orders")
def list_orders(user: User = Depends(customer_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())).all()
    return [{"id": r.id, "order_number": r.order_number, "status": r.status, "payment_status": r.payment_status, "total_paise": r.total_paise, "created_at": r.created_at.isoformat()} for r in rows]


@app.get("/api/v1/orders/{order_id}")
def customer_order(order_id: int, user: User = Depends(customer_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.id)).all()
    return {
        **checkout_result(order), "payment_status": order.payment_status,
        **order_payment_balances(order, *confirmed_payment_totals(db, order.id)),
        "can_cancel": order.status == "PLACED" and order.payment_status == "PENDING",
        "address": json.loads(order.address_snapshot),
        "items": [{"id": item.id, "name": item.name_snapshot, "quantity": item.quantity, "price_paise": item.unit_price_paise} for item in items],
    }


@app.post("/api/v1/orders/{order_id}/cancel")
def cancel_customer_order(order_id: int, user: User = Depends(customer_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id).with_for_update())
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == "CANCELLED":
        return {"id": order.id, "status": order.status}
    if order.status != "PLACED" or order.payment_status != "PENDING":
        raise HTTPException(status_code=409, detail="Only an unpaid order awaiting confirmation can be cancelled here")
    return transition_order(order, OrderStatusUpdate(status="CANCELLED"), user, db)


@app.post("/api/v1/orders/{order_id}/reorder")
def reorder_customer_order(order_id: int, user: User = Depends(customer_user), db: Session = Depends(get_db)):
    db.execute(update(User).where(User.id == user.id).values(is_active=User.is_active))
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user.id))
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == order.id).order_by(OrderItem.product_id)).all()
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id).with_for_update())
    if not cart:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    current = {item.product_id: item for item in db.scalars(select(CartItem).where(CartItem.cart_id == cart.id).with_for_update()).all()}
    products = {product.id: product for product in db.scalars(select(Product).join(Category).where(
        Product.id.in_([item.product_id for item in items]), Product.status == "published", Category.is_active.is_(True),
    ).order_by(Product.id)).all()}
    for item in items:
        product = products.get(item.product_id)
        cart_item = current.get(item.product_id)
        quantity = max(item.quantity, cart_item.quantity if cart_item else 0)
        if not product or quantity > min(product.stock - product.reserved, 10000):
            raise HTTPException(status_code=409, detail="One or more items cannot be reordered in those quantities")
        if cart_item:
            cart_item.quantity = quantity
        else:
            db.add(CartItem(cart_id=cart.id, product_id=item.product_id, quantity=quantity))
    db.commit()
    return {"message": "Added to cart"}


ORDER_TRANSITIONS = {
    "PLACED": {"CONFIRMED", "CANCELLED"},
    "CONFIRMED": {"PACKING", "CANCELLED"},
    "PACKING": {"READY_FOR_DELIVERY", "CANCELLED"},
    "READY_FOR_DELIVERY": {"OUT_FOR_DELIVERY", "CANCELLED"},
    "OUT_FOR_DELIVERY": {"DELIVERED", "DELIVERY_FAILED"},
    "DELIVERY_FAILED": {"RESCHEDULED", "CANCELLED"},
    "RESCHEDULED": {"READY_FOR_DELIVERY", "CANCELLED"},
}


@shopkeeper_router.get("/orders")
def admin_orders(_admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    amounts = (
        select(Payment.order_id, func.sum(case((Payment.kind == "RECEIPT", Payment.amount_paise), else_=0)).label("received"),
               func.sum(case((Payment.kind == "REFUND", Payment.amount_paise), else_=0)).label("refunded"))
        .where(Payment.status == "CONFIRMED").group_by(Payment.order_id).subquery()
    )
    rows = db.execute(select(Order, amounts.c.received, amounts.c.refunded).outerjoin(amounts, amounts.c.order_id == Order.id).order_by(Order.id.desc()))
    return [{
        **checkout_result(order), "payment_status": order.payment_status,
        **order_payment_balances(order, int(received or 0), int(refunded or 0)),
        "available_transitions": sorted(ORDER_TRANSITIONS.get(order.status, ())),
    } for order, received, refunded in rows]


@shopkeeper_router.get("/reconciliation")
def reconcile_payments(day: date, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    return {"day": day.isoformat(), "methods": daily_payment_totals(day, db)}


@app.get("/api/v1/admin/daily-collections")
def admin_daily_collections(response: Response, _admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "no-store"
    day = datetime.now(ZoneInfo(settings.business_timezone)).date()
    return [{"method": method, **amounts} for method, amounts in daily_payment_totals(day, db).items()]


def daily_payment_totals(day: date, db: Session) -> dict[str, dict[str, int]]:
    local = ZoneInfo(settings.business_timezone)
    start = datetime.combine(day, time.min, tzinfo=local)
    end = start + timedelta(days=1)
    start_utc, end_utc = (value.astimezone(timezone.utc).replace(tzinfo=None) for value in (start, end))
    transaction_time = func.coalesce(Payment.processed_at, Payment.created_at)
    rows = db.execute(select(Payment.method, Payment.kind, func.sum(Payment.amount_paise)).where(
        Payment.status == "CONFIRMED", transaction_time >= start_utc, transaction_time < end_utc,
    ).group_by(Payment.method, Payment.kind))
    totals: dict[str, dict[str, int]] = {method: {"received_paise": 0, "refunded_paise": 0} for method in ("cash", "upi")}
    for method, kind, amount in rows:
        entry = totals.setdefault(method, {"received_paise": 0, "refunded_paise": 0})
        entry["refunded_paise" if kind == "REFUND" else "received_paise"] = int(amount)
    return totals


@shopkeeper_router.post("/orders/{order_id}/status")
def change_order_status(order_id: int, payload: OrderStatusUpdate, admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return transition_order(order, payload, admin, db)


def transition_order(order: Order, payload: OrderStatusUpdate, actor: User, db: Session) -> dict:
    previous = order.status
    status = payload.status
    if status == previous:
        return {"id": order.id, "status": previous}
    if status not in ORDER_TRANSITIONS.get(previous, ()):
        raise HTTPException(status_code=409, detail="Invalid order status transition")
    assignment = db.scalar(select(DeliveryBatchOrder).where(DeliveryBatchOrder.order_id == order.id))
    if assignment and status == "OUT_FOR_DELIVERY" and db.get(DeliveryBatch, assignment.batch_id).status != "STARTED":
        raise HTTPException(status_code=409, detail="Start the delivery batch before dispatching a stop")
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
                    product_id=product.id, actor_user_id=actor.id, movement_type="fulfilment",
                    quantity_delta=-reservation.quantity, reference=order.order_number,
                ))
    order.status = status
    if assignment and status in {"OUT_FOR_DELIVERY", "DELIVERED", "DELIVERY_FAILED", "CANCELLED"}:
        assignment.delivery_status = status
        if status == "DELIVERY_FAILED":
            assignment.failure_reason = (payload.note or "")[:255] or None
    db.add(OrderStatusHistory(
        order_id=order.id, previous_status=previous, new_status=status, actor_user_id=actor.id, note=payload.note,
    ))
    enqueue_order_update(db, order, status)
    db.commit()
    return {"id": order.id, "status": order.status}


@shopkeeper_router.post("/orders/{order_id}/payments")
def record_payment(order_id: int, payload: PaymentCreate, admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    order = lock_payment_order(db, order_id)
    received, refunded = confirmed_payment_totals(db, order.id)
    existing = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.operation_key == payload.operation_key))
    if existing:
        if (
            existing.kind != "RECEIPT" or existing.status != "CONFIRMED"
            or existing.amount_paise != payload.amount_paise or existing.method != payload.method
            or existing.reference != payload.reference
        ):
            raise HTTPException(status_code=409, detail="This payment key belongs to a different operation")
    else:
        if payload.amount_paise > order_payment_balances(order, received, refunded)["outstanding_paise"]:
            raise HTTPException(status_code=409, detail="Payment exceeds the collectible balance")
        db.add(Payment(
            order_id=order.id, method=payload.method, amount_paise=payload.amount_paise,
            reference=payload.reference, kind="RECEIPT", status="CONFIRMED",
            actor_user_id=admin.id, operation_key=payload.operation_key,
        ))
        received += payload.amount_paise
        update_payment_status(order, received, refunded)
        enqueue_order_update(db, order, "PAYMENT")
        db.commit()
    return {"order_id": order.id, "payment_status": order.payment_status, "paid_paise": received - refunded}


def lock_payment_order(db: Session, order_id: int) -> Order:
    order = db.scalar(select(Order).where(Order.id == order_id).with_for_update())
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


def confirmed_payment_totals(db: Session, order_id: int) -> tuple[int, int]:
    totals = dict(db.execute(
        select(Payment.kind, func.sum(Payment.amount_paise))
        .where(Payment.order_id == order_id, Payment.status == "CONFIRMED")
        .group_by(Payment.kind)
    ).all())
    return int(totals.get("RECEIPT", 0)), int(totals.get("REFUND", 0))


def order_payment_balances(order: Order, received: int, refunded: int) -> dict[str, int]:
    adjusted_total = 0 if order.status == "CANCELLED" else max(order.total_paise - refunded, 0)
    return {
        "received_paise": received,
        "refunded_paise": refunded,
        "adjusted_total_paise": adjusted_total,
        "outstanding_paise": max(adjusted_total - (received - refunded), 0),
    }


def update_payment_status(order: Order, received: int, refunded: int) -> None:
    if refunded:
        order.payment_status = "REFUNDED" if refunded == received else "PARTIALLY_REFUNDED"
    elif received:
        order.payment_status = "PAID" if received >= order.total_paise else "PARTIALLY_PAID"


def refund_details(refund: Payment) -> dict:
    return {
        "id": refund.id,
        "order_id": refund.order_id,
        "receipt_id": refund.receipt_id,
        "amount_paise": refund.amount_paise,
        "method": refund.method,
        "status": refund.status,
        "reason": refund.note,
        "reference": refund.reference,
        "created_at": refund.created_at.replace(tzinfo=timezone.utc).isoformat(),
        "processed_at": refund.processed_at.replace(tzinfo=timezone.utc).isoformat() if refund.processed_at else None,
    }


def refund_payment_rows(db: Session, order_id: int) -> list[Payment]:
    return list(db.scalars(select(Payment).where(
        Payment.order_id == order_id,
        Payment.status.in_(("CONFIRMED", "PENDING")),
    ).order_by(Payment.id)))


def refundable_amount(payments: list[Payment], receipt: Payment) -> int:
    receipts = sum(payment.amount_paise for payment in payments if payment.kind == "RECEIPT" and payment.status == "CONFIRMED")
    refunds = [payment for payment in payments if payment.kind == "REFUND"]
    order_remaining = receipts - sum(refund.amount_paise for refund in refunds)
    receipt_remaining = receipt.amount_paise - sum(refund.amount_paise for refund in refunds if refund.receipt_id == receipt.id)
    return max(min(order_remaining, receipt_remaining), 0)


@shopkeeper_router.get("/orders/{order_id}/refunds")
def shopkeeper_refunds(order_id: int, response: Response, _actor: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    if not db.get(Order, order_id):
        raise HTTPException(status_code=404, detail="Order not found")
    response.headers["Cache-Control"] = "no-store"
    payments = refund_payment_rows(db, order_id)
    pending = next((payment for payment in payments if payment.kind == "REFUND" and payment.status == "PENDING"), None)
    history = db.scalars(select(Payment).where(
        Payment.order_id == order_id, Payment.kind == "REFUND", Payment.status != "PENDING",
    ).order_by(Payment.id.desc()))
    return {
        "receipts": [
            {"id": receipt.id, "method": receipt.method, "amount_paise": receipt.amount_paise,
             "refundable_paise": refundable_amount(payments, receipt)}
            for receipt in payments if receipt.kind == "RECEIPT" and receipt.status == "CONFIRMED"
        ],
        "pending_refund": refund_details(pending) if pending else None,
        "history": [refund_details(refund) for refund in history],
    }


@shopkeeper_router.post("/orders/{order_id}/refunds")
def prepare_refund(order_id: int, payload: RefundCreate, actor: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    order = lock_payment_order(db, order_id)
    existing = db.scalar(select(Payment).where(Payment.order_id == order.id, Payment.operation_key == payload.operation_key))
    if existing:
        if (existing.kind, existing.receipt_id, existing.amount_paise, existing.method, existing.note) != (
            "REFUND", payload.receipt_id, payload.amount_paise, payload.method, payload.reason,
        ):
            raise HTTPException(status_code=409, detail="This payment key belongs to a different operation")
        return refund_details(existing)

    payments = refund_payment_rows(db, order.id)
    if any(payment.kind == "REFUND" and payment.status == "PENDING" for payment in payments):
        raise HTTPException(status_code=409, detail="This order already has a pending refund")
    receipt = next((payment for payment in payments if payment.id == payload.receipt_id and payment.kind == "RECEIPT" and payment.status == "CONFIRMED"), None)
    if receipt is None:
        raise HTTPException(status_code=404, detail="Original payment not found")
    if payload.amount_paise > refundable_amount(payments, receipt):
        raise HTTPException(status_code=409, detail="Refund exceeds the remaining refundable amount")
    refund = Payment(
        order_id=order.id, receipt_id=receipt.id, method=payload.method, amount_paise=payload.amount_paise,
        note=payload.reason, kind="REFUND", status="PENDING", actor_user_id=actor.id, operation_key=payload.operation_key,
    )
    db.add(refund)
    db.commit()
    return refund_details(refund)


def find_order_refund(db: Session, order_id: int, refund_id: int) -> Payment:
    refund = db.scalar(select(Payment).where(Payment.id == refund_id, Payment.order_id == order_id, Payment.kind == "REFUND"))
    if not refund:
        raise HTTPException(status_code=404, detail="Refund not found")
    return refund


@shopkeeper_router.post("/orders/{order_id}/refunds/{refund_id}/confirm")
def confirm_refund(order_id: int, refund_id: int, payload: RefundConfirmation,
                   actor: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    order = lock_payment_order(db, order_id)
    refund = find_order_refund(db, order.id, refund_id)
    reference = (payload.reference or "").strip() or None
    if refund.status == "CONFIRMED" and refund.reference == reference:
        return refund_details(refund)
    if refund.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only a pending refund can be confirmed")

    if refund.method == "upi":
        if reference is None:
            raise HTTPException(status_code=422, detail="UPI payout reference is required")
        canonical_reference = reference.lower()
        duplicate = db.scalar(select(Payment.id).where(
            Payment.kind == "REFUND", Payment.status == "CONFIRMED", Payment.method == "upi",
            func.lower(func.trim(Payment.reference)) == canonical_reference,
        ).limit(1))
        if duplicate is not None:
            raise HTTPException(status_code=409, detail="This UPI refund reference has already been recorded")
        refund.refund_reference_key = token_digest(canonical_reference)

    received, refunded = confirmed_payment_totals(db, order.id)
    refund.reference = reference
    refund.status = "CONFIRMED"
    refund.processed_by_user_id = actor.id
    refund.processed_at = datetime.utcnow()
    update_payment_status(order, received, refunded + refund.amount_paise)
    enqueue_order_update(db, order, "REFUND")
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The refund could not be confirmed. Reload the order and check the payout reference.") from exc
    return refund_details(refund)


@shopkeeper_router.post("/orders/{order_id}/refunds/{refund_id}/cancel")
def cancel_refund(order_id: int, refund_id: int, actor: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    order = lock_payment_order(db, order_id)
    refund = find_order_refund(db, order.id, refund_id)
    if refund.status == "CANCELLED":
        return refund_details(refund)
    if refund.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only a pending refund can be cancelled")
    refund.status = "CANCELLED"
    refund.processed_by_user_id = actor.id
    refund.processed_at = datetime.utcnow()
    db.commit()
    return refund_details(refund)


@app.get("/api/v1/admin/refunds")
def admin_refunds(response: Response, _admin: User = Depends(admin_user), db: Session = Depends(get_db),
                  offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=100)):
    response.headers["Cache-Control"] = "no-store"
    initiator = aliased(User)
    processor = aliased(User)
    rows = db.execute(select(Payment, Order.order_number, initiator.full_name, initiator.email,
                             processor.full_name, processor.email)
                      .join(Order, Order.id == Payment.order_id)
                      .join(initiator, initiator.id == Payment.actor_user_id)
                      .outerjoin(processor, processor.id == Payment.processed_by_user_id)
                      .where(Payment.kind == "REFUND").order_by(Payment.id.desc()).offset(offset).limit(limit))
    return [{
        **refund_details(refund), "order_number": order_number,
        "actor": initiator_name or initiator_email or str(refund.actor_user_id), "actor_id": refund.actor_user_id,
        "processed_by": processor_name or processor_email, "processed_by_id": refund.processed_by_user_id,
    } for refund, order_number, initiator_name, initiator_email, processor_name, processor_email in rows]


@shopkeeper_router.post("/delivery/batches")
def create_delivery_batch(payload: DeliveryBatchCreate, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    delivery_date = payload.delivery_date
    try:
        date.fromisoformat(delivery_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="Choose a valid delivery date") from exc
    store = db.scalar(select(StoreSettings).where(StoreSettings.id == 1).with_for_update())
    if not store:
        raise HTTPException(status_code=409, detail="Configure the shop before creating a batch")
    existing = db.scalar(select(DeliveryBatch.id).where(DeliveryBatch.delivery_date == delivery_date, DeliveryBatch.status != "COMPLETED").limit(1))
    if existing:
        raise HTTPException(status_code=409, detail="An active delivery batch already exists")
    eligible = db.scalars(select(Order).where(
        Order.delivery_date == delivery_date, Order.status == "READY_FOR_DELIVERY",
        ~select(DeliveryBatchOrder.id).where(DeliveryBatchOrder.order_id == Order.id).exists(),
    ).order_by(Order.id).with_for_update()).all()
    if not eligible:
        raise HTTPException(status_code=409, detail="No packed orders are ready for this delivery date")
    batch = DeliveryBatch(delivery_date=delivery_date)
    db.add(batch)
    db.flush()
    for sequence, order in enumerate(eligible, start=1):
        db.add(DeliveryBatchOrder(batch_id=batch.id, order_id=order.id, sequence=sequence))
    db.commit()
    db.refresh(batch)
    return {"id": batch.id, "delivery_date": batch.delivery_date, "status": batch.status}


@shopkeeper_router.post("/delivery/batches/{batch_id}/start")
def start_delivery_batch(batch_id: int, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    batch = db.scalar(select(DeliveryBatch).where(DeliveryBatch.id == batch_id).with_for_update())
    if not batch:
        raise HTTPException(status_code=404, detail="Delivery batch not found")
    if batch.status == "STARTED":
        return {"id": batch.id, "status": batch.status}
    store = db.get(StoreSettings, 1)
    now = datetime.now(ZoneInfo(settings.business_timezone))
    if not store or batch.status != "PLANNED" or batch.delivery_date > now.date().isoformat() or now.strftime("%H:%M") < store.closing_time:
        raise HTTPException(status_code=409, detail="Start a planned batch after the shop closes on its delivery date")
    batch.status = "STARTED"
    batch.started_at = datetime.utcnow()
    db.commit()
    return {"id": batch.id, "status": batch.status}


@shopkeeper_router.post("/delivery/batches/{batch_id}/sequence")
def set_delivery_sequence(batch_id: int, payload: DeliverySequence, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    batch = db.scalar(select(DeliveryBatch).where(DeliveryBatch.id == batch_id).with_for_update())
    if not batch:
        raise HTTPException(status_code=404, detail="Delivery batch not found")
    if batch.status != "PLANNED":
        raise HTTPException(status_code=409, detail="Only a planned batch can be reordered")
    assignments = {assignment.order_id: assignment for assignment in db.scalars(select(DeliveryBatchOrder).where(DeliveryBatchOrder.batch_id == batch_id)).all()}
    if len(payload.order_ids) != len(assignments) or set(payload.order_ids) != set(assignments):
        raise HTTPException(status_code=422, detail="Include each delivery stop exactly once")
    for sequence, order_id in enumerate(payload.order_ids, start=1):
        assignments[order_id].sequence = sequence
    db.commit()
    return {"id": batch.id}


@shopkeeper_router.post("/delivery/batches/{batch_id}/complete")
def complete_delivery_batch(batch_id: int, _admin: User = Depends(shopkeeper_user), db: Session = Depends(get_db)):
    batch = db.scalar(select(DeliveryBatch).where(DeliveryBatch.id == batch_id).with_for_update())
    if not batch:
        raise HTTPException(status_code=404, detail="Delivery batch not found")
    if batch.status == "COMPLETED":
        return {"id": batch.id, "status": batch.status}
    remaining = db.scalar(select(DeliveryBatchOrder.id).where(
        DeliveryBatchOrder.batch_id == batch.id, DeliveryBatchOrder.delivery_status.notin_(["DELIVERED", "DELIVERY_FAILED", "CANCELLED"]),
    ).limit(1))
    if batch.status != "STARTED" or remaining:
        raise HTTPException(status_code=409, detail="Finish the remaining stops before closing this batch")
    batch.status = "COMPLETED"
    batch.completed_at = datetime.utcnow()
    db.commit()
    return {"id": batch.id, "status": batch.status}


@shopkeeper_router.get("/delivery/today")
def delivery_today(delivery_date: str | None = None, db: Session = Depends(get_db), _admin: User = Depends(shopkeeper_user)):
    requested_date = delivery_date or datetime.now(ZoneInfo(settings.business_timezone)).date().isoformat()
    batch = db.scalar(select(DeliveryBatch).where(DeliveryBatch.delivery_date == requested_date).order_by(DeliveryBatch.id.desc()).limit(1))
    if not batch:
        return {"batch": None, "stops": [], "picking": []}
    assignments = db.scalars(select(DeliveryBatchOrder).where(DeliveryBatchOrder.batch_id == batch.id).order_by(DeliveryBatchOrder.sequence)).all()
    stops = []
    for assignment in assignments:
        order = db.get(Order, assignment.order_id)
        address = json.loads(order.address_snapshot)
        stops.append({"sequence": assignment.sequence, "order_id": order.id, "order_number": order.order_number, "status": assignment.delivery_status, "recipient": address.get("recipient_name"), "phone": address.get("recipient_phone"), "village": address.get("village"), "landmark": address.get("landmark"), "latitude": address.get("latitude"), "longitude": address.get("longitude"), "amount_paise": order.total_paise, "payment_status": order.payment_status})
    ids = [assignment.order_id for assignment in assignments if assignment.delivery_status != "CANCELLED"]
    packed = db.execute(select(Product.sku, Product.pack_size, Product.unit, OrderItem.name_snapshot, OrderItem.quantity).join(Product).where(OrderItem.order_id.in_(ids)))
    picking: dict[str, dict] = {}
    for sku, pack_size, unit, name, quantity in packed:
        line = picking.setdefault(sku, {"sku": sku, "name": name, "pack_size": pack_size, "unit": unit, "quantity": 0})
        line["quantity"] += quantity
    return {"batch": {"id": batch.id, "status": batch.status, "delivery_date": batch.delivery_date}, "stops": stops, "picking": list(picking.values())}


app.include_router(shopkeeper_router, prefix="/api/v1/shopkeeper")
app.include_router(shopkeeper_router, prefix="/api/v1/admin", include_in_schema=False)
