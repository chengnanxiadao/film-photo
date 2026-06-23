#!/bin/bash
# 微信小程序后端启动脚本

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$PROJECT_DIR/venv"

echo "🔧 微信小程序后端开发环境"
echo "========================"
echo ""

start_api() {
    echo "📡 启动 API 服务 (uvicorn)..."
    cd "$PROJECT_DIR"
    source "$VENV/bin/activate"
    exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
}

start_code_server() {
    echo "🖥️  启动 VS Code Server..."
    exec code-server --config /root/.config/code-server/config.yaml
}

case "$1" in
    api)
        start_api
        ;;
    code-server|code|cs)
        start_code_server
        ;;
    *)
        echo "用法: $0 {api|code-server}"
        echo ""
        echo "  api         启动 FastAPI 开发服务器 (端口 8000)"
        echo "  code-server 启动 VS Code Web 版 (端口 8080)"
        exit 1
        ;;
esac
