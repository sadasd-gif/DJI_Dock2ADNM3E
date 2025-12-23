# Ubuntu 部署依赖安装清单

> **项目**: DJ_Dock2 无人机航线规划系统  
> **更新日期**: 2025-12-10  
> **Python 版本要求**: 3.10+

---

## 📋 安装清单概览

- [ ] 系统基础依赖
- [ ] PostgreSQL 数据库 + PostGIS
- [ ] Python 环境和虚拟环境
- [ ] 后端 Python 依赖包
- [ ] 前端依赖
- [ ] MediaMTX 流媒体服务器（可选）
- [ ] 防火墙配置
- [ ] 环境变量配置

---

## 1️⃣ 系统基础依赖安装

### 1.1 更新系统
```bash
sudo apt update
sudo apt upgrade -y
```

### 1.2 安装基础开发工具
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

### 1.3 安装 Python 3.10+
```bash
# Ubuntu 22.04 默认是 Python 3.10
sudo apt install -y \
    python3 \
    python3-pip \
    python3-dev \
    python3-venv

# 验证版本
python3 --version  # 应该显示 3.10 或更高
```

### 1.4 安装地理空间处理库
```bash
sudo apt install -y \
    gdal-bin \
    libgdal-dev \
    python3-gdal \
    libspatialindex-dev \
    libgeos-dev \
    libproj-dev
```

### 1.5 安装图像处理库
```bash
sudo apt install -y \
    libjpeg-dev \
    libpng-dev \
    libtiff-dev \
    libwebp-dev \
    libopenjp2-7-dev
```

### 1.6 安装其他必需库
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

## 2️⃣ PostgreSQL 数据库安装

### 2.1 安装 PostgreSQL 14 + PostGIS
```bash
sudo apt install -y \
    postgresql-14 \
    postgresql-contrib-14 \
    postgresql-14-postgis-3 \
    postgis \
    postgresql-14-postgis-3-scripts
```

### 2.2 启动服务
```bash
sudo systemctl start postgresql
sudo systemctl enable postgresql
sudo systemctl status postgresql
```

### 2.3 创建数据库和用户
```bash
# 切换到 postgres 用户
sudo -u postgres psql

# 在 psql 命令行中执行：
CREATE DATABASE task_db;
CREATE USER postgres WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE task_db TO postgres;

# 启用 PostGIS 扩展
\c task_db
CREATE EXTENSION postgis;
CREATE EXTENSION postgis_topology;

# 退出
\q
```

### 2.4 初始化数据表
```bash
# 使用项目提供的 SQL 文件
sudo -u postgres psql -d task_db -f /path/to/DJ_Dock2/docs/create_tables.sql
```

---

## 3️⃣ 后端依赖安装 (DJ_Dock2)

### 3.1 创建项目目录
```bash
sudo mkdir -p /opt/dj_dock2
sudo chown $USER:$USER /opt/dj_dock2
cd /opt/dj_dock2
```

### 3.2 上传项目文件
```bash
# 将项目文件上传到 /opt/dj_dock2/DJ_Dock2/
# 可以使用 scp, rsync 或 git clone
```

### 3.3 创建虚拟环境
```bash
cd /opt/dj_dock2/DJ_Dock2
python3 -m venv venv
source venv/bin/activate
```

### 3.4 安装 Python 依赖
```bash
# 升级 pip
pip install --upgrade pip setuptools wheel

# 安装项目依赖（根据 requirements.txt）
pip install tornado==6.4.0
pip install psycopg2-binary==2.9.9
pip install requests==2.31.0
pip install urllib3==2.1.0
pip install aiohttp==3.9.1
pip install oss2==2.18.4
pip install pyserial==3.5
pip install geopandas==0.14.1
pip install shapely==2.0.2
pip install pyproj==3.6.1
pip install Rtree==1.1.0
pip install fiona==1.9.5
pip install Pillow==10.1.0
pip install rasterio==1.3.9
pip install opencv-python==4.8.1.78
pip install pyodm==1.5.10
pip install numpy==1.24.4
pip install pandas==2.1.4
pip install scikit-learn==1.3.2
pip install matplotlib==3.8.2
pip install qrcode==7.4.2
pip install gmssl==3.2.2
pip install colorama==0.4.6

# 或者直接使用 requirements.txt
pip install -r requirements.txt
```

---

## 4️⃣ 前端依赖安装 (dida_map)

### 4.1 创建前端目录
```bash
cd /opt/dj_dock2
# 上传 dida_map 项目文件
```

### 4.2 创建虚拟环境
```bash
cd /opt/dj_dock2/dida_map
python3 -m venv venv
source venv/bin/activate
```

### 4.3 安装依赖
```bash
pip install --upgrade pip
pip install tornado>=6.0
pip install psutil>=5.8.0
```

---

## 5️⃣ MediaMTX 流媒体服务器（可选）

### 5.1 下载安装
```bash
cd /opt
sudo wget https://github.com/bluenviron/mediamtx/releases/download/v1.3.0/mediamtx_v1.3.0_linux_amd64.tar.gz
sudo tar -xzf mediamtx_v1.3.0_linux_amd64.tar.gz
sudo chmod +x mediamtx
```

### 5.2 配置文件
```bash
# 复制项目中的配置文件
sudo cp /opt/dj_dock2/dida_map/mediamtx.yml /opt/mediamtx.yml
```

### 5.3 创建 systemd 服务
```bash
sudo tee /etc/systemd/system/mediamtx.service > /dev/null <<EOF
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
EOF
```

### 5.4 启动服务
```bash
sudo systemctl daemon-reload
sudo systemctl start mediamtx
sudo systemctl enable mediamtx
sudo systemctl status mediamtx
```

---

## 6️⃣ 配置文件设置

### 6.1 修改后端配置
```bash
cd /opt/dj_dock2/DJ_Dock2
vim config.json
```

**重要配置项**:
```json
{
  "PORT": 8080,
  "DEBUG": false,
  "database": {
    "host": "localhost",
    "port": 5432,
    "database": "task_db",
    "user": "postgres",
    "password": "your_password"
  },
  "ALIYUN_ACCESS_KEY_ID": "your_key",
  "ALIYUN_ACCESS_KEY_SECRET": "your_secret",
  "ALIYUN_ENDPOINT": "oss-cn-beijing.aliyuncs.com",
  "ALIYUN_BUCKET_NAME": "your_bucket"
}
```

---

## 7️⃣ 防火墙配置

```bash
# 安装 UFW
sudo apt install -y ufw

# 允许必要端口
sudo ufw allow 22/tcp      # SSH
sudo ufw allow 8080/tcp    # 后端服务
sudo ufw allow 8888/tcp    # 前端服务（如果需要）
sudo ufw allow 8554/tcp    # RTSP
sudo ufw allow 8889/tcp    # WebRTC
sudo ufw allow 5432/tcp    # PostgreSQL（仅内网访问建议不开放）

# 启用防火墙
sudo ufw enable
sudo ufw status
```

---

## 8️⃣ 创建启动脚本

### 8.1 后端启动脚本
```bash
cat > /opt/dj_dock2/DJ_Dock2/start.sh <<'EOF'
#!/bin/bash
cd /opt/dj_dock2/DJ_Dock2
source venv/bin/activate
python3 app.py
EOF

chmod +x /opt/dj_dock2/DJ_Dock2/start.sh
```

### 8.2 前端启动脚本
```bash
cat > /opt/dj_dock2/dida_map/start.sh <<'EOF'
#!/bin/bash
cd /opt/dj_dock2/dida_map
source venv/bin/activate
python3 server.py
EOF

chmod +x /opt/dj_dock2/dida_map/start.sh
```

---

## 9️⃣ 创建 systemd 服务（推荐）

### 9.1 后端服务
```bash
sudo tee /etc/systemd/system/dj-dock2-backend.service > /dev/null <<EOF
[Unit]
Description=DJ Dock2 Backend Service
After=network.target postgresql.service

[Service]
Type=simple
User=$USER
WorkingDirectory=/opt/dj_dock2/DJ_Dock2
ExecStart=/opt/dj_dock2/DJ_Dock2/venv/bin/python3 app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

### 9.2 前端服务
```bash
sudo tee /etc/systemd/system/dj-dock2-frontend.service > /dev/null <<EOF
[Unit]
Description=DJ Dock2 Frontend Service
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=/opt/dj_dock2/dida_map
ExecStart=/opt/dj_dock2/dida_map/venv/bin/python3 server.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
```

### 9.3 启动服务
```bash
sudo systemctl daemon-reload
sudo systemctl start dj-dock2-backend
sudo systemctl start dj-dock2-frontend
sudo systemctl enable dj-dock2-backend
sudo systemctl enable dj-dock2-frontend

# 查看状态
sudo systemctl status dj-dock2-backend
sudo systemctl status dj-dock2-frontend
```

---

## 🔟 验证安装

### 10.1 检查 Python 环境
```bash
python3 --version
pip3 --version
```

### 10.2 检查 PostgreSQL
```bash
sudo systemctl status postgresql
sudo -u postgres psql -c "SELECT version();"
sudo -u postgres psql -d task_db -c "SELECT PostGIS_version();"
```

### 10.3 检查 GDAL
```bash
gdalinfo --version
python3 -c "from osgeo import gdal; print(gdal.__version__)"
```

### 10.4 检查服务
```bash
sudo systemctl status dj-dock2-backend
sudo systemctl status dj-dock2-frontend
sudo systemctl status mediamtx
```

### 10.5 测试后端 API
```bash
curl http://localhost:8080/api/health
```

---

## 📝 常见问题

### Q1: GDAL 版本不匹配
```bash
# 检查系统 GDAL 版本
gdalinfo --version

# 安装对应版本
pip install GDAL==$(gdal-config --version)
```

### Q2: PostgreSQL 连接失败
```bash
# 检查服务
sudo systemctl status postgresql

# 查看日志
sudo tail -f /var/log/postgresql/postgresql-14-main.log

# 测试连接
psql -h localhost -U postgres -d task_db
```

### Q3: 端口被占用
```bash
# 查看端口占用
sudo netstat -tulpn | grep :8080

# 杀死进程
sudo kill -9 <PID>
```

### Q4: 权限问题
```bash
# 确保目录权限正确
sudo chown -R $USER:$USER /opt/dj_dock2
chmod -R 755 /opt/dj_dock2
```

---

## 📚 相关文档

- [PostgreSQL 设置指南](./POSTGRESQL_SETUP.md)
- [部署指南](./DEPLOYMENT_GUIDE.md)
- [数据库表结构](./create_tables.sql)

---

## ✅ 安装完成检查清单

- [ ] 系统依赖全部安装
- [ ] PostgreSQL 运行正常
- [ ] PostGIS 扩展已启用
- [ ] 数据库表已创建
- [ ] Python 虚拟环境已创建
- [ ] 后端依赖已安装
- [ ] 前端依赖已安装
- [ ] 配置文件已修改
- [ ] 防火墙已配置
- [ ] systemd 服务已创建
- [ ] 服务运行正常
- [ ] API 测试通过

---

**祝部署顺利！** 🚀