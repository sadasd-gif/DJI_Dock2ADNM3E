#!/bin/bash

# WebRTC直播启动脚本

echo "🚀 启动WebRTC直播系统..."
echo ""

# 检查mediamtx是否存在
if [ ! -f "./mediamtx" ]; then
    echo "❌ MediaMTX未安装"
    echo "请先运行: bash install_mediamtx.sh"
    exit 1
fi

# 检查mediamtx.yml是否存在
if [ ! -f "./mediamtx.yml" ]; then
    echo "❌ 配置文件mediamtx.yml不存在"
    exit 1
fi

# 检查frontend_server.py是否存在
if [ ! -f "./frontend_server.py" ]; then
    echo "❌ 前端服务器frontend_server.py不存在"
    exit 1
fi

echo "✅ 所有文件检查通过"
echo ""

# 启动MediaMTX（后台运行）
echo "📡 启动MediaMTX服务器..."
./mediamtx mediamtx.yml > mediamtx.log 2>&1 &
MEDIAMTX_PID=$!

# 等待MediaMTX启动
sleep 2

# 检查MediaMTX是否成功启动
if ps -p $MEDIAMTX_PID > /dev/null; then
    echo "✅ MediaMTX启动成功 (PID: $MEDIAMTX_PID)"
else
    echo "❌ MediaMTX启动失败，查看mediamtx.log获取详情"
    exit 1
fi

echo ""

# 启动前端服务器（前台运行）
echo "🌐 启动前端服务器..."
echo "访问地址: http://localhost:8888"
echo ""
echo "按 Ctrl+C 停止所有服务"
echo ""

# 捕获退出信号，清理进程
trap "echo ''; echo '🛑 停止服务...'; kill $MEDIAMTX_PID 2>/dev/null; exit" INT TERM

# 启动前端服务器
python3 frontend_server.py

# 如果前端服务器退出，清理MediaMTX
kill $MEDIAMTX_PID 2>/dev/null