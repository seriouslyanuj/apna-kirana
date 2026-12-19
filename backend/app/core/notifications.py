from datetime import datetime, timedelta
from email.message import EmailMessage
import logging
import smtplib

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import email_login
from app.core.config import settings
from app.db.models import EmailNotification, Order, User
from app.db.session import SessionLocal


MESSAGES = {
    "PLACED": ("Order placed", "ऑर्डर मिला"),
    "OWNER_ORDER": ("New order to review", "समीक्षा के लिए नया ऑर्डर"),
    "CONFIRMED": ("Order confirmed", "ऑर्डर पक्का हुआ"),
    "OUT_FOR_DELIVERY": ("Out for delivery", "डिलीवरी रास्ते में"),
    "DELIVERED": ("Order delivered", "ऑर्डर डिलीवर हुआ"),
    "DELIVERY_FAILED": ("Delivery attempt unsuccessful", "डिलीवरी पूरी नहीं हुई"),
    "CANCELLED": ("Order cancelled", "ऑर्डर रद्द हुआ"),
    "PAYMENT": ("Payment recorded", "भुगतान दर्ज किया गया"),
    "REFUND": ("Refund recorded", "रिफंड दर्ज किया गया"),
}


def enqueue_order_update(db: Session, order: Order, event: str) -> None:
    if not settings.email_notifications_enabled or event not in MESSAGES:
        return
    available_at = datetime.utcnow().replace(microsecond=0)
    db.add(EmailNotification(user_id=order.user_id, order_number=order.order_number, event=event, available_at=available_at))
    if event == "PLACED":
        owners = db.scalars(select(User.id).where(User.role == "shopkeeper", User.is_active.is_(True), User.email.is_not(None)))
        db.add_all(EmailNotification(user_id=owner, order_number=order.order_number, event="OWNER_ORDER", available_at=available_at) for owner in owners)


def deliver_next() -> bool:
    if not settings.email_notifications_enabled or not settings.email_login_available:
        return False
    with SessionLocal() as db:
        now = datetime.utcnow().replace(microsecond=0)
        queued = db.scalar(select(EmailNotification).where(
            EmailNotification.sent_at.is_(None), EmailNotification.available_at <= now, EmailNotification.attempts < 8,
        ).order_by(EmailNotification.available_at, EmailNotification.id).limit(1))
        if not queued:
            return False
        claimed = db.execute(update(EmailNotification).where(
            EmailNotification.id == queued.id, EmailNotification.available_at <= now, EmailNotification.sent_at.is_(None),
        ).values(available_at=now + timedelta(minutes=5), attempts=EmailNotification.attempts + 1)).rowcount
        if not claimed:
            return True
        db.commit()
        user = db.get(User, queued.user_id)
        try:
            if user and user.email and user.is_active and (queued.event != "OWNER_ORDER" or user.role == "shopkeeper"):
                subject = MESSAGES[queued.event][1 if user.locale == "hi" else 0]
                message = EmailMessage()
                message["From"] = settings.smtp_from_email
                message["To"] = user.email
                message["Subject"] = subject
                message.set_content(f"{subject}\n{queued.order_number}")
                email_login.send_mail(message)
            queued.sent_at = datetime.utcnow()
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            logging.getLogger(__name__).warning("Notification delivery failed (%s)", type(exc).__name__)
            queued.available_at = datetime.utcnow() + timedelta(minutes=min(2 ** queued.attempts, 60))
        db.commit()
    return True
