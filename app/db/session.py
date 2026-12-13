from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config.settings import get_settings


settings = get_settings()


engine = create_async_engine(
    settings.database_url,

    echo=settings.debug,

    pool_pre_ping=True,

    pool_size=(
        settings.database_pool_size
    ),

    max_overflow=(
        settings.database_max_overflow
    ),

    pool_timeout=(
        settings.database_pool_timeout
    ),

    pool_recycle=(
        settings.database_pool_recycle
    ),
)


AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[
    AsyncSession,
    None,
]:
    async with AsyncSessionLocal() as session:

        yield session