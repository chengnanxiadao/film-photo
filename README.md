# 🎞️ 胶片相机 — 微信小程序

```
backend/   ← FastAPI 后端（Python）
frontend/  ← 微信小程序前端
```

## 快速开始

### 后端

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 前端

用微信开发者工具打开 `frontend/` 目录，导入项目即可。

## API 文档

后端启动后访问 http://localhost:8000/docs

## 测试

```bash
cd backend
source venv/bin/activate
pytest -v
```
