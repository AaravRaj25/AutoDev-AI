"""Business logic for registration, login, and token refresh."""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.security import (
    TokenType,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.exceptions import AlreadyExistsError, InvalidCredentialsError, TokenError
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import AccessTokenResponse, TokenResponse
from app.schemas.user import UserCreate


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)

    async def register(self, data: UserCreate) -> User:
        if await self.users.get_by_email(data.email):
            raise AlreadyExistsError("User", "email", data.email)
        if await self.users.get_by_username(data.username):
            raise AlreadyExistsError("User", "username", data.username)

        return await self.users.create(
            email=data.email,
            username=data.username,
            hashed_password=hash_password(data.password),
            full_name=data.full_name,
        )

    async def login(self, identifier: str, password: str) -> TokenResponse:
        user = await self.users.get_by_email_or_username(identifier)
        if user is None or not verify_password(password, user.hashed_password):
            raise InvalidCredentialsError()
        if not user.is_active:
            raise InvalidCredentialsError()

        return TokenResponse(
            access_token=create_access_token(user.id),
            refresh_token=create_refresh_token(user.id),
        )

    async def refresh(self, refresh_token: str) -> AccessTokenResponse:
        payload = decode_token(refresh_token, expected_type=TokenType.REFRESH)
        try:
            user_id = uuid.UUID(payload.sub)
        except ValueError as exc:
            raise TokenError("Malformed subject claim") from exc

        user = await self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise TokenError("User no longer exists or is inactive")

        return AccessTokenResponse(access_token=create_access_token(user.id))
