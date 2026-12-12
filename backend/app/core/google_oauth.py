from base64 import urlsafe_b64encode
from hashlib import sha256
from hmac import compare_digest
import logging
from urllib.parse import urlencode

import httpx
from email_validator import validate_email
from jose import JWTError, jwt

from app.core.config import settings


GOOGLE_AUTHORIZE = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_KEYS = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")
logger = logging.getLogger("uvicorn.error")


class GoogleLoginError(Exception):
    pass


def authorization_url(state: str, nonce: str, verifier: str) -> str:
    challenge = urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
    query = urlencode({
        "response_type": "code",
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    return f"{GOOGLE_AUTHORIZE}?{query}"


def verified_profile(code: str, verifier: str, nonce: str) -> tuple[str, str, str | None]:
    stage = "token exchange"
    try:
        with httpx.Client(timeout=8) as client:
            response = client.post(GOOGLE_TOKEN, data={
                "grant_type": "authorization_code", "code": code,
                "client_id": settings.google_client_id, "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri, "code_verifier": verifier,
            })
            response.raise_for_status()
            stage = "token parsing"
            tokens = response.json()
            token = tokens["id_token"]
            access_token = tokens.get("access_token")
            if not isinstance(token, str) or (access_token is not None and not isinstance(access_token, str)):
                raise GoogleLoginError
            key_id = jwt.get_unverified_header(token)["kid"]
            stage = "signing keys"
            response = client.get(GOOGLE_KEYS)
            response.raise_for_status()
            key = next(key for key in response.json()["keys"] if key.get("kid") == key_id and key.get("kty") == "RSA")
        stage = "ID token verification"
        claims = jwt.decode(
            token, key, algorithms=["RS256"], audience=settings.google_client_id, issuer=GOOGLE_ISSUERS,
            access_token=access_token,
            options={"require_exp": True, "require_iat": True, "require_aud": True, "require_iss": True, "require_sub": True},
        )
        stage = "identity claims"
        received_nonce = claims.get("nonce")
        if (
            not isinstance(received_nonce, str) or not compare_digest(received_nonce.encode(), nonce.encode())
            or claims.get("azp", settings.google_client_id) != settings.google_client_id
            or (isinstance(claims["aud"], list) and len(claims["aud"]) > 1 and "azp" not in claims)
            or claims.get("email_verified") is not True
        ):
            raise GoogleLoginError
        subject = claims["sub"]
        if not 1 <= len(subject) <= 255:
            raise GoogleLoginError
        stage = "email validation"
        email = validate_email(claims["email"], check_deliverability=False).normalized.lower()
        if len(email) > 255:
            raise GoogleLoginError
        name = claims.get("name")
        display_name = name.strip()[:255] if isinstance(name, str) else ""
        return subject, email, display_name or None
    except httpx.HTTPStatusError as exc:
        error = None
        if stage == "token exchange":
            try:
                body = exc.response.json()
                if isinstance(body, dict):
                    error = body.get("error")
            except ValueError:
                pass
        known_errors = ("invalid_client", "unauthorized_client", "invalid_grant", "redirect_uri_mismatch", "invalid_request")
        logger.warning("Google sign-in failed at %s: HTTP %d (%s)", stage, exc.response.status_code, error if error in known_errors else "unclassified")
        raise GoogleLoginError from exc
    except (httpx.HTTPError, JWTError, GoogleLoginError, KeyError, ValueError, TypeError, StopIteration, AttributeError) as exc:
        logger.warning("Google sign-in failed at %s: %s", stage, type(exc).__name__)
        raise GoogleLoginError from exc
