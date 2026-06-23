"""文件上传 API 测试"""

import pytest
from io import BytesIO
from httpx import AsyncClient


def _make_test_image() -> bytes:
    from PIL import Image
    img = Image.new("RGB", (50, 50), (80, 120, 180))
    buf = BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_upload_image(client: AsyncClient):
    """登录用户可上传图片"""
    login = await client.post("/api/v1/auth/wx-login", json={"code": "upload_test"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    img_bytes = _make_test_image()
    resp = await client.post(
        "/api/v1/upload/image",
        files={"file": ("photo.jpg", img_bytes, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "url" in data
    assert data["url"].startswith("/static/uploads/")
    assert data["filename"].endswith(".png") or data["filename"].endswith(".jpg")


@pytest.mark.asyncio
async def test_upload_no_auth(client: AsyncClient):
    """未登录用户不能上传"""
    img_bytes = _make_test_image()
    resp = await client.post(
        "/api/v1/upload/image",
        files={"file": ("photo.jpg", img_bytes, "image/jpeg")},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_upload_invalid_type(client: AsyncClient):
    """不支持的文件类型被拒绝"""
    login = await client.post("/api/v1/auth/wx-login", json={"code": "upload_type"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    resp = await client.post(
        "/api/v1/upload/image",
        files={"file": ("doc.pdf", b"%PDF-1.4 fake", "application/pdf")},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_upload_large_file_rejected(client: AsyncClient):
    """超大文件被拒绝"""
    login = await client.post("/api/v1/auth/wx-login", json={"code": "upload_large"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # 6MB 文件
    large = b"0" * (6 * 1024 * 1024)
    resp = await client.post(
        "/api/v1/upload/image",
        files={"file": ("big.jpg", large, "image/jpeg")},
        headers=headers,
    )
    assert resp.status_code == 413
