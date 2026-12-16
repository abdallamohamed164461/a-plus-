"""Public contract-compatible authentication router with Information Security controls."""
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.core.security import create_access_token
from app.db.session import get_db
from app.deps.auth import get_current_user
from app.information_security import (
    LOCKOUT_HOURS,
    PASSWORD_RULES_TEXT,
    check_account_locked,
    hash_password,
    record_login_attempt,
    register_failed_attempt,
    reset_failed_attempts,
    validate_password_strength,
    verify_password,
)
from app.models.models import Department, User
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse

router = APIRouter(tags=["auth"])


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    """Authenticates an account with brute-force lockout, salted bcrypt verification, and audit logging."""
    ip_addr = request.client.host if request.client else "unknown"
    identifier = payload.identifier.strip()
    user = db.scalar(
        select(User).where(or_(User.email.ilike(identifier), User.university_id == identifier))
    )

    if user is None:
        record_login_attempt(
            db, identifier=identifier, user_id=None, ip_address=ip_addr, success=False, reason="user_not_found"
        )
        db.commit()
        raise api_error(401, "Invalid credentials.")

    locked_until = check_account_locked(user)
    if locked_until is not None:
        record_login_attempt(
            db, identifier=identifier, user_id=user.id, ip_address=ip_addr, success=False, reason="account_locked"
        )
        db.commit()
        raise api_error(
            429,
            f"Account locked after too many failed attempts. Try again after {LOCKOUT_HOURS} hours.",
        )

    if not verify_password(payload.password, user.password_hash):
        attempts, new_lock = register_failed_attempt(user)
        reason = "account_locked_3_failures" if new_lock is not None else f"wrong_password_{attempts}"
        record_login_attempt(
            db, identifier=identifier, user_id=user.id, ip_address=ip_addr, success=False, reason=reason
        )
        db.commit()
        if new_lock is not None:
            raise api_error(
                429,
                f"Account locked for {LOCKOUT_HOURS} hours after 3 failed login attempts.",
            )
        raise api_error(401, "Invalid credentials.")

    if user.disabled:
        record_login_attempt(
            db, identifier=identifier, user_id=user.id, ip_address=ip_addr, success=False, reason="account_disabled"
        )
        db.commit()
        raise api_error(403, "Account disabled.")

    reset_failed_attempts(user)
    record_login_attempt(
        db, identifier=identifier, user_id=user.id, ip_address=ip_addr, success=True, reason="login_success"
    )
    db.commit()

    department = db.get(Department, user.department_id) if user.department_id else None
    display_name = (
        f"Dr. {user.full_name}"
        if user.role == "doctor" and not user.full_name.startswith("Dr. ")
        else user.full_name
    )
    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.department_id),
        user=UserResponse(
            id=user.id,
            full_name=display_name,
            role=user.role,
            department=department.name if department else None,
        ),
    )


@router.post("/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Updates password after verifying current password and enforcing strong password rules."""
    if not verify_password(payload.current_password, user.password_hash):
        raise api_error(401, "Current password is incorrect.")
    errors = validate_password_strength(payload.new_password)
    if errors:
        raise api_error(422, PASSWORD_RULES_TEXT, {"new_password": " ".join(errors)})
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated."}
