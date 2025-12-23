#!/bin/bash

echo "🚀 启动RTSP推流到MediaMTX..."
echo ""
echo "📡 源地址将从config.json读取 (默认: rtsp://djiuser:123456@192.168.31.214:8554/streaming/live/1)"
echo "🎯 目标地址: rtsp://localhost:8554/drone"
echo "🌐 WebRTC播放: http://localhost:8889/drone/"
echo ""
echo "⚠️  请确保："
echo "   1. MediaMTX已启动 (./mediamtx)"
echo "   2. 无人机已连接并推流"
echo "   3. 已安装ffmpeg"
echo "   4. 已在DJ_Dock2/config.json中配置正确的TARGET_HOST_IP"
echo ""
echo "按Ctrl+C停止推流"
echo "================================"
echo ""

cd "$(dirname "$0")"
python3 push_to_mediamtx.py