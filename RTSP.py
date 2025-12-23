import cv2
import time

# ====== RTSP 配置 ======
RTSP_USERNAME = "djiuser"
RTSP_PASSWORD = "123456"
RTSP_IP = "192.168.31.214"   # 遥控器 IP
RTSP_PORT = 8554
RTSP_PATH = "streaming/live/1"

# 拼接 RTSP URL
rtsp_url = f"rtsp://{RTSP_USERNAME}:{RTSP_PASSWORD}@{RTSP_IP}:{RTSP_PORT}/{RTSP_PATH}"

# 打开 RTSP 流
cap = cv2.VideoCapture(rtsp_url)

if not cap.isOpened():
    print("无法打开 RTSP 流，请检查 IP/端口/用户名/密码")
    exit(1)

print("RTSP 流已连接，开始拉流...")

prev_time = time.time()
frame_count = 0

while True:
    ret, frame = cap.read()
    if not ret:
        print("读取帧失败，尝试重连...")
        time.sleep(1)
        cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'H264'))
        continue

    frame_count += 1

    # 显示帧
    cv2.imshow("RTSP Stream", frame)

    # 每秒打印 FPS 和分辨率
    current_time = time.time()
    if current_time - prev_time >= 1.0:
        fps = frame_count / (current_time - prev_time)
        height, width = frame.shape[:2]
        print(f"FPS: {fps:.2f}, 分辨率: {width}x{height}")
        prev_time = current_time
        frame_count = 0

    # 按 'q' 键退出
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
