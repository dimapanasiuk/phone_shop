from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.password import hash_password
from models.enums import UserRole
from models.user import User
from utils.exceptions import ConflictError


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def create(self, *, email: str, password: str, full_name: str | None) -> User:
        existing = await self.get_by_email(email)
        if existing is not None:
            raise ConflictError("Email already registered")

        user = User(
            email=email,
            hashed_password=hash_password(password),
            full_name=full_name,
            role=UserRole.CUSTOMER,
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        return user
