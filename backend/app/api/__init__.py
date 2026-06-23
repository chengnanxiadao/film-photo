"""所有 API 路由统一注册"""

from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.items import router as items_router
from app.api.upload import router as upload_router
from app.api.process import router as process_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(items_router)
api_router.include_router(upload_router)
api_router.include_router(process_router)

__all__ = ["api_router"]
