#!/bin/bash

# MediaMTX安装脚本 - 支持macOS和Linux

echo "🚀 开始安装MediaMTX..."

# 检测操作系统
OS=$(uname -s)
ARCH=$(uname -m)

echo "检测到系统: $OS $ARCH"

# 设置版本
VERSION="v1.5.0"

# 根据系统选择下载链接
if [ "$OS" = "Darwin" ]; then
    # macOS
    if [ "$ARCH" = "arm64" ]; then
        URL="https://github.com/bluenviron/mediamtx/releases/download/${VERSION}/mediamtx_${VERSION}_darwin_arm64.tar.gz"
    else
        URL="https://github.com/bluenviron/mediamtx/releases/download/${VERSION}/mediamtx_${VERSION}_darwin_amd64.tar.gz"
    fi
elif [ "$OS" = "Linux" ]; then
    # Linux
    if [ "$ARCH" = "aarch64" ] || [ "$ARCH" = "arm64" ]; then
        URL="https://github.com/bluenviron/mediamtx/releases/download/${VERSION}/mediamtx_${VERSION}_linux_arm64v8.tar.gz"
    elif [ "$ARCH" = "armv7l" ]; then
        URL="https://github.com/bluenviron/mediamtx/releases/download/${VERSION}/mediamtx_${VERSION}_linux_armv7.tar.gz"
    else
        URL="https://github.com/bluenviron/mediamtx/releases/download/${VERSION}/mediamtx_${VERSION}_linux_amd64.tar.gz"
    fi
else
    echo "❌ 不支持的操作系统: $OS"
    exit 1
fi

echo "📥 下载MediaMTX..."
echo "URL: $URL"

# 下载
wget -O mediamtx.tar.gz "$URL"

if [ $? -ne 0 ]; then
    echo "❌ 下载失败，尝试使用curl..."
    curl -L -o mediamtx.tar.gz "$URL"
fi

if [ $? -ne 0 ]; then
    echo "❌ 下载失败，请检查网络连接"
    exit 1
fi

echo "📦 解压MediaMTX..."
tar -xzf mediamtx.tar.gz

if [ $? -ne 0 ]; then
    echo "❌ 解压失败"
    exit 1
fi

# 添加执行权限
chmod +x mediamtx

# 清理
rm mediamtx.tar.gz

echo "✅ MediaMTX安装完成！"
echo ""
echo "📝 使用方法："
echo "1. 启动MediaMTX:"
echo "   ./mediamtx mediamtx.yml"
echo ""
echo "2. 启动前端服务器:"
echo "   python frontend_server.py"
echo ""
echo "3. 浏览器访问:"
echo "   http://localhost:8888"
echo ""
echo "🎯 WebRTC延迟: 0.5-1秒"