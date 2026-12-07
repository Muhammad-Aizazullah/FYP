import secrets

from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.core.config import get_settings


def create_csrf_token() -> str:
    settings = get_settings()

    serializer = URLSafeTimedSerializer(
        settings.app_secret_key,
        salt="eyesecure-csrf",
    )

    return serializer.dumps(secrets.token_urlsafe(32))


def verify_csrf_token(token: str) -> bool:
    settings = get_settings()

    serializer = URLSafeTimedSerializer(
        settings.app_secret_key,
        salt="eyesecure-csrf",
    )

    try:
        serializer.loads(
            token,
            max_age=settings.session_max_age,
        )
        return True
    except BadSignature:
        return False
