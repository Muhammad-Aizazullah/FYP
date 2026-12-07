from app.core.config import Settings


def test_render_postgres_url_uses_psycopg_driver():
    settings = Settings(
        _env_file=None,
        database_url="postgres://user:password@host:5432/eyesecure",
    )

    assert settings.database_url == "postgresql+psycopg://user:password@host:5432/eyesecure"


def test_postgresql_url_uses_psycopg_driver():
    settings = Settings(
        _env_file=None,
        database_url="postgresql://user:password@host:5432/eyesecure",
    )

    assert settings.database_url == "postgresql+psycopg://user:password@host:5432/eyesecure"


def test_explicit_psycopg_url_is_preserved():
    value = "postgresql+psycopg://user:password@host:5432/eyesecure"
    settings = Settings(_env_file=None, database_url=value)

    assert settings.database_url == value
