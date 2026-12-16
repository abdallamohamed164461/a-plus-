"""Information Security module: password policy, salted hashing, brute-force protection, and login audit logging."""
from .audit_logger import record_login_attempt
from .brute_force import (
    LOCKOUT_HOURS,
    MAX_FAILED_ATTEMPTS,
    check_account_locked,
    register_failed_attempt,
    reset_failed_attempts,
)
from .hashing import hash_password, verify_password
from .password_policy import PASSWORD_RULES_TEXT, validate_password_strength

__all__ = [
    "LOCKOUT_HOURS",
    "MAX_FAILED_ATTEMPTS",
    "PASSWORD_RULES_TEXT",
    "check_account_locked",
    "hash_password",
    "record_login_attempt",
    "register_failed_attempt",
    "reset_failed_attempts",
    "validate_password_strength",
    "verify_password",
]
