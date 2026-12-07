from sqlalchemy import text

from app.db.session import engine

with engine.connect() as connection:
    print(
        "Database:",
        connection.execute(text("SELECT current_database()")).scalar(),
    )

    print(
        "Users table exists:",
        connection.execute(text("SELECT to_regclass('public.users') IS NOT NULL")).scalar(),
    )

    print(
        "User count:",
        connection.execute(text("SELECT COUNT(*) FROM users")).scalar(),
    )

engine.dispose()
