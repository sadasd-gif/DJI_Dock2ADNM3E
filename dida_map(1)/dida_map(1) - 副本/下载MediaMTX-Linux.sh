#!/bin/bash

# ============================================
# 下载Linux版本的MediaMTX
# ============================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo ""
echo "========================================"
echo "📥 下载Linux版本的MediaMTX"
echo "========================================"
echo ""

# 获取当前目录
CURRENT_DIR="$(pwd)"
echo -e "${BLUE}📍 当前目录: $CURRENT_DIR${NC}"

# 检测系统架构
ARCH=$(uname -m)
echo -e "${BLUE}🖥️  系统架构: $ARCH${NC}"

# 确定下载版本
if [ "$ARCH" = "x86_64" ]; then
    MEDIAMTX_VERSION="mediamtx_v1.5.1_linux_amd64"
    echo -e "${GREEN}✅ 将下载 AMD64 版本${NC}"
elif [ "$ARCH" = "aarch64" ] || [ "$ARCH" = "arm64" ]; then
    MEDIAMTX_VERSION="mediamtx_v1.5.1_linux_arm64v8"
    echo -e "${GREEN}✅ 将下载 ARM64 版本${NC}"
else
    echo -e "${RED}❌ 不支持的架构: $ARCH${NC}"
    echo "支持的架构: x86_64, aarch64, arm64"
    exit 1
fi

# 下载URL
DOWNLOAD_URL="https://github.com/bluenviron/mediamtx/releases/download/v1.5.1/${MEDIAMTX_VERSION}.tar.gz"

echo ""
echo "下载信息："
echo "  版本: MediaMTX v1.5.1"
echo "  架构: $ARCH"
echo "  URL: $DOWNLOAD_URL"
echo ""

# 询问是否继续
read -p "是否开始下载？(y/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "下载已取消"
    exit 0
fi

# 备份旧的mediamtx（如果存在）
if [ -f "mediamtx" ]; then
    echo ""
    echo "发现旧的mediamtx文件"
    mv mediamtx mediamtx.mac.backup
    echo -e "${GREEN}✅ 已备份为 mediamtx.mac.backup${NC}"
fi

# 下载MediaMTX
echo ""
echo "正在下载MediaMTX..."
wget -O mediamtx.tar.gz "$DOWNLOAD_URL"

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ 下载失败${NC}"
    echo "请检查网络连接或手动下载："
    echo "  $DOWNLOAD_URL"
    exit 1
fi

echo -e "${GREEN}✅ 下载完成${NC}"

# 解压
echo ""
echo "正在解压..."
tar -xzf mediamtx.tar.gz

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ 解压失败${NC}"
    exit 1
fi

echo -e "${GREEN}✅ 解压完成${NC}"

# 添加执行权限
chmod +x mediamtx

# 清理
rm mediamtx.tar.gz

# 验证
echo ""
echo "验证MediaMTX..."
./mediamtx --version

if [ $? -eq 0 ]; then
    echo ""
    echo -e "${GREEN}✅ MediaMTX安装成功！${NC}"
    echo ""
    echo "文件信息："
    ls -lh mediamtx
    echo ""
    echo "配置文件: mediamtx.yml"
    echo ""
    echo "端口配置："
    echo "  - RTSP: 8554"
    echo "  - WebRTC HTTP: 8889"
    echo "  - WebRTC UDP: 8189"
    echo ""
    echo "现在可以启动前端服务了："
    echo "  python3 frontend_server.py"
    echo ""
else
    echo -e "${RED}❌ MediaMTX验证失败${NC}"
    exit 1
fi

echo "========================================"
