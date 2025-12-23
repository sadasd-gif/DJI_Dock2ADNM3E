#!/bin/bash

# ============================================
# DJ_Dock2 Linux一键部署脚本
# ============================================
# 适用于：Ubuntu 20.04/22.04
# 使用方法：
#   1. U盘拷贝整个DJ_Dock2目录到Linux服务器
#   2. cd /path/to/DJ_Dock2
#   3. chmod +x deploy_linux.sh
#   4. ./deploy_linux.sh
# ============================================

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo ""
echo "========================================"
echo "🚀 DJ_Dock2 Linux一键部署脚本"
echo "========================================"
echo ""

# 获取当前目录
CURRENT_DIR="$(pwd)"
echo -e "${BLUE}📍 当前目录: $CURRENT_DIR${NC}"
echo ""

# 检查是否在DJ_Dock2目录
if [ ! -f "app.py" ] || [ ! -f "config.json" ]; then
    echo -e "${RED}❌ 错误：请在DJ_Dock2项目根目录下运行此脚本${NC}"
    echo "当前目录应包含 app.py 和 config.json 文件"
    exit 1
fi

# 检查Python版本
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo -e "${BLUE}🐍 Python版本: $PYTHON_VERSION${NC}"

# 询问是否继续
echo ""
read -p "是否开始部署？(y/n): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "部署已取消"
    exit 0
fi

# ============================================
# 步骤1: 安装系统依赖
# ============================================
echo ""
echo "========================================"
echo "📦 [1/6] 安装系统依赖..."
echo "========================================"

echo "正在更新软件包列表..."
sudo apt update

echo ""
echo "正在安装系统依赖包（这可能需要几分钟）..."
sudo apt install -y \
    build-essential \
    python3 \
    python3-pip \
    python3-dev \
    python3-venv \
    gdal-bin \
    libgdal-dev \
    libspatialindex-dev \
    libgeos-dev \
    libproj-dev \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libwebp-dev \
    libopenjp2-7-dev \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    postgresql-14 \
    postgresql-contrib-14 \
    postgresql-14-postgis-3 \
    postgis

echo -e "${GREEN}✅ 系统依赖安装完成${NC}"

# ============================================
# 步骤2: 配置PostgreSQL
# ============================================
echo ""
echo "========================================"
echo "🗄️  [2/6] 配置PostgreSQL数据库..."
echo "========================================"

# 启动PostgreSQL
sudo systemctl start postgresql
sudo systemctl enable postgresql

# 从config.json读取数据库配置
DB_PASSWORD=$(python3 -c "import json; print(json.load(open('config.json'))['database']['password'])")

if [ -z "$DB_PASSWORD" ]; then
    echo -e "${YELLOW}⚠️  config.json中数据库密码为空${NC}"
    read -sp "请输入PostgreSQL数据库密码: " DB_PASSWORD
    echo ""
    
    # 更新config.json
    python3 << EOF
import json
with open('config.json', 'r') as f:
    config = json.load(f)
config['database']['password'] = '$DB_PASSWORD'
with open('config.json', 'w') as f:
    json.dump(config, f, indent=2, ensure_ascii=False)
EOF
fi

# 创建数据库
echo "正在创建数据库..."
sudo -u postgres psql << EOF
-- 删除已存在的数据库（如果存在）
DROP DATABASE IF EXISTS task_db;

-- 创建新数据库
CREATE DATABASE task_db;

-- 设置postgres用户密码
ALTER USER postgres WITH PASSWORD '$DB_PASSWORD';

-- 授予权限
GRANT ALL PRIVILEGES ON DATABASE task_db TO postgres;

-- 连接到数据库并启用PostGIS
\c task_db
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
EOF

# 初始化表结构
if [ -f "docs/create_tables.sql" ]; then
    echo "正在初始化数据库表结构..."
    sudo -u postgres psql -d task_db -f docs/create_tables.sql 2>/dev/null || echo "表结构初始化完成（可能已存在）"
fi

echo -e "${GREEN}✅ PostgreSQL配置完成${NC}"

# ============================================
# 步骤3: 创建Python虚拟环境
# ============================================
echo ""
echo "========================================"
echo "🐍 [3/6] 创建Python虚拟环境..."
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
# 步骤4: 安装Python依赖（严格按顺序）
# ============================================
echo ""
echo "========================================"
echo "📚 [4/6] 安装Python依赖..."
echo "========================================"

# 升级pip
echo "正在升级pip..."
pip install --upgrade pip

# 检测系统GDAL版本
GDAL_VERSION=$(gdal-config --version 2>/dev/null || echo "")

if [ -z "$GDAL_VERSION" ]; then
    echo -e "${RED}❌ 未检测到GDAL，请先安装系统依赖${NC}"
    exit 1
fi

echo -e "${BLUE}系统GDAL版本: $GDAL_VERSION${NC}"

# 第一步：安装基础构建工具
echo ""
echo "步骤1/5: 安装基础构建工具..."
pip install setuptools>=65.0.0 wheel>=0.38.0 Cython>=0.29.0

# 第二步：安装numpy（必须在其他科学计算库之前）
echo ""
echo "步骤2/5: 安装numpy..."
pip install numpy==1.24.3

# 第三步：安装GDAL Python绑定（必须在地理空间库之前）
echo ""
echo "步骤3/5: 安装GDAL Python绑定..."
pip install GDAL==$GDAL_VERSION

# 第四步：安装其他依赖（按requirements_linux.txt的顺序）
echo ""
echo "步骤4/5: 安装其他Python依赖（这可能需要几分钟）..."
if [ -f "requirements_linux.txt" ]; then
    # 跳过已安装的numpy和GDAL
    grep -v "^numpy" requirements_linux.txt | grep -v "^GDAL" | grep -v "^setuptools" | grep -v "^wheel" | grep -v "^Cython" | grep -v "^#" | grep -v "^$" > /tmp/requirements_filtered.txt
    pip install -r /tmp/requirements_filtered.txt
    rm /tmp/requirements_filtered.txt
else
    echo -e "${YELLOW}⚠️  未找到requirements_linux.txt，使用requirements.txt${NC}"
    pip install -r requirements.txt
fi

# 第五步：安装可选依赖
echo ""
echo "步骤5/5: 可选依赖..."
read -p "是否安装rasterio（栅格处理库）？(y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    pip install rasterio==1.3.9
fi

echo ""
echo -e "${GREEN}✅ Python依赖安装完成${NC}"

# 验证关键依赖
echo ""
echo "验证关键依赖..."
python3 << 'EOF'
import sys
try:
    import numpy
    print(f"✓ numpy {numpy.__version__}")
    import tornado
    print(f"✓ tornado {tornado.version}")
    from osgeo import gdal
    print(f"✓ GDAL {gdal.__version__}")
    import geopandas
    print(f"✓ geopandas {geopandas.__version__}")
    import cv2
    print(f"✓ opencv {cv2.__version__}")
    print("\n所有关键依赖验证通过！")
except ImportError as e:
    print(f"✗ 依赖验证失败: {e}", file=sys.stderr)
    sys.exit(1)
EOF

if [ $? -ne 0 ]; then
    echo -e "${RED}❌ 依赖验证失败，请检查安装日志${NC}"
    exit 1
fi

# ============================================
# 步骤5: 创建必要目录
# ============================================
echo ""
echo "========================================"
echo "📁 [5/6] 创建必要目录..."
echo "========================================"

mkdir -p temp
mkdir -p data
mkdir -p logs
mkdir -p uploaded_photos
mkdir -p uploaded_metadata
mkdir -p static/results
mkdir -p received_kmz

echo -e "${GREEN}✅ 目录创建完成${NC}"

# ============================================
# 步骤6: 创建systemd服务
# ============================================
echo ""
echo "========================================"
echo "🔧 [6/6] 创建systemd服务..."
echo "========================================"

SERVICE_FILE="/etc/systemd/system/dj-dock2.service"

sudo tee $SERVICE_FILE > /dev/null <<EOF
[Unit]
Description=DJ Dock2 Backend Service
After=network.target postgresql.service

[Service]
Type=simple
User=$USER
WorkingDirectory=$CURRENT_DIR
ExecStart=$CURRENT_DIR/venv/bin/python3 app.py
Restart=always
RestartSec=5
Environment="PATH=$CURRENT_DIR/venv/bin:/usr/local/bin:/usr/bin:/bin"

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable dj-dock2

echo -e "${GREEN}✅ systemd服务创建完成${NC}"

# ============================================
# 配置防火墙（可选）
# ============================================
echo ""
echo "========================================"
echo "🔥 配置防火墙（可选）"
echo "========================================"

if command -v ufw &> /dev/null; then
    read -p "是否配置UFW防火墙？(y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        sudo ufw allow 22/tcp      # SSH
        sudo ufw allow 8080/tcp    # 后端API
        sudo ufw allow 8888/tcp    # 前端
        sudo ufw allow 8554/tcp    # RTSP
        sudo ufw allow 8889/tcp    # WebRTC
        
        read -p "是否启用UFW防火墙？(y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            sudo ufw --force enable
            echo -e "${GREEN}✅ 防火墙已启用${NC}"
        fi
    fi
else
    echo -e "${YELLOW}⚠️  未安装UFW，跳过防火墙配置${NC}"
fi

# ============================================
# 部署完成
# ============================================
echo ""
echo "========================================"
echo "🎉 部署完成！"
echo "========================================"
echo ""
echo -e "${GREEN}✅ DJ_Dock2已成功部署到Linux系统${NC}"
echo ""
echo "📝 服务管理命令："
echo "   启动服务: sudo systemctl start dj-dock2"
echo "   停止服务: sudo systemctl stop dj-dock2"
echo "   重启服务: sudo systemctl restart dj-dock2"
echo "   查看状态: sudo systemctl status dj-dock2"
echo "   查看日志: sudo journalctl -u dj-dock2 -f"
echo ""
echo "📁 项目目录: $CURRENT_DIR"
echo "📄 配置文件: $CURRENT_DIR/config.json"
echo "📋 日志目录: $CURRENT_DIR/logs/"
echo ""
echo "🌐 访问地址："
echo "   后端API: http://localhost:8080"
echo "   配置API: http://localhost:8080/api/config"
echo "   健康检查: http://localhost:8080/api/device/state"
echo ""
echo "⚙️  配置说明："
echo "   如需修改配置，请编辑: vim config.json"
echo "   修改后重启服务: sudo systemctl restart dj-dock2"
echo ""

# 询问是否立即启动
read -p "是否立即启动服务？(y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo ""
    echo "正在启动服务..."
    sudo systemctl start dj-dock2
    sleep 3
    
    echo ""
    echo "服务状态："
    sudo systemctl status dj-dock2 --no-pager
    
    echo ""
    echo "测试API连接..."
    sleep 2
    curl -s http://localhost:8080/api/config > /dev/null && \
        echo -e "${GREEN}✅ API连接成功！${NC}" || \
        echo -e "${YELLOW}⚠️  API暂未响应，请查看日志${NC}"
fi

echo ""
echo "🚀 部署脚本执行完毕！"
echo ""
