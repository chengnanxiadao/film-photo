"""pytest 配置：使用独立测试数据库 + HTTP 客户端"""

import asyncio
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app

# 测试数据库（每次运行前重建）
TEST_DB_URL = "sqlite+aiosqlite:///./test.db"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    """每个测试前建表，测试后删表"""
    # 临时切换全局数据库连接
    original_url = settings.DATABASE_URL
    settings.DATABASE_URL = TEST_DB_URL

    # 重建引擎
    from app.core import database as db_module
    db_module.engine = create_async_engine(TEST_DB_URL, echo=False)
    db_module.async_session = async_sessionmaker(
        db_module.engine, class_=AsyncSession, expire_on_commit=False
    )

    async with db_module.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    async with db_module.engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await db_module.engine.dispose()

    # 恢复
    settings.DATABASE_URL = original_url
    db_module.engine = create_async_engine(original_url, echo=False)
    db_module.async_session = async_sessionmaker(
        db_module.engine, class_=AsyncSession, expire_on_commit=False
    )


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """提供测试 HTTP 客户端"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def db() -> AsyncGenerator[AsyncSession, None]:
    """提供测试数据库会话（依赖注入覆盖）"""
    engine = create_async_engine(TEST_DB_URL, echo=False)
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with SessionLocal() as session:
        async def _override():
            yield session
        app.dependency_overrides[get_db] = _override
        yield session

    app.dependency_overrides.clear()
    await engine.dispose()
