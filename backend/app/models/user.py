"""用户模型 — 微信小程序用户"""

import uuid
from datetime import datetime, timezone

from sqlalchemy import String, Boolean, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    openid: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False, comment="微信 openid"
    )
    unionid: Mapped[str | None] = mapped_column(
        String(128), nullable=True, comment="微信 unionid（跨平台用）"
    )
    nickname: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="微信昵称"
    )
    avatar_url: Mapped[str | None] = mapped_column(
        String(512), nullable=True, comment="微信头像 URL"
    )
    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True, comment="手机号"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, comment="是否激活"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<User {self.nickname or self.openid[:8]}>"
