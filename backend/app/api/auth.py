from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.auth import get_current_user, require_admin
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import AuthResponse, AuthUserResponse, LoginRequest, SignupRequest
from app.services.auth_service import (
    DuplicateEmailError,
    InvalidCredentialsError,
    authenticate_user,
    register_fan,
)

auth_router = APIRouter(prefix="/api/auth", tags=["auth"])


@auth_router.post(
    "/signup",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(
    payload: SignupRequest,
    db: Annotated[Session, Depends(get_db)],
) -> AuthResponse:
    """Register a new fan user and return a signed JWT with public user info."""
    try:
        return register_fan(db, payload)
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@auth_router.post(
    "/login",
    response_model=AuthResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    payload: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
) -> AuthResponse:
    """Authenticate an existing user and return a signed JWT with public user info."""
    try:
        return authenticate_user(db, payload)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


@auth_router.get(
    "/me",
    response_model=AuthUserResponse,
    status_code=status.HTTP_200_OK,
)
def get_me(current_user: Annotated[User, Depends(get_current_user)]) -> AuthUserResponse:
    """Return the authenticated user's public profile."""
    return AuthUserResponse(
        id=current_user.id,
        email=current_user.email,
        name=current_user.display_name,
        role=current_user.role,  # type: ignore[arg-type]
    )


@auth_router.get(
    "/admin/check",
    status_code=status.HTTP_200_OK,
)
def admin_access_check(
    current_user: Annotated[User, Depends(require_admin)],
) -> dict[str, str]:
    """Verify server-side admin role enforcement."""
    return {"status": "ok", "role": current_user.role}
