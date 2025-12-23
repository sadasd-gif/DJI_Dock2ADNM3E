#!/usr/bin/env python3
"""
将RTSP流推送到MediaMTX的RTSP服务器
"""
import subprocess
import sys

# RTSP源配置 - 从DJ_Dock2的config.json读取
try:
    import json
    from pathlib import Path
    config_path = Path(__file__).parent.parent.parent / "DJ_Dock2" / "config.json"
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
            TARGET_IP = config_data.get('TARGET_HOST_IP', '192.168.31.214')
            RTSP_PORT = config_data.get('RTSP_SERVER_PORT', 8554)
            RTSP_SOURCE = f"rtsp://djiuser:123456@{TARGET_IP}:{RTSP_PORT}/streaming/live/1"
            print(f"✅ 从配置文件加载RTSP源: {RTSP_SOURCE}")
    else:
        RTSP_SOURCE = "rtsp://djiuser:123456@192.168.31.214:8554/streaming/live/1"
        print(f"⚠️ 配置文件不存在,使用默认RTSP源: {RTSP_SOURCE}")
except Exception as e:
    RTSP_SOURCE = "rtsp://djiuser:123456@192.168.31.214:8554/streaming/live/1"
    print(f"⚠️ 加载配置失败,使用默认RTSP源: {RTSP_SOURCE}, 错误: {e}")

# MediaMTX RTSP目标
MEDIAMTX_TARGET = "rtsp://localhost:8554/drone"

print("🚀 开始推流到MediaMTX...")
print(f"源: {RTSP_SOURCE}")
print(f"目标: {MEDIAMTX_TARGET}")
print("")

# FFmpeg推流命令
cmd = [
    'ffmpeg',
    '-rtsp_transport', 'tcp',
    '-i', RTSP_SOURCE,
    '-c', 'copy',  # 直接复制，不重新编码
    '-f', 'rtsp',
    MEDIAMTX_TARGET
]

try:
    subprocess.run(cmd, check=True)
except KeyboardInterrupt:
    print("\n⏹️  推流已停止")
    sys.exit(0)
except subprocess.CalledProcessError as e:
    print(f"❌ 推流失败: {e}")
    sys.exit(1)