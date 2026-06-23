"""胶片照片记录模型 — 用户每次处理后的照片"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Text, Float, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class FilmPhoto(Base):
    """已处理的胶片照片记录"""
    __tablename__ = "film_photos"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), index=True, nullable=False
    )
    # 图片
    filename: Mapped[str] = mapped_column(
        String(128), nullable=False, comment="服务器上的文件名"
    )
    url: Mapped[str] = mapped_column(
        String(256), nullable=False, comment="图片访问 URL"
    )
    thumbnail_url: Mapped[str | None] = mapped_column(
        String(256), nullable=True, comment="缩略图 URL"
    )
    # 处理参数
    style: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="胶片风格"
    )
    style_label: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="风格标签"
    )
    parameters: Mapped[dict | None] = mapped_column(
        JSON, nullable=True, comment="手动调整参数"
    )
    has_original: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否保存了原图"
    )
    original_url: Mapped[str | None] = mapped_column(
        String(256), nullable=True, comment="原图 URL"
    )
    # 元数据
    file_size: Mapped[int | None] = mapped_column(
        Float, nullable=True, comment="文件大小(bytes)"
    )
    width: Mapped[int | None] = mapped_column(
        Float, nullable=True, comment="图片宽度"
    )
    height: Mapped[int | None] = mapped_column(
        Float, nullable=True, comment="图片高度"
    )
    is_favorite: Mapped[bool] = mapped_column(
        Boolean, default=False, comment="是否收藏"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    def __repr__(self) -> str:
        return f"<FilmPhoto {self.style} by {self.user_id[:8]}>"
