# DJ_Dock2 前端服务

## 📦 Linux部署

### 快速部署
```bash
# 1. 进入前端目录
cd /path/to/dida_map

# 2. 运行部署脚本
chmod +x deploy_frontend.sh
./deploy_frontend.sh
```

### 服务管理
```bash
# 启动服务
sudo systemctl start dj-dock2-frontend

# 停止服务
sudo systemctl stop dj-dock2-frontend

# 重启服务
sudo systemctl restart dj-dock2-frontend

# 查看状态
sudo systemctl status dj-dock2-frontend

# 查看日志
sudo journalctl -u dj-dock2-frontend -f
```

### 访问地址
- 前端页面: `http://localhost:8888`

### 依赖
- Python 3.10+
- tornado>=6.0
- psutil>=5.8.0

### 文件说明
- `frontend_server.py` - 前端服务器
- `index.html` - 主页面
- `requirements.txt` - Python依赖
- `deploy_frontend.sh` - 部署脚本

### MediaMTX流媒体服务器（可选）

如需直播功能，需要安装MediaMTX：

```bash
# 安装MediaMTX
chmod +x install_mediamtx.sh
./install_mediamtx.sh

# 启动MediaMTX
./start_webrtc.sh
```

---

**版本**: 1.0  
**更新日期**: 2024-12-18
