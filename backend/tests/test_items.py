"""条目 CRUD API 测试"""

import pytest
from httpx import AsyncClient


class TestItemsCreate:
    """创建条目"""

    @pytest.mark.asyncio
    async def test_create_item(self, client: AsyncClient):
        """登录用户可创建条目"""
        # 先登录
        login = await client.post("/api/v1/auth/wx-login", json={"code": "item_test"})
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        resp = await client.post(
            "/api/v1/items",
            json={"title": "测试商品", "description": "描述内容", "price": 29.99},
            headers=headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "测试商品"
        assert data["price"] == 29.99
        assert data["is_published"] is False
        assert data["id"] is not None

    @pytest.mark.asyncio
    async def test_create_item_no_auth(self, client: AsyncClient):
        """未登录用户不能创建"""
        resp = await client.post(
            "/api/v1/items",
            json={"title": "测试"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_create_item_empty_title(self, client: AsyncClient):
        """空标题应返回错误"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "validate"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        resp = await client.post(
            "/api/v1/items",
            json={"title": ""},
            headers=headers,
        )
        # Pydantic min_length=1 校验
        assert resp.status_code == 422


class TestItemsList:
    """条目列表"""

    @pytest.mark.asyncio
    async def test_list_items(self, client: AsyncClient):
        """登录后可获取条目列表"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "list_test"})
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 先创建 3 条
        for i in range(3):
            await client.post(
                "/api/v1/items",
                json={"title": f"商品 {i}"},
                headers=headers,
            )

        # 获取列表
        resp = await client.get("/api/v1/items", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3

    @pytest.mark.asyncio
    async def test_list_pagination(self, client: AsyncClient):
        """分页参数生效"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "page_test"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        for i in range(5):
            await client.post(
                "/api/v1/items",
                json={"title": f"Item {i}"},
                headers=headers,
            )

        # 每页 2 条
        resp = await client.get("/api/v1/items?page=1&page_size=2", headers=headers)
        assert len(resp.json()["items"]) == 2

        resp2 = await client.get("/api/v1/items?page=3&page_size=2", headers=headers)
        assert len(resp2.json()["items"]) == 1  # 第3页只有1条

    @pytest.mark.asyncio
    async def test_list_other_users_items_invisible(self, client: AsyncClient):
        """用户 A 看不到用户 B 的条目"""
        # 用户 A 创建
        login_a = await client.post("/api/v1/auth/wx-login", json={"code": "user_a"})
        headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}
        await client.post("/api/v1/items", json={"title": "A 的条目"}, headers=headers_a)

        # 用户 B 查看
        login_b = await client.post("/api/v1/auth/wx-login", json={"code": "user_b"})
        headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}
        resp = await client.get("/api/v1/items", headers=headers_b)

        assert resp.json()["total"] == 0


class TestItemsDetail:
    """条目详情"""

    @pytest.mark.asyncio
    async def test_get_item(self, client: AsyncClient):
        """获取单个条目"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "detail"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        created = await client.post(
            "/api/v1/items", json={"title": "详情测试"}, headers=headers
        )
        item_id = created.json()["id"]

        resp = await client.get(f"/api/v1/items/{item_id}", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["title"] == "详情测试"

    @pytest.mark.asyncio
    async def test_get_item_not_found(self, client: AsyncClient):
        """不存在的条目返回 404"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "notfound"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        resp = await client.get("/api/v1/items/nonexistent-id", headers=headers)
        assert resp.status_code == 404


class TestItemsUpdate:
    """更新条目"""

    @pytest.mark.asyncio
    async def test_update_item(self, client: AsyncClient):
        """可更新条目标题和价格"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "update"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        created = await client.post(
            "/api/v1/items", json={"title": "旧标题", "price": 10}, headers=headers
        )
        item_id = created.json()["id"]

        resp = await client.put(
            f"/api/v1/items/{item_id}",
            json={"title": "新标题", "price": 99.9, "is_published": True},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "新标题"
        assert data["price"] == 99.9
        assert data["is_published"] is True


class TestItemsDelete:
    """删除条目"""

    @pytest.mark.asyncio
    async def test_delete_item(self, client: AsyncClient):
        """可删除自己的条目"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "delete"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        created = await client.post(
            "/api/v1/items", json={"title": "待删除"}, headers=headers
        )
        item_id = created.json()["id"]

        resp = await client.delete(f"/api/v1/items/{item_id}", headers=headers)
        assert resp.status_code == 204

        # 确认已删除
        get_resp = await client.get(f"/api/v1/items/{item_id}", headers=headers)
        assert get_resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_other_users_item(self, client: AsyncClient):
        """不能删除别人的条目"""
        login_a = await client.post("/api/v1/auth/wx-login", json={"code": "usr_a"})
        headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

        created = await client.post(
            "/api/v1/items", json={"title": "别人的"}, headers=headers_a
        )
        item_id = created.json()["id"]

        login_b = await client.post("/api/v1/auth/wx-login", json={"code": "usr_b"})
        headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

        resp = await client.delete(f"/api/v1/items/{item_id}", headers=headers_b)
        assert resp.status_code == 404
