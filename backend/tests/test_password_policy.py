from app.core.password_policy import validate_password


def test_valid_password():
    assert validate_password("SecurePass123!") == []


def test_short_password():
    errors = validate_password("Ab1!")

    assert any("8 characters" in error for error in errors)


def test_missing_uppercase():
    errors = validate_password("securepass123!")

    assert any("uppercase" in error for error in errors)


def test_missing_lowercase():
    errors = validate_password("SECUREPASS123!")

    assert any("lowercase" in error for error in errors)


def test_missing_digit():
    errors = validate_password("SecurePassword!")

    assert any("digit" in error for error in errors)


def test_missing_special_character():
    errors = validate_password("SecurePass123")

    assert any("special character" in error for error in errors)


def test_multiple_validation_errors():
    errors = validate_password("abc")

    assert len(errors) == 4
