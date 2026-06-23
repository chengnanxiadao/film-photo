"""业务模型 Schema（示例）"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ItemCreate(BaseModel):
    """创建条目"""
    title: str = Field(..., min_length=1, max_length=128)
    description: Optional[str] = Field(None, max_length=2000)
    price: Optional[float] = Field(None, ge=0)
    image_url: Optional[str] = Field(None, max_length=512)


class ItemUpdate(BaseModel):
    """更新条目"""
    title: Optional[str] = Field(None, min_length=1, max_length=128)
    description: Optional[str] = Field(None, max_length=2000)
    price: Optional[float] = Field(None, ge=0)
    image_url: Optional[str] = Field(None, max_length=512)
    is_published: Optional[bool] = None


class ItemOut(BaseModel):
    """条目返回"""
    id: str
    title: str
    description: Optional[str] = None
    price: Optional[float] = None
    image_url: Optional[str] = None
    is_published: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ItemList(BaseModel):
    """条目列表"""
    items: list[ItemOut]
    total: int
