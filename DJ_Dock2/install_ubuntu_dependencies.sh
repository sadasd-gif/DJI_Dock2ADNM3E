#!/bin/bash

# DJ_Dock2 Ubuntu 依赖安装脚本
# 适用于 Ubuntu 20.04/22.04
# 运行方式: sudo bash install_ubuntu_dependencies.sh

set -e  # 遇到错误立即退出

echo "=========================================="
echo "DJ_Dock2 Ubuntu 依赖安装脚本"
echo "=========================================="
echo ""

# 检查是否以 root 权限运行
if [ "$EUID" -ne 0 ]; then 
    echo "❌ 请使用 sudo 运行此脚本"
    echo "   sudo bash install_ubuntu_dependencies.sh"
    exit 1
fi

# 获取实际用户名（即使使用 sudo）
ACTUAL_USER=${SUDO_USER:-$USER}
echo "✓ 当前用户: $ACTUAL_USER"
echo ""

# 1. 更新系统
echo "📦 步骤 1/8: 更新系统..."
apt update
apt upgrade -y
echo "✓ 系统更新完成"
echo ""

# 2. 安装基础工具
echo "🔧 步骤 2/8: 安装基础开发工具..."
apt install -y \
    build-essential \
    git \
    curl \
    wget \
    vim \
    unzip \
    software-properties-common \
    apt-transport-https \
    ca-certificates \
    gnupg \
    lsb-release
echo "✓ 基础工具安装完成"
echo ""

# 3. 安装 Python 环境
echo "🐍 步骤 3/8: 安装 Python 环境..."
apt install -y \
    python3 \
    python3-pip \
    python3-dev \
    python3-venv
echo "✓ Python 版本: $(python3 --version)"
echo ""

# 4. 安装地理空间处理库
echo "🗺️  步骤 4/8: 安装地理空间处理库..."
apt install -y \
    gdal-bin \
    libgdal-dev \
    python3-gdal \
    libspatialindex-dev \
    libgeos-dev \
    libproj-dev
echo "✓ GDAL 版本: $(gdalinfo --version)"
echo ""

# 5. 安装图像处理库
echo "🖼️  步骤 5/8: 安装图像处理库..."
apt install -y \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libwebp-dev \
    libopenjp2-7-dev
echo "✓ 图像处理库安装完成"
echo ""

# 6. 安装其他系统库
echo "📚 步骤 6/8: 安装其他系统库..."
apt install -y \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev
echo "✓ 系统库安装完成"
echo ""

# 7. 安装 PostgreSQL + PostGIS
echo "🐘 步骤 7/8: 安装 PostgreSQL 和 PostGIS..."
apt install -y \
    postgresql-14 \
    postgresql-contrib-14 \
    postgresql-14-postgis-3 \
    postgis \
    postgresql-14-postgis-3-scripts

# 启动 PostgreSQL
systemctl start postgresql
systemctl enable postgresql
echo "✓ PostgreSQL 版本: $(sudo -u postgres psql -c 'SELECT version();' | head -3 | tail -1)"
echo ""

# 8. 安装 UFW 防火墙
echo "🔥 步骤 8/8: 安装防火墙..."
apt install -y ufw
echo "✓ 防火墙安装完成（未启用）"
echo ""

# 显示安装摘要
echo "=========================================="
echo "✅ 所有系统依赖安装完成！"
echo "=========================================="
echo ""
echo "📋 安装摘要:"
echo "  • Python: $(python3 --version)"
echo "  • pip: $(pip3 --version | cut -d' ' -f2)"
echo "  • GDAL: $(gdalinfo --version)"
echo "  • PostgreSQL: 已安装并启动"
echo ""
echo "📝 下一步操作:"
echo "  1. 配置 PostgreSQL 数据库"
echo "     sudo -u postgres psql"
echo ""
echo "  2. 创建数据库和用户"
echo "     CREATE DATABASE task_db;"
echo "     CREATE USER postgres WITH PASSWORD 'your_password';"
echo "     GRANT ALL PRIVILEGES ON DATABASE task_db TO postgres;"
echo ""
echo "  3. 启用 PostGIS 扩展"
echo "     \\c task_db"
echo "     CREATE EXTENSION postgis;"
echo ""
echo "  4. 安装 Python 依赖"
echo "     cd /path/to/DJ_Dock2"
echo "     python3 -m venv venv"
echo "     source venv/bin/activate"
echo "     pip install -r requirements.txt"
echo ""
echo "  5. 查看完整部署文档"
echo "     cat docs/UBUNTU_DEPLOYMENT_CHECKLIST.md"
echo ""
echo "=========================================="