#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
无人机照片上传服务器
接收来自DJI无人机的照片和元数据，并保存到本地目录
"""

from flask import Flask, request, jsonify
import os
import json
from datetime import datetime
from werkzeug.utils import secure_filename
import logging
import socket
import sys

# 创建Flask应用
app = Flask(__name__)

# 配置
UPLOAD_FOLDER = './uploaded_photos'  # 照片保存目录
METADATA_FOLDER = './uploaded_metadata'  # 元数据保存目录
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'json'}
MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 最大上传50MB

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['METADATA_FOLDER'] = METADATA_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建必要的目录
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(METADATA_FOLDER, exist_ok=True)


def get_local_ip():
    """获取本地局域网IP地址"""
    try:
        # 创建一个UDP套接字连接外部服务器
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        # 这里连接一个公共DNS服务器，不会真正发送数据
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        try:
            # 备用方法：获取主机名对应的IP
            hostname = socket.gethostname()
            ip = socket.gethostbyname(hostname)
            if ip.startswith('127.'):
                # 如果是回环地址，尝试获取真实IP
                ips = socket.getaddrinfo(hostname, None, socket.AF_INET)
                for ip_info in ips:
                    ip = ip_info[4][0]
                    if not ip.startswith('127.'):
                        return ip
            return ip
        except Exception as e:
            logger.warning(f"无法获取局域网IP: {e}")
            return "127.0.0.1"


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def generate_filename(original_filename):
    """生成带时间戳的文件名"""
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else 'jpg'
    return f"drone_photo_{timestamp}.{ext}"


@app.route('/')
def index():
    """首页 - 显示服务器状态"""
    return jsonify({
        'status': 'running',
        'service': 'DJI Drone Photo Upload Server',
        'version': '1.0',
        'upload_endpoint': '/upload',
        'photo_count': len([f for f in os.listdir(UPLOAD_FOLDER) if f.endswith(('.jpg', '.jpeg', '.png'))]),
        'local_ip': get_local_ip()
    })


@app.route('/upload', methods=['POST'])
def upload_file():
    """
    处理照片上传请求
    接收multipart/form-data格式的数据，包含：
    - photo: 照片文件
    - metadata: 元数据JSON文件
    - timestamp: 时间戳（可选）
    - device: 设备标识（可选）
    """
    try:
        logger.info("收到上传请求")

        # 检查是否有文件
        if 'photo' not in request.files:
            logger.warning("请求中没有photo字段")
            return jsonify({
                'success': False,
                'error': 'No photo file provided'
            }), 400

        photo_file = request.files['photo']

        # 检查文件名
        if photo_file.filename == '':
            logger.warning("照片文件名为空")
            return jsonify({
                'success': False,
                'error': 'Empty filename'
            }), 400

        # 保存照片
        if photo_file and allowed_file(photo_file.filename):
            # 生成安全的文件名
            original_filename = secure_filename(photo_file.filename)
            new_filename = generate_filename(original_filename)
            photo_path = os.path.join(app.config['UPLOAD_FOLDER'], new_filename)

            # 保存照片文件
            photo_file.save(photo_path)
            photo_size = os.path.getsize(photo_path)
            logger.info(f"照片已保存: {photo_path} ({photo_size} bytes)")

            # 处理元数据
            metadata_saved = False
            metadata_path = None

            if 'metadata' in request.files:
                metadata_file = request.files['metadata']
                if metadata_file and metadata_file.filename != '':
                    # 保存元数据文件
                    metadata_filename = new_filename.rsplit('.', 1)[0] + '_metadata.json'
                    metadata_path = os.path.join(app.config['METADATA_FOLDER'], metadata_filename)
                    metadata_file.save(metadata_path)
                    metadata_saved = True
                    logger.info(f"元数据已保存: {metadata_path}")

                    # 读取并打印元数据内容
                    try:
                        with open(metadata_path, 'r', encoding='utf-8') as f:
                            metadata_content = json.load(f)
                            logger.info(f"元数据内容: {json.dumps(metadata_content, indent=2, ensure_ascii=False)}")
                    except Exception as e:
                        logger.warning(f"读取元数据失败: {e}")

            # 获取额外的表单字段
            timestamp = request.form.get('timestamp', '')
            device = request.form.get('device', 'Unknown')

            # 构建响应
            response_data = {
                'success': True,
                'message': 'Photo uploaded successfully',
                'photo': {
                    'original_filename': original_filename,
                    'saved_filename': new_filename,
                    'path': photo_path,
                    'size': photo_size
                },
                'metadata': {
                    'saved': metadata_saved,
                    'path': metadata_path if metadata_saved else None
                },
                'timestamp': timestamp,
                'device': device,
                'server_time': datetime.now().isoformat()
            }

            logger.info(f"上传成功: {new_filename}")
            return jsonify(response_data), 200

        else:
            logger.warning(f"不允许的文件类型: {photo_file.filename}")
            return jsonify({
                'success': False,
                'error': 'File type not allowed'
            }), 400

    except Exception as e:
        logger.error(f"上传处理异常: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': f'Server error: {str(e)}'
        }), 500


@app.route('/list', methods=['GET'])
def list_photos():
    """列出所有已上传的照片"""
    try:
        photos = []
        for filename in os.listdir(UPLOAD_FOLDER):
            if filename.endswith(('.jpg', '.jpeg', '.png')):
                filepath = os.path.join(UPLOAD_FOLDER, filename)
                file_stat = os.stat(filepath)

                # 查找对应的元数据文件
                metadata_filename = filename.rsplit('.', 1)[0] + '_metadata.json'
                metadata_path = os.path.join(METADATA_FOLDER, metadata_filename)
                has_metadata = os.path.exists(metadata_path)

                photos.append({
                    'filename': filename,
                    'size': file_stat.st_size,
                    'created': datetime.fromtimestamp(file_stat.st_ctime).isoformat(),
                    'modified': datetime.fromtimestamp(file_stat.st_mtime).isoformat(),
                    'has_metadata': has_metadata
                })

        # 按创建时间排序
        photos.sort(key=lambda x: x['created'], reverse=True)

        return jsonify({
            'success': True,
            'count': len(photos),
            'photos': photos
        }), 200

    except Exception as e:
        logger.error(f"列表查询异常: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/stats', methods=['GET'])
def get_stats():
    """获取服务器统计信息"""
    try:
        photo_files = [f for f in os.listdir(UPLOAD_FOLDER) if f.endswith(('.jpg', '.jpeg', '.png'))]
        metadata_files = [f for f in os.listdir(METADATA_FOLDER) if f.endswith('.json')]

        total_photo_size = sum(
            os.path.getsize(os.path.join(UPLOAD_FOLDER, f))
            for f in photo_files
        )

        return jsonify({
            'success': True,
            'stats': {
                'photo_count': len(photo_files),
                'metadata_count': len(metadata_files),
                'total_photo_size': total_photo_size,
                'total_photo_size_mb': round(total_photo_size / (1024 * 1024), 2),
                'upload_folder': UPLOAD_FOLDER,
                'metadata_folder': METADATA_FOLDER
            }
        }), 200

    except Exception as e:
        logger.error(f"统计查询异常: {str(e)}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/network', methods=['GET'])
def network_info():
    """获取网络信息"""
    local_ip = get_local_ip()
    return jsonify({
        'success': True,
        'network': {
            'local_ip': local_ip,
            'hostname': socket.gethostname(),
            'available_on_lan': f'http://{local_ip}:{port}' if 'port' in globals() else 'Unknown'
        }
    })


if __name__ == '__main__':
    # 获取本地IP
    local_ip = get_local_ip()

    print("=" * 60)
    print("DJI无人机照片上传服务器")
    print("=" * 60)
    print(f"主机名: {socket.gethostname()}")
    print(f"局域网IP: {local_ip}")
    print(f"照片保存目录: {os.path.abspath(UPLOAD_FOLDER)}")
    print(f"元数据保存目录: {os.path.abspath(METADATA_FOLDER)}")
    print("=" * 60)
    print("服务器启动中...")

    # 尝试不同端口
    ports_to_try = [8080, 5000, 8081, 5001, 8000]
    port = None

    for try_port in ports_to_try:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('0.0.0.0', try_port))
            sock.close()
            port = try_port
            print(f"✓ 端口 {try_port} 可用")
            break
        except socket.error as e:
            print(f"✗ 端口 {try_port} 被占用: {e}")
            continue

    if port is None:
        print("错误: 没有找到可用端口!")
        sys.exit(1)

    print("=" * 60)
    print("访问地址:")
    print(f"  本地访问:  http://127.0.0.1:{port}")
    print(f"  局域网访问: http://{local_ip}:{port}")
    print("=" * 60)
    print("接口列表:")
    print(f"  状态页面:  http://{local_ip}:{port}/")
    print(f"  上传接口:  http://{local_ip}:{port}/upload")
    print(f"  照片列表:  http://{local_ip}:{port}/list")
    print(f"  统计信息:  http://{local_ip}:{port}/stats")
    print(f"  网络信息:  http://{local_ip}:{port}/network")
    print("=" * 60)
    print("按 Ctrl+C 停止服务器")
    print("=" * 60)

    # 启动服务器
    try:
        app.run(host='0.0.0.0', port=port, debug=False)
    except KeyboardInterrupt:
        print("\n服务器已停止")
    except Exception as e:
        print(f"启动失败: {e}")
        sys.exit(1)