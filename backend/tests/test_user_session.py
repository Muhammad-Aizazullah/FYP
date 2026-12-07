from app.models import User, UserSession


def test_user_session_table_name():
    assert UserSession.__tablename__ == "user_sessions"


def test_user_session_has_required_columns():
    columns = UserSession.__table__.columns

    required_columns = {
        "id",
        "user_id",
        "token_hash",
        "expires_at",
        "created_at",
        "last_seen_at",
        "revoked_at",
    }

    assert required_columns.issubset(set(columns.keys()))


def test_user_session_has_user_foreign_key():
    foreign_keys = UserSession.__table__.c.user_id.foreign_keys

    assert any(foreign_key.target_fullname == "users.id" for foreign_key in foreign_keys)


def test_user_session_token_hash_is_unique():
    assert UserSession.__table__.c.token_hash.unique is True
