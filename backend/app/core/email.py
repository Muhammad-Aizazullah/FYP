import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage

from app.core.config import get_settings


def send_invitation_email(
    recipient: str,
    full_name: str,
    invitation_url: str,
    expires_at: datetime,
) -> None:
    settings = get_settings()

    if not settings.smtp_host or not settings.smtp_from_email:
        raise RuntimeError("SMTP invitation email is not configured.")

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

    context = ssl.create_default_context()

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()

        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)

        server.send_message(message)
