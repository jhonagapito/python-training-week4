from typing import AsyncGenerator
import pytest

from httpx import AsyncClient, ASGITransport
from app.main import fastapi_app

@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

@pytest.mark.anyio
async def test_root(client: AsyncClient):
    resp = await client.get("/")
    assert resp.headers.get("Content-Type") == "text/plain; charset=utf-8"

