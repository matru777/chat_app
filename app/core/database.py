from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from app.core.config import settings

engine = create_async_engine(
    settings.async_database_url,
    echo=False, 
    # pool_size=5,
    # max_overflow=10
    pool_size=30,
    max_overflow=30,
    pool_timeout=30
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)

Base = declarative_base()

async def get_db():
    async with AsyncSessionLocal() as session:
        try: 
            yield session
        finally:
            await session.close()


