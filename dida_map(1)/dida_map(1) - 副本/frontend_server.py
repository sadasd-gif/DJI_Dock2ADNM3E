import os
import subprocess
import threading
import signal
import sys
import time
from pathlib import Path
import tornado.web
import tornado.ioloop
import tornado.httpclient
import tornado.httpserver
import mimetypes
import psutil

# 设置UTF-8编码
mimetypes.add_type('text/javascript; charset=utf-8', '.js')
mimetypes.add_type('text/css; charset=utf-8', '.css')
mimetypes.add_type('text/html; charset=utf-8', '.html')

# WebRTC配置 - 从DJ_Dock2的config.json读取
try:
    import sys
    import json
    config_path = Path(__file__).parent.parent.parent / "DJ_Dock2" / "config.json"
    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
            TARGET_IP = config_data.get('TARGET_HOST_IP', '192.168.31.214')
            RTSP_PORT = config_data.get('RTSP_SERVER_PORT', 8554)
            RTSP_URL = f"rtsp://djiuser:123456@{TARGET_IP}:{RTSP_PORT}/streaming/live/1"
            print(f"✅ 从配置文件加载RTSP URL: {RTSP_URL}")
    else:
        RTSP_URL = "rtsp://djiuser:123456@192.168.31.214:8554/streaming/live/1"
        print(f"⚠️ 配置文件不存在,使用默认RTSP URL: {RTSP_URL}")
except Exception as e:
    RTSP_URL = "rtsp://djiuser:123456@192.168.31.214:8554/streaming/live/1"
    print(f"⚠️ 加载配置失败,使用默认RTSP URL: {RTSP_URL}, 错误: {e}")
MEDIAMTX_PATH = Path(__file__).parent / "mediamtx"
MEDIAMTX_CONFIG = Path(__file__).parent / "mediamtx.yml"

# 进程管理
mediamtx_process = None
ffmpeg_process = None

class MainHandler(tornado.web.RequestHandler):
    def get(self):
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.render('index.html')

class TestHandler(tornado.web.RequestHandler):
    def get(self):
        self.set_header("Content-Type", "text/html; charset=utf-8")
        self.render('test_index.html')

class BackendProxyHandler(tornado.web.RequestHandler):
    async def get(self, path):
        # 后端服务器的基础URL
        backend_url = f"http://localhost:8080/static/results/{path}"
        
        # 创建HTTP客户端
        http_client = tornado.httpclient.AsyncHTTPClient()
        
        try:
            # 发送请求到后端服务器
            response = await http_client.fetch(backend_url)
            
            # 设置相同的Content-Type
            content_type = response.headers.get("Content-Type", "application/octet-stream")
            self.set_header("Content-Type", content_type)
            
            # 如果是文件下载，设置Content-Disposition
            if "Content-Disposition" in response.headers:
                self.set_header("Content-Disposition", response.headers["Content-Disposition"])
            
            # 写入响应体
            self.write(response.body)
        
        except tornado.httpclient.HTTPError as e:
            self.set_status(e.code)
            self.write(f"后端请求错误: {str(e)}")
        except Exception as e:
            self.set_status(500)
            self.write(f"服务器错误: {str(e)}")

def kill_process_on_port(port):
    """杀死占用指定端口的进程"""
    try:
        for proc in psutil.process_iter(['pid', 'name', 'connections']):
            try:
                connections = proc.connections()
                for conn in connections:
                    if conn.laddr.port == port:
                        print(f'🔍 发现进程 {proc.name()} (PID: {proc.pid}) 占用端口 {port}')
                        print(f'🛑 正在停止进程...')
                        proc.terminate()
                        try:
                            proc.wait(timeout=3)
                            print(f'✅ 进程已停止')
                        except psutil.TimeoutExpired:
                            proc.kill()
                            print(f'✅ 进程已强制停止')
                        return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return False
    except Exception as e:
        print(f'⚠️  检查端口时出错: {e}')
        return False

def check_and_clean_ports():
    """检查并清理WebRTC相关端口"""
    print('🔍 检查端口占用情况...')
    
    ports_to_check = [
        (8889, 'WebRTC'),
        (8554, 'RTSP')
    ]
    
    cleaned = False
    for port, name in ports_to_check:
        if kill_process_on_port(port):
            cleaned = True
            time.sleep(1)  # 等待端口释放
    
    if cleaned:
        print('✅ 端口清理完成')
        time.sleep(2)  # 额外等待确保端口完全释放
    else:
        print('✅ 端口检查完成，无冲突')
    
    return True

def check_mediamtx():
    """检查MediaMTX是否存在"""
    if MEDIAMTX_PATH.exists():
        print('✅ MediaMTX已安装')
        return True
    else:
        print('❌ 未找到MediaMTX')
        print('⚠️  WebRTC直播功能将不可用')
        print(f'请确保MediaMTX在: {MEDIAMTX_PATH}')
        return False

def check_ffmpeg():
    """检查FFmpeg是否安装"""
    try:
        result = subprocess.run(['ffmpeg', '-version'], 
                              capture_output=True, 
                              text=True, 
                              timeout=5)
        if result.returncode == 0:
            print('✅ FFmpeg已安装')
            return True
    except FileNotFoundError:
        print('❌ 未找到FFmpeg')
        print('⚠️  推流功能将不可用')
        print('请安装FFmpeg:')
        print('  macOS: brew install ffmpeg')
        print('  Ubuntu: sudo apt-get install ffmpeg')
        return False
    except Exception as e:
        print(f'❌ 检查FFmpeg失败: {e}')
        return False

def start_mediamtx():
    """启动MediaMTX服务器"""
    global mediamtx_process
    
    if not check_mediamtx():
        print('⚠️  跳过MediaMTX启动')
        return False
    
    print('🎬 启动MediaMTX服务器')
    
    try:
        # 启动MediaMTX
        mediamtx_process = subprocess.Popen(
            [str(MEDIAMTX_PATH), str(MEDIAMTX_CONFIG)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(MEDIAMTX_PATH.parent)
        )
        
        # 等待MediaMTX启动
        time.sleep(2)
        
        # 检查进程是否还在运行
        if mediamtx_process.poll() is None:
            print('✅ MediaMTX服务器已启动')
            print('📺 WebRTC端口: 8889')
            print('📡 RTSP端口: 8554')
            return True
        else:
            print('❌ MediaMTX启动失败')
            return False
            
    except Exception as e:
        print(f'❌ 启动MediaMTX失败: {e}')
        return False

def start_rtsp_push():
    """启动RTSP推流到MediaMTX"""
    global ffmpeg_process
    
    if not check_ffmpeg():
        print('⚠️  跳过推流服务启动')
        return False
    
    print('🎬 启动RTSP推流服务')
    print(f'📡 源: {RTSP_URL}')
    print(f'📺 目标: rtsp://localhost:8554/drone')
    
    # FFmpeg推流命令
    cmd = [
        'ffmpeg',
        '-rtsp_transport', 'tcp',
        '-i', RTSP_URL,
        '-c', 'copy',  # 直接复制流，不重新编码
        '-f', 'rtsp',
        'rtsp://localhost:8554/drone'
    ]
    
    try:
        # 启动FFmpeg推流进程
        ffmpeg_process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        
        # 等待推流建立
        time.sleep(2)
        
        # 检查进程是否还在运行
        if ffmpeg_process.poll() is None:
            print('✅ RTSP推流服务已启动')
            print('📺 WebRTC播放地址: http://localhost:8889/drone/')
            return True
        else:
            print('❌ 推流启动失败')
            return False
            
    except Exception as e:
        print(f'❌ 启动推流服务失败: {e}')
        return False

def start_webrtc_services():
    """在后台线程启动WebRTC相关服务"""
    print('\n' + '=' * 60)
    print('🚀 启动WebRTC直播服务')
    print('=' * 60)
    
    # 0. 检查并清理端口
    if not check_and_clean_ports():
        print('⚠️  端口清理失败')
        return
    
    # 1. 启动MediaMTX
    if not start_mediamtx():
        print('⚠️  WebRTC服务启动失败，直播功能将不可用')
        return
    
    # 2. 启动推流
    if not start_rtsp_push():
        print('⚠️  推流服务启动失败，直播功能将不可用')
        stop_mediamtx()
        return
    
    print('=' * 60)
    print('✅ WebRTC直播服务已完全启动')
    print('💡 播放器会自动显示在页面左下角')
    print('💡 关闭此窗口将自动停止所有服务')
    print('=' * 60 + '\n')

def stop_mediamtx():
    """停止MediaMTX服务"""
    global mediamtx_process
    if mediamtx_process:
        print('🛑 正在停止MediaMTX...')
        mediamtx_process.terminate()
        try:
            mediamtx_process.wait(timeout=5)
            print('✅ MediaMTX已停止')
        except subprocess.TimeoutExpired:
            mediamtx_process.kill()
            print('✅ MediaMTX已强制停止')

def stop_rtsp_push():
    """停止RTSP推流服务"""
    global ffmpeg_process
    if ffmpeg_process:
        print('🛑 正在停止推流服务...')
        ffmpeg_process.terminate()
        try:
            ffmpeg_process.wait(timeout=5)
            print('✅ 推流服务已停止')
        except subprocess.TimeoutExpired:
            ffmpeg_process.kill()
            print('✅ 推流服务已强制停止')

def stop_all_services():
    """停止所有服务"""
    print('\n🛑 正在停止所有服务...')
    stop_rtsp_push()
    stop_mediamtx()
    print('✅ 所有服务已停止')

def signal_handler(sig, frame):
    """处理Ctrl+C信号"""
    stop_all_services()
    tornado.ioloop.IOLoop.current().stop()
    sys.exit(0)

def make_app():
    return tornado.web.Application([
        (r'/', MainHandler),
        (r'/test', TestHandler),
        # 前端自己的静态文件
        (r'/static/(.*)', tornado.web.StaticFileHandler, {'path': os.path.join(os.path.dirname(__file__), 'static')}),
        # 代理后端静态资源的路由
        (r'/backend_static/results/(.*)', BackendProxyHandler),
    ], 
    template_path=os.path.dirname(__file__),
    static_path=os.path.join(os.path.dirname(__file__), 'static'),
    debug=True)

if __name__ == "__main__":
    print('=' * 60)
    print('🚀 启动前端服务器（集成WebRTC直播）')
    print('=' * 60)
    
    # 注册信号处理
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # 在后台线程启动WebRTC服务
    webrtc_thread = threading.Thread(target=start_webrtc_services, daemon=True)
    webrtc_thread.start()
    
    # 等待WebRTC服务启动
    time.sleep(3)
    
    # 启动Tornado服务器
    app = make_app()
    app.listen(8888)
    
    print('-' * 60)
    print('✅ 前端服务器运行在 http://localhost:8888')
    print('✅ 测试页面运行在 http://localhost:8888/test')
    print('✅ 后端静态资源代理: http://localhost:8888/backend_static/results/')
    print('📺 WebRTC直播播放器会自动显示在页面左下角')
    print('-' * 60)
    print('⏹️  按 Ctrl+C 停止所有服务')
    print('=' * 60)
    
    tornado.ioloop.IOLoop.current().start()