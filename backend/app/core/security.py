import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from jose import JWTError, jwt

from app.core.config import settings


ALGORITHM = "HS256"


def create_session_token(user_id: int, role: str) -> str:
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.utcnow() + timedelta(seconds=settings.session_expiry),
    }
    return jwt.encode(payload, settings.app_secret_key, algorithm=ALGORITHM)


def decode_session_token(token: str) -> dict:
    return jwt.decode(token, settings.app_secret_key, algorithms=[ALGORITHM])


def generate_otp() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(code: str) -> str:
    return hmac.new(settings.app_secret_key.encode(), code.encode(), hashlib.sha256).hexdigest()
