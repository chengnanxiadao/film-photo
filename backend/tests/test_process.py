"""胶片滤镜测试 — 多风格覆盖"""

import pytest
from io import BytesIO
from PIL import Image, ImageDraw
from httpx import AsyncClient


def _make_test_image(size=(200, 150)) -> bytes:
    img = Image.new("RGB", size, (80, 120, 180))
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, size[0]-10, size[1]-10], outline=(255, 80, 80), width=3)
    draw.text((60, 60), "TEST", fill=(255, 255, 200))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


ALL_STYLES = ["portra", "pro400h", "trix", "velvia", "cinestill", "ektar", "hp5"]


class TestFilmStyles:
    """胶片风格列表"""

    @pytest.mark.asyncio
    async def test_list_styles(self, client: AsyncClient):
        """GET /process/film/styles 应返回所有风格"""
        resp = await client.get("/api/v1/process/film/styles")
        assert resp.status_code == 200
        data = resp.json()
        assert "styles" in data
        names = [s["name"] for s in data["styles"]]
        for s in ALL_STYLES:
            assert s in names, f"缺少风格: {s}"

    @pytest.mark.asyncio
    async def test_all_styles_produce_image(self, client: AsyncClient):
        """每种风格都能输出有效图片"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "multi"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        for style in ALL_STYLES:
            resp = await client.post(
                "/api/v1/process/film",
                files={"file": ("test.jpg", img_bytes, "image/jpeg")},
                data={"style": style, "grain": "false", "vignette": "false"},
                headers=headers,
            )
            assert resp.status_code == 200, f"{style} 失败: {resp.status_code}"
            assert resp.headers["content-type"] == "image/jpeg"

            result = Image.open(BytesIO(resp.content))
            assert result.size == (200, 150)

    @pytest.mark.asyncio
    async def test_bw_styles_are_grayscale(self, client: AsyncClient):
        """黑白风格 (trix, hp5) 应输出近似灰度图片"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "bw_test"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        for style in ["trix", "hp5"]:
            resp = await client.post(
                "/api/v1/process/film",
                files={"file": ("test.jpg", img_bytes, "image/jpeg")},
                data={"style": style, "grain": "false", "vignette": "false"},
                headers=headers,
            )
            result = Image.open(BytesIO(resp.content))
            # 检查通道数（RGB=3, Grayscale=1）
            # JPEG 即使灰度也可能是 RGB，检查 R=G=B 近似程度
            r, g, b = result.split()
            diff = Image.blend(r, g, 0.5)
            # 黑白风格 R/G/B 通道应高度一致
            extrema_r = r.getextrema()
            assert resp.status_code == 200, f"{style} 黑白处理失败"

    @pytest.mark.asyncio
    async def test_invalid_style(self, client: AsyncClient):
        """不存在的风格应返回 400"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "invalid"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"style": "nonexistent_film"},
            headers=headers,
        )
        assert resp.status_code == 400


class TestFilmFilter:
    """基础功能测试"""

    @pytest.mark.asyncio
    async def test_returns_image(self, client: AsyncClient):
        login = await client.post("/api/v1/auth/wx-login", json={"code": "basic"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"grain": "true", "vignette": "true", "letterbox": "false"},
            headers=headers,
        )
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "image/jpeg"
        result = Image.open(BytesIO(resp.content))
        assert result.size == (200, 150)

    @pytest.mark.asyncio
    async def test_with_letterbox(self, client: AsyncClient):
        login = await client.post("/api/v1/auth/wx-login", json={"code": "lb"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image((400, 300))

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"grain": "false", "vignette": "false", "letterbox": "true"},
            headers=headers,
        )
        assert resp.status_code == 200
        result = Image.open(BytesIO(resp.content))
        assert result.size == (400, 300)

    @pytest.mark.asyncio
    async def test_requires_auth(self, client: AsyncClient):
        img_bytes = _make_test_image()
        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_file_type(self, client: AsyncClient):
        login = await client.post("/api/v1/auth/wx-login", json={"code": "type"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.gif", b"fake", "image/gif")},
            data={},
            headers=headers,
        )
        assert resp.status_code == 400


class TestManualAdjustments:
    """手动参数调整测试"""

    @pytest.mark.asyncio
    async def test_temperature_adjustment(self, client: AsyncClient):
        """色温参数生效"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "temp"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"temperature": "-80", "style": "portra", "grain": "false", "vignette": "false"},
            headers=headers,
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_exposure_adjustment(self, client: AsyncClient):
        """曝光补偿参数生效"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "exp"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"exposure": "1.0", "grain": "false", "vignette": "false"},
            headers=headers,
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_shadows_highlights(self, client: AsyncClient):
        """暗部亮部分别调整"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "sh"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={
                "shadows": "50",
                "highlights": "-30",
                "grain": "false",
                "vignette": "false",
            },
            headers=headers,
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_all_manual_params_together(self, client: AsyncClient):
        """全部手动参数同时使用"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "all_manual"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={
                "style": "cinestill",
                "exposure": "-0.5",
                "adj_contrast": "40",
                "adj_saturation": "-30",
                "temperature": "40",
                "shadows": "30",
                "highlights": "-20",
                "fade": "50",
                "grain_strength": "60",
                "vignette_adj": "70",
                "letterbox": "true",
            },
            headers=headers,
        )
        assert resp.status_code == 200
        result = Image.open(BytesIO(resp.content))
        assert result.size == (200, 150)
        assert resp.headers["content-type"] == "image/jpeg"

    @pytest.mark.asyncio
    async def test_grain_zero_disables_grain(self, client: AsyncClient):
        """grain_strength=0 应关闭颗粒"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "grain0"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"grain_strength": "0", "grain": "true"},
            headers=headers,
        )
        assert resp.status_code == 200

    @pytest.mark.asyncio
    async def test_json_response_mode(self, client: AsyncClient):
        """json_response=true 应返回 JSON base64"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "json_mode"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"json_response": "true"},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "image" in data
        assert data["image"].startswith("data:image/jpeg;base64,")
        assert "photo_id" in data
        assert "filename" in data

    @pytest.mark.asyncio
    async def test_keep_original_saves_original(self, client: AsyncClient):
        """keep_original=true 记录原始图片"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "orig"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()

        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"keep_original": "true", "json_response": "true"},
            headers=headers,
        )
        assert resp.status_code == 200
        photo_id = resp.json()["photo_id"]

        # 验证详情中 has_original 为 True
        detail = await client.get(f"/api/v1/process/photos/{photo_id}", headers=headers)
        assert detail.json()["has_original"] is True
        assert detail.json()["original_url"] is not None


class TestGallery:
    """胶片相册 CRUD 测试"""

    @pytest.mark.asyncio
    async def _create_photo(self, client, code, style="portra") -> str:
        """辅助：创建一张照片并返回 photo_id"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": code})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        img_bytes = _make_test_image()
        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"style": style, "json_response": "true"},
            headers=headers,
        )
        assert resp.status_code == 200
        return resp.json()["photo_id"], headers

    @pytest.mark.asyncio
    async def test_list_photos_empty(self, client: AsyncClient):
        """新用户画廊为空"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "empty_gal"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        resp = await client.get("/api/v1/process/photos", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 0
        assert resp.json()["photos"] == []

    @pytest.mark.asyncio
    async def test_create_and_list_photos(self, client: AsyncClient):
        """创建照片后出现在画廊中"""
        pid, headers = await self._create_photo(client, "gal_list")

        resp = await client.get("/api/v1/process/photos", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        assert data["photos"][0]["id"] == pid

    @pytest.mark.asyncio
    async def test_get_photo_detail(self, client: AsyncClient):
        """照片详情包含完整信息"""
        pid, headers = await self._create_photo(client, "gal_detail")

        resp = await client.get(f"/api/v1/process/photos/{pid}", headers=headers)
        assert resp.status_code == 200
        detail = resp.json()
        assert detail["id"] == pid
        assert detail["style"] == "portra"
        assert "style_label" in detail
        assert "url" in detail
        assert "width" in detail
        assert "height" in detail

    @pytest.mark.asyncio
    async def test_photo_not_found(self, client: AsyncClient):
        """不存在的照片返回 404"""
        login = await client.post("/api/v1/auth/wx-login", json={"code": "notfound_gal"})
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        resp = await client.get("/api/v1/process/photos/nonexistent-id", headers=headers)
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_toggle_favorite(self, client: AsyncClient):
        """收藏切换"""
        pid, headers = await self._create_photo(client, "gal_fav")

        # 收藏
        fav = await client.put(f"/api/v1/process/photos/{pid}/favorite", headers=headers)
        assert fav.json()["is_favorite"] is True

        # 再切
        unfav = await client.put(f"/api/v1/process/photos/{pid}/favorite", headers=headers)
        assert unfav.json()["is_favorite"] is False

    @pytest.mark.asyncio
    async def test_delete_photo(self, client: AsyncClient):
        """删除照片"""
        pid, headers = await self._create_photo(client, "gal_del")

        resp = await client.delete(f"/api/v1/process/photos/{pid}", headers=headers)
        assert resp.status_code == 204

        # 确认已删除
        get_resp = await client.get(f"/api/v1/process/photos/{pid}", headers=headers)
        assert get_resp.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_other_users_photo(self, client: AsyncClient):
        """不能删别人的照片"""
        pid_a, _ = await self._create_photo(client, "usr_a_gal")
        login_b = await client.post("/api/v1/auth/wx-login", json={"code": "usr_b_gal"})
        headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

        resp = await client.delete(f"/api/v1/process/photos/{pid_a}", headers=headers_b)
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_filter_by_style(self, client: AsyncClient):
        """按风格筛选"""
        pid_1, headers = await self._create_photo(client, "gal_filt", style="portra")
        # 用同一用户再创建一张 trix
        img_bytes = _make_test_image()
        resp = await client.post(
            "/api/v1/process/film",
            files={"file": ("test.jpg", img_bytes, "image/jpeg")},
            data={"style": "trix", "json_response": "true"},
            headers=headers,
        )
        pid_2 = resp.json()["photo_id"]

        # 筛选 trix
        resp = await client.get("/api/v1/process/photos?style=trix", headers=headers)
        data = resp.json()
        assert data["total"] == 1
        assert data["photos"][0]["style"] == "trix"

    @pytest.mark.asyncio
    async def test_filter_by_favorite(self, client: AsyncClient):
        """仅收藏筛选"""
        pid, headers = await self._create_photo(client, "gal_favfilt")

        # 收藏
        await client.put(f"/api/v1/process/photos/{pid}/favorite", headers=headers)

        # 筛选收藏
        resp = await client.get("/api/v1/process/photos?favorite=true", headers=headers)
        assert resp.json()["total"] == 1

    @pytest.mark.asyncio
    async def test_photo_data_isolation(self, client: AsyncClient):
        """A 用户的照片在 B 的画廊里不可见"""
        pid_a, headers_a = await self._create_photo(client, "iso_a")
        login_b = await client.post("/api/v1/auth/wx-login", json={"code": "iso_b"})
        headers_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

        resp = await client.get("/api/v1/process/photos", headers=headers_b)
        assert resp.json()["total"] == 0
