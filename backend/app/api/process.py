"""图片处理 API — 多胶片风格滤镜 + 手动参数调整 + 照片画廊"""

import base64
import json
from pathlib import Path
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from fastapi.responses import Response, JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.film_photo import FilmPhoto
from app.services.film_processor import (
    process_film_style,
    list_presets,
    ManualAdjustments,
)

from PIL import Image

router = APIRouter(prefix="/process", tags=["图片处理"])

ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"}
MAX_SIZE = 10 * 1024 * 1024

UPLOAD_DIR = Path(__file__).resolve().parent.parent / "static" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ── 风格预设列表 ──────────────────────────────────

@router.get("/film/styles")
async def list_film_styles():
    """获取所有可用的胶片风格列表"""
    return {"styles": list_presets()}


# ── 照片画廊 ─────────────────────────────────────

@router.get("/photos")
async def list_photos(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    style: str = Query(None, description="按风格筛选"),
    favorite: bool = Query(None, description="仅收藏"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取当前用户的胶片照片列表"""
    conditions = [FilmPhoto.user_id == current_user.id]
    if style:
        conditions.append(FilmPhoto.style == style)
    if favorite:
        conditions.append(FilmPhoto.is_favorite == True)

    # 总数
    count_q = select(func.count()).select_from(FilmPhoto).where(*conditions)
    total = (await db.execute(count_q)).scalar() or 0

    # 分页查
    q = (
        select(FilmPhoto)
        .where(*conditions)
        .order_by(desc(FilmPhoto.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(q)
    photos = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "photos": [
            {
                "id": p.id,
                "url": p.url,
                "thumbnail_url": p.thumbnail_url or p.url,
                "style": p.style,
                "style_label": p.style_label,
                "parameters": p.parameters,
                "has_original": p.has_original,
                "file_size": p.file_size,
                "width": p.width,
                "height": p.height,
                "is_favorite": p.is_favorite,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in photos
        ],
    }


@router.get("/photos/{photo_id}")
async def get_photo_detail(
    photo_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取单张照片详情"""
    result = await db.execute(
        select(FilmPhoto).where(
            FilmPhoto.id == photo_id, FilmPhoto.user_id == current_user.id
        )
    )
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="照片不存在")

    return {
        "id": p.id,
        "url": p.url,
        "thumbnail_url": p.thumbnail_url or p.url,
        "original_url": p.original_url,
        "style": p.style,
        "style_label": p.style_label,
        "parameters": p.parameters,
        "has_original": p.has_original,
        "file_size": p.file_size,
        "width": p.width,
        "height": p.height,
        "is_favorite": p.is_favorite,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


@router.put("/photos/{photo_id}/favorite")
async def toggle_favorite(
    photo_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """切换收藏状态"""
    result = await db.execute(
        select(FilmPhoto).where(
            FilmPhoto.id == photo_id, FilmPhoto.user_id == current_user.id
        )
    )
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="照片不存在")
    p.is_favorite = not p.is_favorite
    await db.flush()
    return {"is_favorite": p.is_favorite}


@router.delete("/photos/{photo_id}", status_code=204)
async def delete_photo(
    photo_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除照片"""
    result = await db.execute(
        select(FilmPhoto).where(
            FilmPhoto.id == photo_id, FilmPhoto.user_id == current_user.id
        )
    )
    p = result.scalar_one_or_none()
    if not p:
        raise HTTPException(status_code=404, detail="照片不存在")
    # 删文件
    try:
        file_path = UPLOAD_DIR / Path(p.url).name
        if file_path.exists():
            file_path.unlink()
        orig_path = UPLOAD_DIR / Path(p.original_url).name if p.original_url else None
        if orig_path and orig_path.exists():
            orig_path.unlink()
    except Exception:
        pass
    await db.delete(p)
    await db.flush()


# ── 胶片处理 ─────────────────────────────────────

STYLE_LABELS = {
    "portra": "Kodak Portra 400",
    "pro400h": "Fuji Pro 400H",
    "trix": "Kodak Tri-X 400",
    "velvia": "Fuji Velvia 50",
    "cinestill": "Cinestill 800T",
    "ektar": "Kodak Ektar 100",
    "hp5": "Ilford HP5 Plus",
}


@router.post("/film")
async def film_filter(
    file: UploadFile = File(..., description="要处理的图片"),
    style: str = Form("portra", description="胶片风格基底"),
    # 开关选项
    grain: bool = Form(True, description="添加胶片颗粒"),
    vignette: bool = Form(True, description="添加暗角"),
    letterbox: bool = Form(False, description="添加宽银幕遮幅"),
    # 手动调整参数
    exposure: str = Form(None, description="曝光补偿 (-2.0 ~ +2.0 EV)"),
    adj_contrast: str = Form(None, description="对比度 (-100 ~ +100)"),
    adj_saturation: str = Form(None, description="饱和度 (-100 ~ +100)"),
    temperature: str = Form(None, description="色温 (-100冷 ~ +100暖)"),
    shadows: str = Form(None, description="暗部 (-100压暗 ~ +100抬升)"),
    highlights: str = Form(None, description="亮部 (-100抑制 ~ +100提亮)"),
    fade: str = Form(None, description="褪色/黑场提升 (0~100)"),
    grain_strength: str = Form(None, description="颗粒强度 (0~100, 0=关闭)"),
    vignette_adj: str = Form(None, description="暗角强度 (0~100, 0=关闭)"),
    # 返回格式
    json_response: str = Form(None, description="设为 'true' 时返回 JSON(base64) 而非原始图片"),
    # 保留原图
    keep_original: str = Form(None, description="设为 'true' 时同时保存原始照片"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    将图片处理为指定胶片风格，自动保存到相册 🎨
    """
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"不支持的图片类型: {file.content_type}")

    content = await file.read()
    if len(content) > MAX_SIZE:
        raise HTTPException(status_code=413, detail=f"图片过大（{len(content)//1024}KB），最大 {MAX_SIZE//1024//1024}MB")

    # 构建手动调整
    manual = ManualAdjustments(
        exposure=float(exposure) if exposure else None,
        contrast=int(adj_contrast) if adj_contrast else None,
        saturation=int(adj_saturation) if adj_saturation else None,
        temperature=int(temperature) if temperature else None,
        shadows=int(shadows) if shadows else None,
        highlights=int(highlights) if highlights else None,
        fade=int(fade) if fade else None,
        grain=int(grain_strength) if grain_strength else None,
        vignette=int(vignette_adj) if vignette_adj else None,
    )
    has_manual = any(v is not None for v in (
        manual.exposure, manual.contrast, manual.saturation,
        manual.temperature, manual.shadows, manual.highlights,
        manual.fade, manual.grain, manual.vignette,
    ))

    try:
        # 处理图片（同时存盘）
        result_bytes, filename = process_film_style(
            content, style=style,
            add_grain=grain,
            add_vignette_effect=vignette,
            add_letterbox_effect=letterbox,
            manual=manual if has_manual else None,
            output_dir=UPLOAD_DIR,
        )

        # 获取图片尺寸
        img = Image.open(BytesIO(result_bytes))

        # 保存原图到服务器
        original_url = None
        if keep_original == "true":
            orig_filename = f"orig_{filename}"
            with open(UPLOAD_DIR / orig_filename, "wb") as f:
                f.write(content)
            original_url = f"/static/uploads/{orig_filename}"

        # 记录到数据库
        photo = FilmPhoto(
            user_id=current_user.id,
            filename=filename,
            url=f"/static/uploads/{filename}",
            thumbnail_url=f"/static/uploads/{filename}",
            style=style,
            style_label=STYLE_LABELS.get(style, style),
            parameters={
                "grain": grain,
                "vignette": vignette,
                "letterbox": letterbox,
                "exposure": manual.exposure,
                "contrast": manual.contrast,
                "saturation": manual.saturation,
                "temperature": manual.temperature,
                "shadows": manual.shadows,
                "highlights": manual.highlights,
                "fade": manual.fade,
                "grain_strength": manual.grain,
                "vignette_strength": manual.vignette,
            } if has_manual else None,
            has_original=original_url is not None,
            original_url=original_url,
            file_size=len(result_bytes),
            width=img.width,
            height=img.height,
        )
        db.add(photo)
        await db.flush()
        await db.refresh(photo)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图片处理失败: {str(e)}")

    # 微信小程序：返回 base64 JSON
    if json_response == "true":
        b64 = base64.b64encode(result_bytes).decode()
        return JSONResponse(content={
            "image": f"data:image/jpeg;base64,{b64}",
            "filename": filename,
            "style": style,
            "photo_id": photo.id,
        })

    # 标准返回
    return Response(
        content=result_bytes,
        media_type="image/jpeg",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
