from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import AuthResponse, AuthUserResponse, LoginRequest, SignupRequest


class DuplicateEmailError(Exception):
    """Raised when attempting to register an email that already exists."""


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid or the account is inactive."""


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for storage and uniqueness."""
    return email.strip().lower()


def _to_auth_user_response(user: User) -> AuthUserResponse:
    return AuthUserResponse(
        id=user.id,
        email=user.email,
        name=user.display_name,
        role=user.role,  # type: ignore[arg-type]
    )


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

    return AuthResponse(token=token, user=_to_auth_user_response(user))


def authenticate_user(db: Session, payload: LoginRequest) -> AuthResponse:
    """Verify credentials against the stored Argon2 hash and return JWT + user."""
    normalized_email = normalize_email(str(payload.email))
    user = db.scalar(select(User).where(User.email == normalized_email))

    if user is None or not user.is_active:
        raise InvalidCredentialsError("Invalid email or password.")

    if not verify_password(payload.password, user.password_hash):
        raise InvalidCredentialsError("Wrong password.")

    token = create_access_token(subject=str(user.id), role=user.role)
    return AuthResponse(token=token, user=_to_auth_user_response(user))
