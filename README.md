# 无人机航线规划系统

## 🚀 快速开始

### Windows
```batch
# 双击运行
start_windows.bat
```

### Linux/macOS
```bash
# 运行启动脚本
./start_linux_mac.sh
```

### 手动启动
```bash
# 后端 (8080端口)
cd DJ_Dock2
source venv/bin/activate  # Linux/macOS
# 或 venv\Scripts\activate  # Windows
python app.py

# 前端 (8888端口) - 新终端
cd "dida_map(1)/dida_map(1) - 副本"
python frontend_server.py
```

## 📱 访问地址

- **前端界面**: http://localhost:8888
- **后端API**: http://localhost:8080
- **WebRTC直播**: http://localhost:8889/drone/

## 📚 完整文档

详细的部署和配置文档请查看：

- **[完整部署指南](DJ_Dock2/DEPLOYMENT_COMPLETE.md)** - Windows/Linux/macOS三平台详细部署步骤
- **[数据库配置](DJ_Dock2/docs/POSTGRESQL_SETUP.md)** - PostgreSQL数据库配置
- **[部署指南](DJ_Dock2/docs/DEPLOYMENT_GUIDE.md)** - 生产环境部署

## 🔧 核心功能

### 1. 航线规划
- SHP文件上传和解析
- 自动航线生成
- KMZ文件导出
- 二维码生成

### 2. 图斑任务管理
- 图斑数据查询
- 任务状态跟踪
- 数据库同步
- 批量处理

### 3. 实时监控
- WebRTC视频直播
- 无人机数据实时显示
- GNSS位置追踪
- 设备状态监控

### 4. 数据处理
- ODM图像处理
- AI变化分析
- 成果数据上传
- 举证材料管理

## ⚙️ 系统要求

### 最低配置
- **CPU**: 4核心
- **内存**: 8GB RAM
- **磁盘**: 20GB可用空间
- **操作系统**: Windows 10/11, Ubuntu 20.04+, macOS 11+

### 推荐配置
- **CPU**: 8核心
- **内存**: 16GB RAM
- **磁盘**: 50GB SSD
- **GPU**: 支持CUDA（用于AI分析）

## 📦 依赖安装

### 系统依赖

**Windows:**
```powershell
# 安装Python 3.10+
# 安装GDAL (使用OSGeo4W或预编译wheel)
# 安装FFmpeg
choco install ffmpeg
# 安装PostgreSQL
choco install postgresql
```

**Linux (Ubuntu):**
```bash
sudo apt update
sudo apt install -y python3.10 python3-pip gdal-bin libgdal-dev ffmpeg postgresql
```

**macOS:**
```bash
brew install python@3.10 gdal ffmpeg postgresql@14
```

### Python依赖

```bash
# 后端
cd DJ_Dock2
pip install -r requirements.txt

# 前端
cd "dida_map(1)/dida_map(1) - 副本"
pip install -r requirements.txt
```

## 🗄️ 数据库配置

### 1. 创建数据库
```sql
CREATE DATABASE task_db;
```

### 2. 创建表结构
```bash
psql -U postgres -d task_db -f DJ_Dock2/docs/create_tables.sql
```

### 3. 配置连接
编辑 `DJ_Dock2/config.json`:
```json
{
  "database": {
    "host": "localhost",
    "port": 5432,
    "database": "task_db",
    "user": "postgres",
    "password": "your-password"
  },
  "ENABLE_DB_SYNC": true
}
```

## 📡 直播流配置

### 1. 无人机RTSP源
```
rtsp://djiuser:123456@192.168.31.214:8554/streaming/live/1
```

### 2. MediaMTX配置
前端服务器会自动启动MediaMTX和FFmpeg推流服务。

### 3. 访问直播
```
http://localhost:8889/drone/
```

## 🔍 故障排查

### 端口被占用
```bash
# 查看端口占用
netstat -ano | findstr "8080"  # Windows
lsof -i :8080                   # Linux/macOS

# 停止占用进程
taskkill /PID <PID> /F          # Windows
kill -9 <PID>                   # Linux/macOS
```

### GDAL导入失败
```bash
# 设置环境变量
export GDAL_DATA=/usr/share/gdal
export PROJ_LIB=/usr/share/proj
```

### 数据库连接失败
```bash
# 检查PostgreSQL服务
systemctl status postgresql      # Linux
brew services list              # macOS
net start postgresql-x64-14     # Windows
```

### WebRTC无法播放
```bash
# 检查MediaMTX和FFmpeg进程
ps aux | grep mediamtx
ps aux | grep ffmpeg

# 检查端口
netstat -an | grep 8889
netstat -an | grep 8554
```

## 📝 配置文件说明

### config.json
```json
{
  "PORT": 8080,                    // 后端端口
  "DEBUG": true,                   // 调试模式
  "PROJECT_UUID": "...",           // DJI项目UUID
  "DJI_API_USER_TOKEN": "...",     // DJI API Token
  "ENABLE_OSS_UPLOAD": true,       // 启用OSS上传
  "ENABLE_DB_SYNC": true,          // 启用数据库同步
  "SYNC_ON_STARTUP": true,         // 启动时同步
  "SYNC_INTERVAL_HOURS": 1         // 同步间隔(小时)
}
```

## 🛠️ 开发工具

### 虚拟环境
```bash
# 创建虚拟环境
python -m venv venv

# 激活虚拟环境
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

# 退出虚拟环境
deactivate
```

### 日志查看
```bash
# 后端日志
tail -f DJ_Dock2/logs/app.log

# 系统服务日志 (Linux)
journalctl -u drone-backend -f
```

## 📞 技术支持

如遇问题，请查看：
1. [完整部署指南](DJ_Dock2/DEPLOYMENT_COMPLETE.md)
2. [故障排查章节](#故障排查)
3. 日志文件: `DJ_Dock2/logs/app.log`

## 📄 许可证

本项目仅供内部使用。

## 🔄 更新日志

### v1.0.0 (2024)
- ✅ 完整的航线规划功能
- ✅ 图斑任务管理
- ✅ WebRTC实时直播
- ✅ 数据库同步
- ✅ 跨平台支持 (Windows/Linux/macOS)