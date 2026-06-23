"""微信小程序后端入口"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import api_router
from app.core.config import settings
from app.core.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化数据库"""
    await init_db()
    yield


app = FastAPI(
    title="微信小程序后端 API",
    description="微信小程序后端服务",

    version="0.2.0",
    lifespan=lifespan,
)

# CORS — 允许小程序前端跨域访问
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件（上传的图片）
static_dir = Path(__file__).parent / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# 注册路由
app.include_router(api_router)


@app.get("/")
async def root():
    return {
        "message": "微信小程序后端 API 服务运行中",
        "version": "0.2.0",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
