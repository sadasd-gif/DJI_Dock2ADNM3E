#!/bin/bash

echo "========================================"
echo "无人机航线规划系统 - Linux/macOS启动脚本"
echo "========================================"
echo ""

# 获取脚本所在目录
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# 启动后端
echo "[1/3] 启动后端服务 (8080端口)..."
cd "$SCRIPT_DIR/DJ_Dock2"
if [ -d "venv" ]; then
    source venv/bin/activate
fi
python3 app.py &
BACKEND_PID=$!
echo "后端PID: $BACKEND_PID"

# 等待后端启动
echo "[2/3] 等待后端启动..."
sleep 5

# 启动前端
echo "[3/3] 启动前端服务 (8888端口)..."
cd "$SCRIPT_DIR/dida_map(1)/dida_map(1) - 副本"
python3 frontend_server.py &
FRONTEND_PID=$!
echo "前端PID: $FRONTEND_PID"

echo ""
echo "========================================"
echo "✅ 系统启动完成！"
echo "========================================"
echo ""
echo "📱 前端访问: http://localhost:8888"
echo "🔧 后端API: http://localhost:8080"
echo "📺 直播流: http://localhost:8889/drone/"
echo ""
echo "💡 提示: 按 Ctrl+C 停止所有服务"
echo ""

# 保存PID到文件
echo $BACKEND_PID > /tmp/drone_backend.pid
echo $FRONTEND_PID > /tmp/drone_frontend.pid

# 等待用户中断
trap "echo ''; echo '正在停止服务...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; rm -f /tmp/drone_backend.pid /tmp/drone_frontend.pid; echo '✅ 服务已停止'; exit 0" INT TERM

# 保持脚本运行
wait