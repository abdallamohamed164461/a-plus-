"""
Unit Testing Lab - A Plus Project
Covers Normal, Boundary, and Invalid test cases using:
- Arrange, Act, Assert (AAA)
- @pytest.mark.parametrize
- Pure unit tests (no database required)
"""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.information_security.brute_force import (
    LOCK_HOURS,
    MAX_ATTEMPTS,
    check_account_locked,
    get_current_time,
    register_failed_attempt,
    reset_failed_attempts,
)
from app.information_security.hashing import (
    constant_time_equals,
    hash_password,
    verify_password,
)
from app.information_security.password_policy import validate_password_strength


def make_fake_user(failed_attempts=0, locked_until=None):
    """Helper to create a lightweight user object without touching the DB."""
    return SimpleNamespace(
        failed_login_attempts=failed_attempts,
        locked_until=locked_until,
    )


# ---------------------------------------------------------------------------
# 1. Password Policy Unit Tests (Normal, Boundary, Invalid)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "password, case_type",
    [
        ("StrongP@ss1", "normal"),
        ("Aa1!aaaa", "boundary_exact_8_chars"),
        ("MySecure#2026Pass!", "normal_long"),
    ],
)
def test_validate_password_accepts_valid_passwords(password, case_type):
    # Arrange
    candidate = password

    # Act
    errors = validate_password_strength(candidate)

    # Assert
    assert errors == [], f"Expected no errors for {case_type} password"


@pytest.mark.parametrize(
    "password, expected_substring",
    [
        ("", "8 characters"),                          # invalid: empty
        ("Aa1!aaa", "8 characters"),                   # boundary: 7 chars
        ("alllower1!", "uppercase"),                   # invalid: missing uppercase
        ("ALLUPPER1!", "lowercase"),                   # invalid: missing lowercase
        ("NoDigits!!", "digit"),                       # invalid: missing digit
        ("NoSymbol123", "special character"),          # invalid: missing symbol
    ],
)
def test_validate_password_rejects_invalid_and_boundary_passwords(
    password, expected_substring
):
    # Arrange
    candidate = password

    # Act
    errors = validate_password_strength(candidate)

    # Assert
    assert len(errors) >= 1
    assert any(expected_substring in err for err in errors)


# ---------------------------------------------------------------------------
# 2. Brute Force Protection Unit Tests (Normal, Boundary, Invalid/Expired)
# ---------------------------------------------------------------------------


def test_check_account_locked_returns_none_when_not_locked():
    # Arrange
    user = make_fake_user(failed_attempts=0, locked_until=None)

    # Act
    result = check_account_locked(user)

    # Assert
    assert result is None


def test_check_account_locked_returns_timestamp_when_lock_is_active():
    # Arrange
    future_lock = get_current_time() + timedelta(hours=2)
    user = make_fake_user(failed_attempts=3, locked_until=future_lock)

    # Act
    result = check_account_locked(user)

    # Assert
    assert result == future_lock


def test_check_account_locked_returns_none_when_lock_has_expired():
    # Arrange
    past_lock = get_current_time() - timedelta(minutes=1)
    user = make_fake_user(failed_attempts=3, locked_until=past_lock)

    # Act
    result = check_account_locked(user)

    # Assert
    assert result is None


def test_register_failed_attempt_increments_without_locking_below_max():
    # Arrange
    user = make_fake_user(failed_attempts=0, locked_until=None)

    # Act
    attempts, locked_until = register_failed_attempt(user)

    # Assert
    assert attempts == 1
    assert locked_until is None
    assert user.failed_login_attempts == 1


def test_register_failed_attempt_locks_account_at_exact_max_attempts():
    # Arrange (boundary: one attempt before MAX_ATTEMPTS)
    user = make_fake_user(failed_attempts=MAX_ATTEMPTS - 1, locked_until=None)
    before = get_current_time()

    # Act
    attempts, locked_until = register_failed_attempt(user)

    # Assert
    assert attempts == MAX_ATTEMPTS
    assert locked_until is not None
    expected_min = before + timedelta(hours=LOCK_HOURS) - timedelta(seconds=2)
    assert locked_until >= expected_min


def test_register_failed_attempt_resets_counter_after_expired_lock():
    # Arrange
    expired_lock = get_current_time() - timedelta(minutes=5)
    user = make_fake_user(failed_attempts=MAX_ATTEMPTS, locked_until=expired_lock)

    # Act
    attempts, locked_until = register_failed_attempt(user)

    # Assert
    assert attempts == 1
    assert locked_until is None


def test_reset_failed_attempts_clears_counter_and_lock():
    # Arrange
    future_lock = get_current_time() + timedelta(hours=LOCK_HOURS)
    user = make_fake_user(failed_attempts=3, locked_until=future_lock)

    # Act
    reset_failed_attempts(user)

    # Assert
    assert user.failed_login_attempts == 0
    assert user.locked_until is None


# ---------------------------------------------------------------------------
# 3. Password Hashing & Constant-Time Comparison Unit Tests
# ---------------------------------------------------------------------------


def test_hash_password_stores_iterations_salt_hash_format():
    # Arrange
    plain = "StrongPass1!"

    # Act
    stored = hash_password(plain)

    # Assert
    parts = stored.split("$")
    assert len(parts) == 3
    assert parts[0].isdigit()
    assert len(parts[1]) > 0
    assert len(parts[2]) == 64  # SHA-256 hex digest length


def test_verify_password_returns_true_for_matching_password():
    # Arrange
    plain = "StrongPass1!"
    stored = hash_password(plain)

    # Act
    is_valid = verify_password(plain, stored)

    # Assert
    assert is_valid is True


def test_verify_password_returns_false_for_wrong_password():
    # Arrange
    stored = hash_password("StrongPass1!")

    # Act
    is_valid = verify_password("WrongPass1!", stored)

    # Assert
    assert is_valid is False


@pytest.mark.parametrize(
    "left, right, expected",
    [
        ("abc123", "abc123", True),     # normal equal
        ("abc123", "abc124", False),    # normal different
        ("", "", True),                 # boundary empty
        ("abc", "abcd", False),         # invalid different lengths
    ],
)
def test_constant_time_equals(left, right, expected):
    # Arrange / Act
    result = constant_time_equals(left, right)

    # Assert
    assert result is expected
