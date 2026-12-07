from getpass import getpass
from pathlib import Path
import sys

BACKEND_PATH = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_PATH))

from app.core.bootstrap_admin import create_initial_main_admin  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402


def main() -> int:
    print("EyeSecure Main Admin Bootstrap")
    print("This can only be used when the users table is empty.\n")

    full_name = input("Full name: ").strip()
    email = input("Email address: ").strip()
    password = getpass("Password: ")
    password_confirmation = getpass("Confirm password: ")

    if password != password_confirmation:
        print("Error: passwords do not match.")
        return 1

    db = SessionLocal()
    try:
        user = create_initial_main_admin(
            db,
            full_name=full_name,
            email=email,
            password=password,
        )
        print("\nMain Admin created successfully.")
        print(f"Email: {user.email}")
        print("You can now sign in to EyeSecure.")
        return 0
    except (ValueError, RuntimeError) as exc:
        print(f"\nError: {exc}")
        return 1
    except Exception:
        print(
            "\nError: Main Admin could not be created. "
            "Check the database connection and migration status."
        )
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
