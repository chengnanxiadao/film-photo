"""用户认证 API 测试"""

import pytest
from httpx import AsyncClient


class TestAuthLogin:
    """微信登录接口测试"""

    @pytest.mark.asyncio
    async def test_login_success(self, client: AsyncClient):
        """正常登录应返回 token + 用户信息"""
        resp = await client.post("/api/v1/auth/wx-login", json={"code": "test_code_123"})
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert "user" in data
        assert data["user"]["id"] is not None

    @pytest.mark.asyncio
    async def test_login_same_user(self, client: AsyncClient):
        """同一用户重复登录应返回相同 openid"""
        resp1 = await client.post("/api/v1/auth/wx-login", json={"code": "same_user"})
        user1 = resp1.json()["user"]

        resp2 = await client.post("/api/v1/auth/wx-login", json={"code": "same_user"})
        user2 = resp2.json()["user"]

        assert user1["id"] == user2["id"]

    @pytest.mark.asyncio
    async def test_login_different_users(self, client: AsyncClient):
        """不同 code 应创建不同用户"""
        resp_a = await client.post("/api/v1/auth/wx-login", json={"code": "user_a"})
        resp_b = await client.post("/api/v1/auth/wx-login", json={"code": "user_b"})

        assert resp_a.json()["user"]["id"] != resp_b.json()["user"]["id"]

    @pytest.mark.asyncio
    async def test_login_with_empty_code(self, client: AsyncClient):
        """空 code 也能通过模拟登录"""
        resp = await client.post("/api/v1/auth/wx-login", json={"code": ""})
        assert resp.status_code == 200


class TestAuthMe:
    """当前用户信息接口测试"""

    @pytest.mark.asyncio
    async def test_get_me_with_token(self, client: AsyncClient):
        """带有效 token 应返回用户信息"""
        # 先登录
        login = await client.post("/api/v1/auth/wx-login", json={"code": "me_test"})
        token = login.json()["access_token"]

        # 获取用户信息
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["id"] == login.json()["user"]["id"]

    @pytest.mark.asyncio
    async def test_get_me_no_token(self, client: AsyncClient):
        """无 token 应返回 401"""
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_get_me_invalid_token(self, client: AsyncClient):
        """无效 token 应返回 401"""
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid_token_xxx"},
        )
        assert resp.status_code == 401
