from app.core.passwords import hash_password, verify_password


def test_password_is_hashed():
    password = "SecurePass123!"

    hashed_password = hash_password(password)

    assert hashed_password != password
    assert hashed_password.startswith("$argon2id$")


def test_correct_password_verifies():
    password = "SecurePass123!"

    hashed_password = hash_password(password)

    assert verify_password(password, hashed_password) is True


def test_incorrect_password_fails():
    hashed_password = hash_password("SecurePass123!")

    assert verify_password("WrongPass123!", hashed_password) is False


def test_password_hashes_are_unique():
    password = "SecurePass123!"

    first_hash = hash_password(password)
    second_hash = hash_password(password)

    assert first_hash != second_hash
    assert verify_password(password, first_hash) is True
    assert verify_password(password, second_hash) is True
