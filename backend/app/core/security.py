"""JWT token creation and salted password hashing helpers."""
from datetime import timedelta
import jwt
from app.information_security.hashing import hash_password, verify_password
from .clock import now
from .settings import settings

__all__ = ["create_access_token", "hash_password", "verify_password"]


def create_access_token(user_id: str, role: str, department_id: str | None) -> str:
    """Creates the contract-required expiring JWT claims."""
    expiry = now() + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode(
        {"sub": user_id, "role": role, "department_id": department_id, "exp": expiry},
        settings.jwt_secret,
        algorithm="HS256",
    )
