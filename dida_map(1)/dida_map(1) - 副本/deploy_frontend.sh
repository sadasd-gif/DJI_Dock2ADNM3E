#!/bin/bash

# ============================================
# 前端服务部署脚本
# ============================================

set -e

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo ""
echo "========================================"
echo "🎨 前端服务部署脚本"
echo "========================================"
echo ""

# 获取当前目录
CURRENT_DIR="$(pwd)"
echo -e "${BLUE}📍 当前目录: $CURRENT_DIR${NC}"
echo ""

# 检查是否在正确目录
if [ ! -f "frontend_server.py" ]; then
    echo -e "${RED}❌ 错误：请在前端项目根目录下运行此脚本${NC}"
    echo "当前目录应包含 frontend_server.py 文件"
    exit 1
fi

# 询问是否继续
read -p "是否开始部署前端服务？(y/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "部署已取消"
    exit 0
fi

# ============================================
# 步骤1: 创建虚拟环境
# ============================================
echo ""
echo "========================================"
echo "🐍 [1/3] 创建Python虚拟环境..."
echo "========================================"

if [ -d "venv" ]; then
    echo -e "${YELLOW}⚠️  虚拟环境已存在，是否删除重建？(y/n)${NC}"
    read -p "" -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf venv
        python3 -m venv venv
        echo -e "${GREEN}✅ 虚拟环境重建完成${NC}"
    else
        echo "使用现有虚拟环境"
    fi
else
    python3 -m venv venv
    echo -e "${GREEN}✅ 虚拟环境创建完成${NC}"
fi

# 激活虚拟环境
source venv/bin/activate

# ============================================
# 步骤2: 安装依赖
# ============================================
echo ""
echo "========================================"
echo "📚 [2/3] 安装Python依赖..."
echo "========================================"

pip install --upgrade pip
pip install -r requirements.txt

echo -e "${GREEN}✅ 依赖安装完成${NC}"

# ============================================
# 步骤2.5: 下载Linux版本的MediaMTX
# ============================================
echo ""
echo "========================================"
echo "📥 [2.5/3] 下载MediaMTX（Linux版本）..."
echo "========================================"

# 检测系统架构
ARCH=$(uname -m)
echo -e "${BLUE}系统架构: $ARCH${NC}"

# 确定下载版本
if [ "$ARCH" = "x86_64" ]; then
    MEDIAMTX_VERSION="mediamtx_v1.5.1_linux_amd64"
elif [ "$ARCH" = "aarch64" ] || [ "$ARCH" = "arm64" ]; then
    MEDIAMTX_VERSION="mediamtx_v1.5.1_linux_arm64v8"
else
    echo -e "${YELLOW}⚠️  不支持的架构: $ARCH，跳过MediaMTX安装${NC}"
    echo "直播功能将不可用"
    SKIP_MEDIAMTX=true
fi

if [ "$SKIP_MEDIAMTX" != "true" ]; then
    # 备份旧的mediamtx（如果存在且是Mac版本）
    if [ -f "mediamtx" ]; then
        echo "发现现有mediamtx文件，检查是否为Mac版本..."
        if file mediamtx | grep -q "Mach-O"; then
            echo "检测到Mac版本，正在备份..."
            mv mediamtx mediamtx.mac.backup
            echo -e "${GREEN}✅ 已备份为 mediamtx.mac.backup${NC}"
        elif file mediamtx | grep -q "ELF.*x86-64"; then
            echo -e "${GREEN}✅ 已存在Linux版本，跳过下载${NC}"
            chmod +x mediamtx
            SKIP_DOWNLOAD=true
        fi
    fi
    
    if [ "$SKIP_DOWNLOAD" != "true" ]; then
        DOWNLOAD_URL="https://github.com/bluenviron/mediamtx/releases/download/v1.5.1/${MEDIAMTX_VERSION}.tar.gz"
        
        echo "正在下载MediaMTX..."
        echo "URL: $DOWNLOAD_URL"
        
        wget -q --show-progress -O mediamtx.tar.gz "$DOWNLOAD_URL"
        
        if [ $? -eq 0 ]; then
            echo "正在解压..."
            tar -xzf mediamtx.tar.gz
            chmod +x mediamtx
            rm mediamtx.tar.gz
            echo -e "${GREEN}✅ MediaMTX下载完成${NC}"
        else
            echo -e "${YELLOW}⚠️  MediaMTX下载失败，直播功能将不可用${NC}"
            echo "你可以稍后手动运行: ./下载MediaMTX-Linux.sh"
        fi
    fi
fi

# ============================================
# 步骤3: 创建systemd服务
# ============================================
echo ""
echo "========================================"
echo "🔧 [3/3] 创建systemd服务..."
echo "========================================"

SERVICE_FILE="/etc/systemd/system/dj-dock2-frontend.service"

sudo tee $SERVICE_FILE > /dev/null <<EOF
[Unit]
Description=DJ Dock2 Frontend Service
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$CURRENT_DIR
ExecStart=$CURRENT_DIR/venv/bin/python3 frontend_server.py
Restart=always
RestartSec=5
Environment="PATH=$CURRENT_DIR/venv/bin:/usr/local/bin:/usr/bin:/bin"

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable dj-dock2-frontend

echo -e "${GREEN}✅ systemd服务创建完成${NC}"

# ============================================
# 完成
# ============================================
echo ""
echo "========================================"
echo "🎉 前端部署完成！"
echo "========================================"
echo ""
echo "📝 服务管理命令："
echo "   启动服务: sudo systemctl start dj-dock2-frontend"
echo "   停止服务: sudo systemctl stop dj-dock2-frontend"
echo "   重启服务: sudo systemctl restart dj-dock2-frontend"
echo "   查看状态: sudo systemctl status dj-dock2-frontend"
echo "   查看日志: sudo journalctl -u dj-dock2-frontend -f"
echo ""
echo "🌐 访问地址："
echo "   前端页面: http://localhost:8888"
echo ""

# 询问是否立即启动
read -p "是否立即启动前端服务？(y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "正在启动服务..."
    sudo systemctl start dj-dock2-frontend
    sleep 2
    
    echo ""
    echo "服务状态："
    sudo systemctl status dj-dock2-frontend --no-pager
fi

echo ""
echo "🚀 前端部署脚本执行完毕！"
echo ""
