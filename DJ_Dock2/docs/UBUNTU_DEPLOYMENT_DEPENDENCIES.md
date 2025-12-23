# Ubuntu 部署依赖清单

## 系统要求
- **操作系统**: Ubuntu 20.04 LTS 或更高版本
- **内存**: 至少 4GB RAM（推荐 8GB+）
- **磁盘空间**: 至少 20GB 可用空间
- **网络**: 稳定的互联网连接

---

## 一、系统级依赖

### 1.1 更新系统
```bash
sudo apt update
sudo apt upgrade -y
```

### 1.2 基础工具
```bash
sudo apt install -y \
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
```

### 1.3 Python 环境
```bash
# Python 3.8+ (Ubuntu 20.04 默认自带)
sudo apt install -y \
    python3 \
    python3-pip \
    python3-dev \
    python3-venv
```

### 1.4 地理空间库依赖
```bash
sudo apt install -y \
    gdal-bin \
    libgdal-dev \
    python3-gdal \
    libspatialindex-dev \
    libgeos-dev \
    libproj-dev
```

### 1.5 图像处理库
```bash
sudo apt install -y \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libwebp-dev \
    libopenjp2-7-dev
```

### 1.6 其他系统库
```bash
sudo apt install -y \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev
```

---

## 二、PostgreSQL 数据库

### 2.1 安装 PostgreSQL
```bash
# 安装 PostgreSQL 14
sudo apt install -y postgresql-14 postgresql-contrib-14 postgresql-14-postgis-3
```

### 2.2 安装 PostGIS 扩展
```bash
sudo apt install -y postgis postgresql-14-postgis-3-scripts
```

### 2.3 启动并设置开机自启
```bash
sudo systemctl start postgresql
sudo systemctl enable postgresql
sudo systemctl status postgresql
```

### 2.4 数据库配置
```bash
# 切换到 postgres 用户
sudo -u postgres psql

# 在 psql 中执行以下命令：
CREATE DATABASE dj_dock2;
CREATE USER dj_user WITH PASSWORD 'your_secure_password';
GRANT ALL PRIVILEGES ON DATABASE dj_dock2 TO dj_user;

# 启用 PostGIS 扩展
\c dj_dock2
CREATE EXTENSION postgis;
CREATE EXTENSION postgis_topology;

# 退出
\q
```

### 2.5 配置远程访问（如需要）
```bash
# 编辑 postgresql.conf
sudo vim /etc/postgresql/14/main/postgresql.conf
# 修改: listen_addresses = '*'

# 编辑 pg_hba.conf
sudo vim /etc/postgresql/14/main/pg_hba.conf
# 添加: host    all    all    0.0.0.0/0    md5

# 重启服务
sudo systemctl restart postgresql
```

---

## 三、Python 依赖包

### 3.1 后端依赖 (DJ_Dock2)
创建虚拟环境：
```bash
cd /path/to/DJ_Dock2
python3 -m venv venv
source venv/bin/activate
```

安装依赖：
```bash
pip install --upgrade pip setuptools wheel

# 核心框架
pip install tornado==6.4.0
pip install aiohttp==3.9.1
pip install requests==2.31.0

# 数据库相关
pip install psycopg2-binary==2.9.9
pip install SQLAlchemy==2.0.23

# 地理空间处理
pip install GDAL==3.4.1  # 版本需与系统 GDAL 匹配
pip install Shapely==2.0.2
pip install Fiona==1.9.5
pip install pyproj==3.6.1
pip install geopandas==0.14.1
pip install Rtree==1.1.0

# 图像处理
pip install Pillow==10.1.0
pip install opencv-python==4.8.1.78
pip install numpy==1.24.3

# KMZ/KML 处理
pip install simplekml==1.3.6
pip install lxml==4.9.3

# 文件处理
pip install python-multipart==0.0.6
pip install aiofiles==23.2.1

# 阿里云 OSS
pip install oss2==2.18.3

# 工具库
pip install python-dotenv==1.0.0
pip install PyYAML==6.0.1
pip install qrcode==7.4.2
pip install matplotlib==3.8.2
pip install scipy==1.11.4

# WebSocket
pip install websockets==12.0
```

### 3.2 前端依赖 (dida_map)
```bash
cd /path/to/dida_map
python3 -m venv venv
source venv/bin/activate

pip install --upgrade pip

# Web 服务器
pip install tornado==6.4.0
pip install aiohttp==3.9.1

# 视频流处理
pip install opencv-python==4.8.1.78
pip install numpy==1.24.3
pip install av==11.0.0

# WebRTC
pip install aiortc==1.6.0
```

---

## 四、MediaMTX (WebRTC 流媒体服务器)

### 4.1 下载安装
```bash
cd /opt
sudo wget https://github.com/bluenviron/mediamtx/releases/download/v1.3.0/mediamtx_v1.3.0_linux_amd64.tar.gz
sudo tar -xzf mediamtx_v1.3.0_linux_amd64.tar.gz
sudo chmod +x mediamtx
```

### 4.2 配置文件
```bash
# 复制配置文件
sudo cp /path/to/dida_map/mediamtx.yml /opt/mediamtx.yml
```

### 4.3 创建 systemd 服务
```bash
sudo vim /etc/systemd/system/mediamtx.service
```

内容：
```ini
[Unit]
Description=MediaMTX RTSP/WebRTC Server
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt
ExecStart=/opt/mediamtx /opt/mediamtx.yml
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启动服务：
```bash
sudo systemctl daemon-reload
sudo systemctl start mediamtx
sudo systemctl enable mediamtx
sudo systemctl status mediamtx
```

---

## 五、快速安装脚本

创建 `install_dependencies.sh`:
```bash
#!/bin/bash
echo "开始安装 DJ_Dock2 项目依赖..."

# 更新系统
sudo apt update && sudo apt upgrade -y

# 安装基础工具
sudo apt install -y build-essential git curl wget vim unzip \
    software-properties-common apt-transport-https ca-certificates \
    gnupg lsb-release

# 安装 Python
sudo apt install -y python3 python3-pip python3-dev python3-venv

# 安装地理空间库
sudo apt install -y gdal-bin libgdal-dev python3-gdal \
    libspatialindex-dev libgeos-dev libproj-dev

# 安装图像处理库
sudo apt install -y libjpeg-dev libpng-dev libtiff-dev \
    libwebp-dev libopenjp2-7-dev

# 安装其他系统库
sudo apt install -y libpq-dev libssl-dev libffi-dev \
    libxml2-dev libxslt1-dev zlib1g-dev

# 安装 PostgreSQL + PostGIS
sudo apt install -y postgresql-14 postgresql-contrib-14 \
    postgresql-14-postgis-3 postgis postgresql-14-postgis-3-scripts

# 启动 PostgreSQL
sudo systemctl start postgresql
sudo systemctl enable postgresql

echo "系统依赖安装完成！"
```

---

## 六、验证安装

```bash
# 检查 Python 版本
python3 --version  # 应该 >= 3.8

# 检查 PostgreSQL
sudo -u postgres psql -c "SELECT version();"

# 检查 GDAL
gdalinfo --version

# 检查服务状态
sudo systemctl status postgresql
```

---

**文档版本**: 1.0  
**更新日期**: 2025-12-10