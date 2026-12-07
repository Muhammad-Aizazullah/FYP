import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage

from app.core.config import get_settings


def _send_email(message: EmailMessage) -> None:
    settings = get_settings()

    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP email is not configured.")

    context = ssl.create_default_context()

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()

        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)

        server.send_message(message)


def send_invitation_email(
    recipient: str,
    full_name: str,
    invitation_url: str,
    expires_at: datetime,
) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["Subject"] = "Your EyeSecure account invitation"
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(
        f"Hello {full_name},\n\n"
        "You have been invited to join EyeSecure. "
        "Use the link below to create your account:\n\n"
        f"{invitation_url}\n\n"
        f"This invitation expires at {expires_at.isoformat()}. "
        "The link can only be used once.\n"
    )
    _send_email(message)


def send_password_reset_email(
    recipient: str,
    full_name: str,
    reset_url: str,
    expires_at: datetime,
) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["Subject"] = "Reset your EyeSecure password"
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(
        f"Hello {full_name},\n\n"
        "A password reset was requested for your EyeSecure account. "
        "Use the link below to choose a new password:\n\n"
        f"{reset_url}\n\n"
        f"This link expires at {expires_at.isoformat()} and can only be used once. "
        "If you did not request this change, you can ignore this email.\n"
    )
    _send_email(message)
