from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from types import SimpleNamespace

import pytest

from app.core.email import send_invitation_email


def test_invitation_email_uses_starttls_and_sends_message(monkeypatch):
    calls = {}

    class FakeSMTP:
        def __init__(self, host, port, timeout):
            calls["connection"] = (host, port, timeout)

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback):
            return False

        def ehlo(self):
            calls["ehlo"] = calls.get("ehlo", 0) + 1

        def starttls(self, context):
            calls["tls"] = context

        def login(self, username, password):
            calls["login"] = (username, password)

        def send_message(self, message):
            calls["message"] = message

    monkeypatch.setattr("app.core.email.smtplib.SMTP", FakeSMTP)
    monkeypatch.setattr(
        "app.core.email.get_settings",
        lambda: SimpleNamespace(
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_username="mailer",
            smtp_password="secret",
            smtp_from_email="noreply@example.com",
        ),
    )

    expiry = datetime.now(UTC) + timedelta(hours=24)
    send_invitation_email(
        recipient="operator@example.com",
        full_name="Test Operator",
        invitation_url="https://eyesecure.example/accept-invitation?token=secret-token",
        expires_at=expiry,
    )

    message = calls["message"]

    assert isinstance(message, EmailMessage)
    assert calls["connection"] == ("smtp.example.com", 587, 15)
    assert calls["ehlo"] == 2
    assert calls["login"] == ("mailer", "secret")
    assert calls["tls"] is not None
    assert message["To"] == "operator@example.com"
    assert "secret-token" in message.get_content()


def test_invitation_email_requires_smtp_configuration(monkeypatch):
    monkeypatch.setattr(
        "app.core.email.get_settings",
        lambda: SimpleNamespace(
            smtp_host="",
            smtp_port=587,
            smtp_username="",
            smtp_password="",
            smtp_from_email="",
        ),
    )

    with pytest.raises(RuntimeError, match="not configured"):
        send_invitation_email(
            recipient="operator@example.com",
            full_name="Test Operator",
            invitation_url="https://eyesecure.example/invite",
            expires_at=datetime.now(UTC) + timedelta(hours=24),
        )
