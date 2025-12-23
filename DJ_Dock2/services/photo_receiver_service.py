#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
照片接收服务
接收来自目标主机的照片上传,进行航点匹配,并通过WebSocket广播
"""

import os
import json
import logging
import threading
from datetime import datetime
from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import socket

logger = logging.getLogger(__name__)


class PhotoReceiverService:
    """照片接收服务"""
    
    def __init__(self, upload_folder='./uploaded_photos', metadata_folder='./uploaded_metadata'):
        self.app = Flask(__name__)
        self.upload_folder = upload_folder
        self.metadata_folder = metadata_folder
        self.allowed_extensions = {'jpg', 'jpeg', 'png', 'json'}
        self.max_content_length = 50 * 1024 * 1024  # 50MB
        
        # 配置Flask
        self.app.config['UPLOAD_FOLDER'] = upload_folder
        self.app.config['METADATA_FOLDER'] = metadata_folder
        self.app.config['MAX_CONTENT_LENGTH'] = self.max_content_length
        
        # 创建必要的目录
        os.makedirs(upload_folder, exist_ok=True)
        os.makedirs(metadata_folder, exist_ok=True)
        
        # 服务器状态
        self.server_thread = None
        self.is_running = False
        self.port = None
        
        # 任务上下文管理器
        self.task_context_manager = None
        
        # WebSocket广播回调
        self.broadcast_callback = None
        
        # 注册路由
        self._register_routes()
        
        logger.info("✅ 照片接收服务初始化完成")
    
    def set_task_context_manager(self, manager):
        """设置任务上下文管理器"""
        self.task_context_manager = manager
        logger.info("✅ 任务上下文管理器已设置")
    
    def set_broadcast_callback(self, callback):
        """设置WebSocket广播回调函数"""
        self.broadcast_callback = callback
        logger.info("✅ WebSocket广播回调已设置")
    
    def _extract_gps_from_exif(self, image_path):
        """
        从照片EXIF中提取GPS坐标
        DJI无人机拍摄的照片通常会在EXIF中嵌入GPS信息
        
        Args:
            image_path: 照片文件路径
            
        Returns:
            dict: {'latitude': float, 'longitude': float, 'altitude': float} 或 None
        """
        try:
            from PIL import Image
            from PIL.ExifTags import TAGS, GPSTAGS
            
            image = Image.open(image_path)
            exif_data = image._getexif()
            
            if not exif_data:
                logger.debug(f"   照片无EXIF数据")
                return None
            
            # 查找GPS信息
            gps_info = None
            for tag, value in exif_data.items():
                tag_name = TAGS.get(tag, tag)
                if tag_name == 'GPSInfo':
                    gps_info = value
                    break
            
            if not gps_info:
                logger.debug(f"   照片EXIF中无GPS信息")
                return None
            
            # 解析GPS数据
            gps_data = {}
            for key in gps_info.keys():
                decode = GPSTAGS.get(key, key)
                gps_data[decode] = gps_info[key]
            
            # 提取纬度
            lat = None
            if 'GPSLatitude' in gps_data and 'GPSLatitudeRef' in gps_data:
                lat = self._convert_gps_to_degrees(gps_data['GPSLatitude'])
                if gps_data['GPSLatitudeRef'] == 'S':
                    lat = -lat
            
            # 提取经度
            lon = None
            if 'GPSLongitude' in gps_data and 'GPSLongitudeRef' in gps_data:
                lon = self._convert_gps_to_degrees(gps_data['GPSLongitude'])
                if gps_data['GPSLongitudeRef'] == 'W':
                    lon = -lon
            
            # 提取高度
            alt = None
            if 'GPSAltitude' in gps_data:
                alt = float(gps_data['GPSAltitude'])
            
            if lat is not None and lon is not None:
                logger.info(f"   ✓ 从EXIF提取GPS: 纬度={lat:.6f}, 经度={lon:.6f}, 高度={alt}m")
                return {
                    'latitude': lat,
                    'longitude': lon,
                    'altitude': alt if alt is not None else 0.0
                }
            else:
                logger.debug(f"   GPS坐标不完整: lat={lat}, lon={lon}")
                return None
                
        except Exception as e:
            logger.warning(f"   ⚠️ 从EXIF提取GPS失败: {e}")
            return None
    
    def _convert_gps_to_degrees(self, value):
        """
        将GPS坐标从度分秒格式转换为十进制度数
        
        Args:
            value: GPS坐标值 (度, 分, 秒)
            
        Returns:
            十进制度数
        """
        d = float(value[0])
        m = float(value[1])
        s = float(value[2])
        return d + (m / 60.0) + (s / 3600.0)
    
    def _register_routes(self):
        """注册Flask路由"""
        
        @self.app.route('/')
        def index():
            """首页 - 显示服务器状态"""
            return jsonify({
                'status': 'running',
                'service': 'DJI Drone Photo Receiver',
                'version': '1.0',
                'upload_endpoint': '/upload',
                'photo_count': self._count_photos(),
                'local_ip': self._get_local_ip()
            })
        
        @self.app.route('/upload', methods=['POST'])
        def upload_file():
            """处理照片上传请求"""
            return self._handle_upload()
        
        @self.app.route('/list', methods=['GET'])
        def list_photos():
            """列出所有已上传的照片"""
            return self._handle_list()
        
        @self.app.route('/stats', methods=['GET'])
        def get_stats():
            """获取服务器统计信息"""
            return self._handle_stats()
    
    def _handle_upload(self):
        """处理照片上传"""
        try:
            logger.info("=" * 80)
            logger.info("📸 收到照片上传请求")
            
            # 检查是否有文件
            if 'photo' not in request.files:
                logger.warning("⚠️ 请求中没有photo字段")
                return jsonify({
                    'success': False,
                    'error': 'No photo file provided'
                }), 400
            
            photo_file = request.files['photo']
            
            if photo_file.filename == '':
                logger.warning("⚠️ 照片文件名为空")
                return jsonify({
                    'success': False,
                    'error': 'Empty filename'
                }), 400
            
            # 先保存照片到临时位置，以便后续从EXIF提取GPS
            import tempfile
            temp_fd, temp_path = tempfile.mkstemp(suffix='.jpg')
            os.close(temp_fd)
            photo_file.save(temp_path)
            photo_file.seek(0)  # 重置文件指针，以便后续再次保存
            
            # 1️⃣ 优先从JSON metadata文件获取GPS
            metadata = None
            gps_source = None
            if 'metadata' in request.files:
                metadata_file = request.files['metadata']
                if metadata_file and metadata_file.filename != '':
                    try:
                        metadata_content = metadata_file.read()
                        metadata = json.loads(metadata_content)
                        if metadata.get('latitude') and metadata.get('longitude'):
                            gps_source = 'metadata_file'
                            logger.info(f"   ✓ 从JSON元数据获取GPS: ({metadata.get('latitude')}, {metadata.get('longitude')})")
                    except Exception as e:
                        logger.warning(f"   ⚠️ 解析JSON元数据失败: {e}")
            
            # 2️⃣ 如果JSON没有GPS，尝试从照片EXIF提取
            if not metadata or not metadata.get('latitude') or not metadata.get('longitude'):
                logger.info(f"   🔍 JSON元数据无GPS，尝试从EXIF提取...")
                exif_gps = self._extract_gps_from_exif(temp_path)
                if exif_gps:
                    if metadata is None:
                        metadata = {}
                    metadata['latitude'] = exif_gps['latitude']
                    metadata['longitude'] = exif_gps['longitude']
                    metadata['altitude'] = exif_gps.get('altitude', 0.0)
                    gps_source = 'exif'
                    logger.info(f"   ✓ 从EXIF提取GPS成功")
                else:
                    logger.warning(f"   ⚠️ EXIF中也没有GPS信息")
            
            # 删除临时文件
            try:
                os.unlink(temp_path)
            except:
                pass
            
            # 进行航点匹配
            match_result = None
            latitude = 0.0
            longitude = 0.0
            
            if not metadata or (not metadata.get('latitude') and not metadata.get('longitude')):
                logger.warning(f"   ⚠️ 无GPS坐标（JSON和EXIF都没有），无法进行航点匹配")
            elif not self.task_context_manager:
                logger.warning(f"   ⚠️ 任务上下文管理器未设置，无法进行航点匹配")
            else:
                latitude = metadata.get('latitude', 0.0)
                longitude = metadata.get('longitude', 0.0)
                if latitude == 0.0 and longitude == 0.0:
                    logger.warning(f"   ⚠️ GPS坐标无效 (0.0, 0.0)，无法进行航点匹配")
                else:
                    logger.info(f"   🎯 使用GPS坐标进行匹配 (来源: {gps_source})")
                    match_result = self.task_context_manager.match_photo(latitude, longitude)
            
            # 确定保存路径 - 按spotCode分类
            if match_result and match_result.get('matched'):
                spot_code = match_result['spot_code']
                # 直接按spotCode保存，不再使用cluster_id层级
                save_folder = os.path.join(self.upload_folder, spot_code)
                metadata_save_folder = os.path.join(self.metadata_folder, spot_code)
                logger.info(f"   ✓ 匹配成功: 保存到图版 {spot_code}")
                logger.info(f"   📁 保存路径: uploaded_photos/{spot_code}/")
            else:
                save_folder = os.path.join(self.upload_folder, 'unmatched')
                metadata_save_folder = os.path.join(self.metadata_folder, 'unmatched')
                logger.info(f"   ⚠️ 未匹配: 保存到 unmatched 文件夹")
                if not metadata:
                    logger.info(f"   原因: 无元数据")
                else:
                    logger.info(f"   原因: GPS坐标({latitude}, {longitude})无法匹配到任何图版")
            
            # 创建目录
            os.makedirs(save_folder, exist_ok=True)
            os.makedirs(metadata_save_folder, exist_ok=True)
            
            # 保存照片 - 添加时间戳防止文件名重复
            original_filename = secure_filename(photo_file.filename)
            
            # 如果文件已存在，添加时间戳
            photo_path = os.path.join(save_folder, original_filename)
            if os.path.exists(photo_path):
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:21]
                name, ext = os.path.splitext(original_filename)
                original_filename = f"{name}_{timestamp}{ext}"
                photo_path = os.path.join(save_folder, original_filename)
                logger.info(f"   ⚠️ 文件名重复，添加时间戳: {original_filename}")
            
            photo_file.save(photo_path)
            photo_size = os.path.getsize(photo_path)
            
            logger.info(f"   ✓ 照片已保存: {photo_path} ({photo_size} bytes)")
            
            # 保存元数据
            if metadata:
                metadata_filename = original_filename.rsplit('.', 1)[0] + '_metadata.json'
                metadata_path = os.path.join(metadata_save_folder, metadata_filename)
                with open(metadata_path, 'w', encoding='utf-8') as f:
                    json.dump(metadata, f, indent=2, ensure_ascii=False)
                logger.info(f"   ✓ 元数据已保存: {metadata_path}")
            
            # 构建照片URL
            if match_result and match_result.get('matched'):
                photo_url = f"/uploaded_photos/{match_result['spot_code']}/{original_filename}"
            else:
                photo_url = f"/uploaded_photos/unmatched/{original_filename}"
            
            # 构建响应数据
            response_data = {
                'success': True,
                'message': 'Photo uploaded successfully',
                'photo': {
                    'filename': original_filename,
                    'path': photo_path,
                    'url': photo_url,
                    'size': photo_size
                },
                'match_result': match_result,
                'server_time': datetime.now().isoformat()
            }
            
            # WebSocket广播 - 无论是否匹配都广播，让前端知道有照片上传
            if self.broadcast_callback:
                photo_info = {
                    'filename': original_filename,
                    'url': photo_url,
                    'size': photo_size,
                    'matched': match_result.get('matched', False) if match_result else False,
                    'spot_code': match_result.get('spot_code') if match_result else None,
                    'cluster_id': match_result.get('cluster_id') if match_result else None,
                    'waypoint_index': match_result.get('waypoint_index') if match_result else None,
                    'distance': match_result.get('distance') if match_result else None,
                    'gps': {
                        'latitude': metadata.get('latitude') if metadata else 0.0,
                        'longitude': metadata.get('longitude') if metadata else 0.0
                    },
                    'timestamp': metadata.get('timestamp') if metadata else None,
                    'unmatch_reason': None if match_result else ('no_metadata' if not metadata else 'no_match')
                }
                
                try:
                    self.broadcast_callback(photo_info)
                    logger.info(f"   ✓ WebSocket广播已发送")
                except Exception as e:
                    logger.error(f"   ❌ WebSocket广播失败: {e}")
            
            logger.info(f"✅ 照片上传处理完成")
            logger.info("=" * 80)
            
            return jsonify(response_data), 200
            
        except Exception as e:
            logger.error(f"❌ 照片上传处理失败: {e}", exc_info=True)
            return jsonify({
                'success': False,
                'error': f'Server error: {str(e)}'
            }), 500
    
    def _handle_list(self):
        """列出所有照片"""
        try:
            photos = []
            
            # 遍历所有子文件夹
            for root, dirs, files in os.walk(self.upload_folder):
                for filename in files:
                    if filename.lower().endswith(('.jpg', '.jpeg', '.png')):
                        filepath = os.path.join(root, filename)
                        file_stat = os.stat(filepath)
                        
                        # 获取相对路径
                        rel_path = os.path.relpath(filepath, self.upload_folder)
                        folder_name = os.path.dirname(rel_path) if os.path.dirname(rel_path) else 'root'
                        
                        photos.append({
                            'filename': filename,
                            'folder': folder_name,
                            'size': file_stat.st_size,
                            'created': datetime.fromtimestamp(file_stat.st_ctime).isoformat()
                        })
            
            # 按创建时间排序
            photos.sort(key=lambda x: x['created'], reverse=True)
            
            return jsonify({
                'success': True,
                'count': len(photos),
                'photos': photos
            }), 200
            
        except Exception as e:
            logger.error(f"❌ 列表查询失败: {e}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    def _handle_stats(self):
        """获取统计信息"""
        try:
            stats = {
                'total_photos': 0,
                'total_size': 0,
                'by_folder': {}
            }
            
            # 遍历所有子文件夹
            for root, dirs, files in os.walk(self.upload_folder):
                folder_name = os.path.basename(root)
                photo_files = [f for f in files if f.lower().endswith(('.jpg', '.jpeg', '.png'))]
                
                if photo_files:
                    folder_size = sum(os.path.getsize(os.path.join(root, f)) for f in photo_files)
                    stats['by_folder'][folder_name] = {
                        'count': len(photo_files),
                        'size': folder_size
                    }
                    stats['total_photos'] += len(photo_files)
                    stats['total_size'] += folder_size
            
            stats['total_size_mb'] = round(stats['total_size'] / (1024 * 1024), 2)
            
            return jsonify({
                'success': True,
                'stats': stats
            }), 200
            
        except Exception as e:
            logger.error(f"❌ 统计查询失败: {e}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    def _count_photos(self):
        """统计照片数量"""
        count = 0
        for root, dirs, files in os.walk(self.upload_folder):
            count += len([f for f in files if f.lower().endswith(('.jpg', '.jpeg', '.png'))])
        return count
    
    def _get_local_ip(self):
        """获取本地IP地址"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "127.0.0.1"
    
    def _allowed_file(self, filename):
        """检查文件扩展名"""
        return '.' in filename and filename.rsplit('.', 1)[1].lower() in self.allowed_extensions
    
    def start(self, ports_to_try=[5000, 5001, 8081, 8082, 8000]):
        """启动照片接收服务"""
        if self.is_running:
            logger.warning("⚠️ 照片接收服务已在运行中")
            return
        
        # 尝试找到可用端口
        port = None
        for try_port in ports_to_try:
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(('0.0.0.0', try_port))
                sock.close()
                port = try_port
                logger.info(f"✓ 端口 {try_port} 可用")
                break
            except socket.error:
                logger.info(f"✗ 端口 {try_port} 被占用")
                continue
        
        if port is None:
            logger.error("❌ 没有找到可用端口!")
            return
        
        self.port = port
        
        # 在独立线程中启动Flask服务器
        def run_server():
            logger.info("=" * 80)
            logger.info("📸 照片接收服务启动")
            logger.info(f"   监听端口: {port}")
            logger.info(f"   本地访问: http://127.0.0.1:{port}")
            logger.info(f"   局域网访问: http://{self._get_local_ip()}:{port}")
            logger.info(f"   上传接口: http://{self._get_local_ip()}:{port}/upload")
            logger.info("=" * 80)
            
            self.app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
        
        self.server_thread = threading.Thread(target=run_server, daemon=True)
        self.server_thread.start()
        self.is_running = True
        
        logger.info("✅ 照片接收服务已启动")
    
    def stop(self):
        """停止照片接收服务"""
        if not self.is_running:
            return
        
        # Flask服务器无法优雅停止,但由于是daemon线程,主程序退出时会自动结束
        self.is_running = False
        logger.info("🛑 照片接收服务已停止")


# 创建全局实例
_photo_receiver_service = None


def get_photo_receiver_service() -> PhotoReceiverService:
    """获取照片接收服务单例"""
    global _photo_receiver_service
    if _photo_receiver_service is None:
        # 使用DJ_Dock2目录下的uploaded_photos和uploaded_metadata
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        upload_folder = os.path.join(base_dir, 'uploaded_photos')
        metadata_folder = os.path.join(base_dir, 'uploaded_metadata')
        _photo_receiver_service = PhotoReceiverService(upload_folder, metadata_folder)
    return _photo_receiver_service
