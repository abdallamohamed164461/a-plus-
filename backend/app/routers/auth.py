"""Public contract-compatible authentication router with Information Security controls."""
import uuid
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.clock import now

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


class RegisterStudentRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=1)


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


@router.post("/auth/register", status_code=201)
def register_student(
    payload: RegisterStudentRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Creates a new student account (default level 2) with strong password policy and PBKDF2 hashing."""
    errors = validate_password_strength(payload.password)
    if errors:
        raise api_error(422, PASSWORD_RULES_TEXT, {"password": " ".join(errors)})

    dept = db.scalar(select(Department).order_by(Department.id))
    student = User(
        id=f"usr-{uuid.uuid4().hex[:12]}",
        email=payload.email.strip().lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="student",
        department_id=dept.id if dept else None,
        university_id=f"STU{uuid.uuid4().hex[:6].upper()}",
        academic_level="2",
        disabled=False,
        failed_login_attempts=0,
        locked_until=None,
        created_at=now().replace(tzinfo=None),
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise api_error(409, "An account with this email already exists.")

    return {
        "message": "Student account created successfully.",
        "user": {
            "id": student.id,
            "full_name": student.full_name,
            "email": student.email,
            "role": student.role,
            "academic_level": student.academic_level,
        },
    }
