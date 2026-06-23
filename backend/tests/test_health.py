"""健康检查 / 基础路由测试"""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_root(client: AsyncClient):
    """GET / 应返回服务信息"""
    resp = await client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["message"] == "微信小程序后端 API 服务运行中"
    assert "version" in data
    assert "docs" in data


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    """GET /health 应返回 ok"""
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_docs_available(client: AsyncClient):
    """Swagger 文档可访问"""
    resp = await client.get("/docs")
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_openapi_schema(client: AsyncClient):
    """OpenAPI schema 有效"""
    resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    assert "paths" in schema
    assert len(schema["paths"]) > 0
