# MediaMTX 端口配置说明

## 📊 端口分配

### 前端服务
| 服务 | 端口 | 说明 |
|------|------|------|
| **Tornado前端服务器** | 8888 | 前端网页服务 |

### MediaMTX服务
| 服务 | 端口 | 说明 |
|------|------|------|
| **RTSP** | 8554 | RTSP流媒体服务 |
| **WebRTC HTTP** | 8889 | WebRTC的HTTP信令服务 |
| **WebRTC UDP** | 8189 | WebRTC的UDP数据传输 |
| **RTMP** | 1935 | RTMP服务 |
| **SRT** | 8890 | SRT服务 |
| **HLS** | 8887 | HLS服务（已禁用） |

## 🔴 常见问题

### Q1: 提示"MediaMTX占用8888端口"
**错误理解！** MediaMTX不会占用8888端口。

8888端口是**前端Tornado服务器**占用的，不是MediaMTX。

MediaMTX占用的端口是：
- 8889 (WebRTC HTTP)
- 8554 (RTSP)
- 8189 (WebRTC UDP)

### Q2: 启动失败 "[Errno 8] Exec format error"
**原因：** mediamtx二进制文件是Mac版本的，不能在Linux上运行。

**解决方法：**
```bash
cd /opt/dida_map
chmod +x 修复MediaMTX.sh
./修复MediaMTX.sh
```

或手动下载：
```bash
cd /opt/dida_map
chmod +x 下载MediaMTX-Linux.sh
./下载MediaMTX-Linux.sh
```

### Q3: 如何检查MediaMTX版本
```bash
cd /opt/dida_map
file mediamtx
```

**Mac版本显示：**
```
mediamtx: Mach-O 64-bit executable x86_64
```

**Linux版本显示：**
```
mediamtx: ELF 64-bit LSB executable, x86-64
```

### Q4: 端口被占用怎么办
```bash
# 查看端口占用
sudo netstat -tulpn | grep -E ':(8888|8889|8554)'

# 杀死占用进程
sudo kill -9 <PID>

# 或使用脚本自动清理
python3 frontend_server.py  # 会自动清理端口
```

## 🎯 正确的启动流程

### 1. 确保MediaMTX是Linux版本
```bash
cd /opt/dida_map
file mediamtx
```

如果不是Linux版本，运行：
```bash
./修复MediaMTX.sh
```

### 2. 启动前端服务
```bash
# 方式1：直接运行
python3 frontend_server.py

# 方式2：使用systemd
sudo systemctl start dj-dock2-frontend
```

### 3. 验证服务
```bash
# 检查端口
sudo netstat -tulpn | grep -E ':(8888|8889|8554)'

# 应该看到：
# tcp  0.0.0.0:8888  LISTEN  python3      # 前端服务器
# tcp  0.0.0.0:8889  LISTEN  mediamtx     # WebRTC HTTP
# tcp  0.0.0.0:8554  LISTEN  mediamtx     # RTSP
# udp  0.0.0.0:8189  LISTEN  mediamtx     # WebRTC UDP
```

### 4. 访问前端
```
http://服务器IP:8888
```

## 📝 服务架构

```
┌─────────────────────────────────────────┐
│         用户浏览器 (8888)               │
└─────────────────┬───────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────┐
│    Tornado前端服务器 (8888)             │
│    - 提供网页                           │
│    - 代理后端API                        │
└─────────────────┬───────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────┐
│    MediaMTX (8889/8554/8189)            │
│    - WebRTC信令 (8889)                  │
│    - RTSP流 (8554)                      │
│    - WebRTC数据 (8189)                  │
└─────────────────┬───────────────────────┘
                  │
                  ▼
┌─────────────────────────────────────────┐
│    FFmpeg推流                           │
│    - 从无人机拉取RTSP流                 │
│    - 推送到MediaMTX                     │
└─────────────────────────────────────────┘
```

## 🔧 配置文件

### mediamtx.yml
```yaml
# WebRTC配置
webrtc: yes
webrtcAddress: :8889        # WebRTC HTTP端口
webrtcLocalUDPAddress: :8189  # WebRTC UDP端口

# RTSP配置
rtsp: yes
rtspAddress: :8554          # RTSP端口

# HLS配置（已禁用）
hls: no
```

### frontend_server.py
```python
# 前端服务器端口
app.listen(8888)

# MediaMTX路径
MEDIAMTX_PATH = Path(__file__).parent / "mediamtx"
MEDIAMTX_CONFIG = Path(__file__).parent / "mediamtx.yml"
```

## ✅ 完整检查清单

- [ ] MediaMTX是Linux版本（运行 `file mediamtx`）
- [ ] MediaMTX有执行权限（运行 `chmod +x mediamtx`）
- [ ] 端口8888未被占用
- [ ] 端口8889未被占用
- [ ] 端口8554未被占用
- [ ] 前端服务正常启动
- [ ] 可以访问 http://localhost:8888
- [ ] WebRTC播放器显示在页面左下角

## 🆘 快速修复命令

```bash
# 进入前端目录
cd /opt/dida_map

# 修复MediaMTX
chmod +x 修复MediaMTX.sh
./修复MediaMTX.sh

# 重启前端服务
sudo systemctl restart dj-dock2-frontend

# 查看日志
sudo journalctl -u dj-dock2-frontend -f
```
