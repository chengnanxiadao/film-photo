"""微信登录 / JWT 认证"""

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.user import UserLoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/wx-login", response_model=TokenResponse)
async def wx_login(body: UserLoginRequest, db: AsyncSession = Depends(get_db)):
    """
    微信登录：
    1. 前端 wx.login() 获取 code
    2. 后端用 code 向微信服务器换 openid
    3. 新用户自动注册，老用户直接登录
    4. 返回 JWT token
    """
    # 开发模式：没有配置微信凭证时用模拟登录
    if not settings.WX_APPID or not settings.WX_SECRET:
        # ⚠️ 仅开发环境使用！生产环境务必配置 WX_APPID / WX_SECRET
        mock_openid = f"mock_openid_{body.code[:16]}" if body.code else "mock_openid_dev"
        return await _login_or_register(mock_openid, db)

    # 真实微信登录流程
    wx_url = "https://api.weixin.qq.com/sns/jscode2session"
    params = {
        "appid": settings.WX_APPID,
        "secret": settings.WX_SECRET,
        "js_code": body.code,
        "grant_type": "authorization_code",
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(wx_url, params=params)
            data = resp.json()
    except httpx.RequestError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="微信服务器通信失败",
        )

    if "errcode" in data and data["errcode"] != 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"微信登录失败: {data.get('errmsg', 'unknown')}",
        )

    openid = data.get("openid")
    unionid = data.get("unionid")
    if not openid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="未获取到 openid",
        )

    return await _login_or_register(openid, db, unionid)


async def _login_or_register(
    openid: str, db: AsyncSession, unionid: str | None = None
) -> TokenResponse:
    """登录或注册用户"""
    result = await db.execute(select(User).where(User.openid == openid))
    user = result.scalar_one_or_none()

    if user is None:
        # 新用户自动注册
        user = User(openid=openid, unionid=unionid)
        db.add(user)
        await db.flush()
        await db.refresh(user)
    elif unionid and not user.unionid:
        # 补充 unionid
        user.unionid = unionid
        await db.flush()

    token = create_access_token(data={"sub": user.openid})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)):
    """获取当前登录用户信息"""
    return UserOut.model_validate(current_user)
