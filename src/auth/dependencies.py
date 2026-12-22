from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from auth.jwt import decode_access_token
from config import get_settings
from db.session import get_db
from models.enums import UserRole
from models.user import User
from services.user_service import UserService
from utils.exceptions import ForbiddenError, UnauthorizedError

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{get_settings().api_v1_prefix}/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    try:
        payload = decode_access_token(token)
        subject = payload.get("sub")
        if not isinstance(subject, str):
            raise UnauthorizedError("Invalid token")
        user_id = UUID(subject)
    except (InvalidTokenError, ValueError) as exc:
        raise UnauthorizedError("Invalid token") from exc

    user = await UserService(session).get_by_id(user_id)
    if user is None:
        raise UnauthorizedError("Invalid token")
    if not user.is_active:
        raise ForbiddenError("Inactive user")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_current_admin(current_user: CurrentUser) -> User:
    if current_user.role != UserRole.ADMIN:
        raise ForbiddenError("Admin role required")
    return current_user


CurrentAdmin = Annotated[User, Depends(get_current_admin)]
