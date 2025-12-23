# DJ_Dock2 无人机航线规划系统

## 📦 Linux部署（U盘拷贝方式）

### 快速部署
```bash
# 1. U盘拷贝整个DJ_Dock2目录到Linux服务器
# 2. 进入项目目录
cd /path/to/DJ_Dock2

# 3. 运行一键部署脚本
chmod +x deploy_linux.sh
./deploy_linux.sh
```

### 服务管理
```bash
# 启动服务
sudo systemctl start dj-dock2

# 停止服务
sudo systemctl stop dj-dock2

# 重启服务
sudo systemctl restart dj-dock2

# 查看状态
sudo systemctl status dj-dock2

# 查看日志
sudo journalctl -u dj-dock2 -f
```

### 访问地址
- 后端API: `http://localhost:8080`
- 配置API: `http://localhost:8080/api/config`
- 设备状态: `http://localhost:8080/api/device/state`

### 配置文件
- 主配置: `config.json`
- 数据库配置在 `config.json` 的 `database` 字段中

### 系统要求
- Ubuntu 20.04/22.04
- Python 3.10+
- PostgreSQL 14 + PostGIS
- 至少4GB内存

### ⚠️ 重要：依赖安装顺序

**依赖必须按严格顺序安装，否则会出现版本冲突！**

正确顺序：
1. setuptools, wheel, Cython（构建工具）
2. numpy（必须最先，其他库依赖它）
3. GDAL（地理空间基础）
4. shapely, pyproj（地理空间处理）
5. Rtree, fiona（高级地理库）
6. geopandas（地理数据框架）
7. opencv, pandas, sklearn（科学计算库）
8. 其他业务库

**部署脚本已自动处理顺序，请使用 `deploy_linux.sh` 部署！**

### 文件说明
- `app.py` - 主程序入口
- `config.py` - 配置管理类
- `config.json` - 配置文件
- `requirements_linux.txt` - Linux依赖（无冲突版本）
- `deploy_linux.sh` - 一键部署脚本
- `install_ubuntu_dependencies.sh` - 系统依赖安装脚本

### 目录结构
```
DJ_Dock2/
├── handlers/          # API处理器
├── services/          # 业务服务
├── task_module/       # 任务模块
├── static/            # 静态文件
├── templates/         # HTML模板
├── docs/              # 文档和SQL脚本
├── data/              # 数据文件
├── logs/              # 日志文件
├── temp/              # 临时文件
├── uploaded_photos/   # 上传的照片
└── uploaded_metadata/ # 照片元数据
```

### 常见问题

**Q: 服务启动失败？**
```bash
# 查看详细日志
sudo journalctl -u dj-dock2 -n 100

# 手动启动测试
source venv/bin/activate
python3 app.py
```

**Q: 数据库连接失败？**
```bash
# 检查PostgreSQL状态
sudo systemctl status postgresql

# 测试连接
psql -h localhost -U postgres -d task_db
```

**Q: 端口被占用？**
```bash
# 查看端口占用
sudo netstat -tulpn | grep :8080

# 修改config.json中的PORT配置
```

---

**版本**: 1.0  
**更新日期**: 2024-12-18
