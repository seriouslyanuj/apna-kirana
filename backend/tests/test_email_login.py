from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core import email_login
from app.core.config import settings
from app.db.models import OTPCode
from app.main import app


def test_email_code_cooldown_attempt_limit_and_single_use(monkeypatch, isolated_database):
    messages = []
    monkeypatch.setattr(settings, 'smtp_host', 'smtp.example.com')
    monkeypatch.setattr(settings, 'smtp_from_email', 'shop@example.com')
    monkeypatch.setattr(settings, 'smtp_username', 'smtp-user')
    monkeypatch.setattr(settings, 'smtp_password', 'fixture-only')
    monkeypatch.setattr(settings, 'otp_max_attempts', 2)
    monkeypatch.setattr(email_login, 'send_verification_code', lambda *args: messages.append(args))
    start = '/api/v1/auth/email/start'
    verify = '/api/v1/auth/email/verify'
    account = {'email': 'test-email@example.com'}
    with TestClient(app) as client:
        assert client.post(start, json=account).status_code == 202
        assert client.post(start, json=account).status_code == 202
        assert len(messages) == 1
        _, code, language = messages[0]
        assert language == 'hi' and len(code) == 6
        wrong = '999999' if code != '999999' else '888888'
        assert client.post(verify, json={**account, 'code': wrong}).status_code == 400
        assert client.post(verify, json={**account, 'code': wrong}).status_code == 400
        assert client.post(verify, json={**account, 'code': code}).status_code == 400

        other_account = {'email': 'test-success@example.com'}
        assert client.post(start, json=other_account).status_code == 202
        assert client.post(verify, json={**other_account, 'code': messages[-1][1]}).status_code == 200
        assert client.get('/api/v1/auth/me').json()['email'] == other_account['email']
        verify_headers = {'X-CSRF-Token': client.cookies['ak_csrf']}
        assert client.post(verify, json={**other_account, 'code': messages[-1][1]}, headers=verify_headers).status_code == 400

        expired = {'email': 'test-expired@example.com'}
        assert client.post(start, json=expired, headers=verify_headers).status_code == 202
        with isolated_database() as db:
            challenge = db.scalar(select(OTPCode).where(OTPCode.email == expired['email']))
            challenge.expires_at = datetime.utcnow() - timedelta(seconds=1)
            db.commit()
        assert client.post(verify, json={**expired, 'code': messages[-1][1]}, headers=verify_headers).status_code == 400
