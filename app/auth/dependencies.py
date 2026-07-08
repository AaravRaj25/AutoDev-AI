"""FastAPI dependencies for extracting/validating the current authenticated user."""
import uuid

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import TokenType, decode_token
from app.core.exceptions import PermissionDeniedError, TokenError
from app.database.session import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolve the current user from a bearer access token."""
    payload = decode_token(token, expected_type=TokenType.ACCESS)
    try:
        user_id = uuid.UUID(payload.sub)
    except ValueError as exc:
        raise TokenError("Malformed subject claim") from exc

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if user is None:
        raise TokenError("User no longer exists")
    return user


async def get_current_active_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_active:
        raise PermissionDeniedError("User account is disabled")
    return user


async def get_current_superuser(user: User = Depends(get_current_active_user)) -> User:
    if not user.is_superuser:
        raise PermissionDeniedError("Superuser privileges required")
    return user
