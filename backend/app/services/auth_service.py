from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.user import User
from app.schemas.auth import AuthResponse, AuthUserResponse, SignupRequest


class DuplicateEmailError(Exception):
    """Raised when attempting to register an email that already exists."""


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for storage and uniqueness."""
    return email.strip().lower()


def register_fan(db: Session, payload: SignupRequest) -> AuthResponse:
    """Create a new fan account, hash password with Argon2, and return JWT + user.

    Role is always forced to 'fan' server-side regardless of client input.
    """
    normalized_email = normalize_email(str(payload.email))

    existing = db.scalar(select(User.id).where(User.email == normalized_email))
    if existing is not None:
        raise DuplicateEmailError("An account with this email already exists.")

    user = User(
        email=normalized_email,
        display_name=payload.name,
        password_hash=hash_password(payload.password),
        role="fan",
        is_active=True,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateEmailError("An account with this email already exists.") from exc

    db.refresh(user)
    token = create_access_token(subject=str(user.id), role=user.role)

    return AuthResponse(
        token=token,
        user=AuthUserResponse(
            id=user.id,
            email=user.email,
            name=user.display_name,
            role=user.role,  # type: ignore[arg-type]
        ),
    )
