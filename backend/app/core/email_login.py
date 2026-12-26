from datetime import datetime, timedelta
from email.message import EmailMessage
import hashlib
import hmac
import logging
import smtplib
import ssl

from sqlalchemy import case, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import EmailLoginRate


def take_attempt(db: Session, scope: str, subject: str, now: datetime, limit: int, cooldown: int = 0) -> bool:
    key = hmac.new(settings.app_secret_key.encode(), f"email-login:{scope}:{subject}".encode(), hashlib.sha256).hexdigest()
    if not db.get(EmailLoginRate, key):
        try:
            with db.begin_nested():
                db.add(EmailLoginRate(key=key, window_started=now, last_requested=now - timedelta(seconds=cooldown + 1), count=0))
                db.flush()
        except IntegrityError:
            pass
    new_window = EmailLoginRate.window_started <= now - timedelta(minutes=15)
    conditions = [EmailLoginRate.key == key, new_window | (EmailLoginRate.count < limit)]
    if cooldown:
        conditions.append(EmailLoginRate.last_requested <= now - timedelta(seconds=cooldown))
    return db.execute(update(EmailLoginRate).where(*conditions).ordered_values(
        (EmailLoginRate.count, case((new_window, 1), else_=EmailLoginRate.count + 1)),
        (EmailLoginRate.window_started, case((new_window, now), else_=EmailLoginRate.window_started)),
        (EmailLoginRate.last_requested, now),
    )).rowcount == 1


def send_verification_code(recipient: str, code: str, locale: str) -> None:
    message = EmailMessage()
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    if locale == "hi":
        message["Subject"] = "अपना किराना का साइन-इन कोड"
        message.set_content(f"आपका साइन-इन कोड {code} है। कोड किसी के साथ साझा न करें।")
    else:
        message["Subject"] = "Your Apna Kirana sign-in code"
        message.set_content(f"Your sign-in code is {code}. Keep this code private.")
    try:
        send_mail(message)
    except (OSError, smtplib.SMTPException) as exc:
        logging.getLogger("uvicorn.error").warning("Email sign-in delivery failed (%s)", type(exc).__name__)


def send_mail(message: EmailMessage) -> None:
    context = ssl.create_default_context()
    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=10, context=context) as mail:
            mail.login(settings.smtp_username, settings.smtp_password)
            mail.send_message(message)
    else:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as mail:
            mail.starttls(context=context)
            mail.login(settings.smtp_username, settings.smtp_password)
            mail.send_message(message)
