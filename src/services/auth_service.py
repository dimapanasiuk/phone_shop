from sqlalchemy.ext.asyncio import AsyncSession

from auth.jwt import create_access_token
from auth.password import verify_password
from models.user import User
from services.user_service import UserService
from utils.exceptions import UnauthorizedError


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self.users = UserService(session)

    async def authenticate(self, email: str, password: str) -> User:
        user = await self.users.get_by_email(email)
        if user is None or not verify_password(password, user.hashed_password):
            raise UnauthorizedError("Invalid email or password")
        if not user.is_active:
            raise UnauthorizedError("Invalid email or password")
        return user

    async def login(self, email: str, password: str) -> str:
        user = await self.authenticate(email, password)
        return create_access_token(user.id)
