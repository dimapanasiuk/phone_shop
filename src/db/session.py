from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from config import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine, _session_factory
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.async_database_url,
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
            pool_timeout=settings.db_pool_timeout,
            connect_args={"connect_timeout": settings.db_connect_timeout},
        )
        _session_factory = async_sessionmaker(
            _engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    get_engine()
    if _session_factory is None:
        raise RuntimeError("Database session factory is not initialized")
    return _session_factory


# REVIEW 10 (теория): кто владеет транзакцией? Варианты:
# 1) HTTP запрос (commit в dependency); 2) сценарий (Unit of Work); 3) декоратор @transactional;
# 4) метод сервиса (как здесь); 5) autocommit; 6) «где получится».
# Вариант 4 ломается, когда два шага должны быть атомарны: см. REVIEW 1-2.
# Правило: выбрать один подход на проект; нижние слои не делают commit и rollback.
async def get_db() -> AsyncGenerator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session


async def dispose_engine() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
