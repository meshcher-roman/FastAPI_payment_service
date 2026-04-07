import pytest_asyncio

from app.db.database import Base, engine


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_test_db():
    assert "test" in str(engine.url).lower() or "localhost" in str(engine.url), (
        "DANGER: Not a test DB!"
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
