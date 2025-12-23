#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
航点自动拍照服务
监听无人机位置，当接近航点时自动从RTSP流截图
"""

import cv2
import os
import math
import time
import threading
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class WaypointPhotoService:
    def __init__(self, rtsp_url, photo_dir, waypoints, distance_threshold=5.0):
        """
        初始化航点拍照服务
        
        Args:
            rtsp_url: RTSP流地址
            photo_dir: 照片保存目录
            waypoints: 航点列表 [{"longitude": x, "latitude": y, "altitude": z}, ...]
            distance_threshold: 触发拍照的距离阈值（米）
        """
        self.rtsp_url = rtsp_url
        self.photo_dir = photo_dir
        self.waypoints = waypoints
        self.distance_threshold = distance_threshold
        
        # 航点状态
        self.waypoint_captured = [False] * len(waypoints)
        
        # 🔧 新增：正在拍照的航点集合（防止重复拍照）
        self.capturing = set()
        
        # RTSP连接
        self.video_capture = None
        self.capture_lock = threading.Lock()
        
        # 🔥 新增：拍照完成回调函数
        self.photo_callback = None
        
        # 确保照片目录存在
        os.makedirs(photo_dir, exist_ok=True)
        
        logger.info(f"航点拍照服务初始化: {len(waypoints)}个航点, 阈值{distance_threshold}米")
    
    def set_photo_callback(self, callback):
        """
        设置拍照完成回调函数
        
        Args:
            callback: 回调函数 callback(waypoint_index, photo_url)
        """
        self.photo_callback = callback
        logger.info("已设置拍照完成回调函数")
    
    def connect_rtsp(self):
        """连接RTSP流"""
        try:
            logger.info("=" * 80)
            logger.info(f"📹 [RTSP连接] 开始连接RTSP流")
            logger.info(f"   RTSP URL: {self.rtsp_url}")
            self.video_capture = cv2.VideoCapture(self.rtsp_url)
            
            # 🔧 设置RTSP超时时间（10秒）
            logger.info(f"   设置RTSP超时时间为10秒")
            self.video_capture.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 10000)
            self.video_capture.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 10000)
            
            # 设置最小缓冲区以减少延迟
            logger.info(f"   设置缓冲区大小为1")
            self.video_capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            
            if not self.video_capture.isOpened():
                logger.error("✗ [RTSP连接] 无法打开RTSP流")
                logger.error("   可能原因: 1) RTSP地址错误 2) 网络不通 3) 流未启动")
                logger.info("=" * 80)
                return False
            
            # 测试读取
            logger.info(f"   测试读取画面...")
            ret, frame = self.video_capture.read()
            if not ret or frame is None:
                logger.error("✗ [RTSP连接] 无法读取RTSP流画面")
                logger.error("   可能原因: 1) 流格式不支持 2) 编码器问题")
                logger.info("=" * 80)
                return False
            
            logger.info(f"✓ [RTSP连接] RTSP流连接成功")
            logger.info(f"   分辨率: {frame.shape[1]}x{frame.shape[0]}")
            logger.info(f"   色彩通道: {frame.shape[2] if len(frame.shape) > 2 else 1}")
            logger.info("=" * 80)
            return True
            
        except Exception as e:
            logger.error(f"✗ [RTSP连接] 连接失败: {e}")
            import traceback
            logger.error(f"   堆栈跟踪:\n{traceback.format_exc()}")
            logger.info("=" * 80)
            return False
    
    def disconnect_rtsp(self):
        """断开RTSP流"""
        if self.video_capture:
            self.video_capture.release()
            self.video_capture = None
            logger.info("RTSP流已断开")
    
    def calculate_distance(self, lat1, lon1, lat2, lon2):
        """
        计算两点间距离（米）- Haversine公式
        
        Args:
            lat1, lon1: 点1的纬度和经度
            lat2, lon2: 点2的纬度和经度
            
        Returns:
            距离（米）
        """
        R = 6371000  # 地球半径（米）
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c
    
    def capture_photo(self, waypoint_index):
        """
        从RTSP流截取照片（临时连接模式）
        
        Args:
            waypoint_index: 航点索引
            
        Returns:
            照片文件名，失败返回None
        """
        with self.capture_lock:
            temp_capture = None
            try:
                logger.info(f"📸 [拍照步骤1] 临时连接RTSP流")
                logger.info(f"   RTSP URL: {self.rtsp_url}")
                
                # 🔥 关键修复：每次拍照时临时连接RTSP
                temp_capture = cv2.VideoCapture(self.rtsp_url)
                temp_capture.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 10000)
                temp_capture.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 10000)
                temp_capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                
                if not temp_capture.isOpened():
                    logger.error("✗ [拍照步骤1] 无法打开RTSP流")
                    return None
                logger.info(f"✓ [拍照步骤1] RTSP流临时连接成功")
                
                logger.info(f"📸 [拍照步骤2] 开始为航点 {waypoint_index} 截图")
                
                # 🔧 清空缓冲区（读取5帧）
                logger.info(f"📸 [拍照步骤3] 清空缓冲区（读取5帧）...")
                success_count = 0
                for i in range(5):
                    ret, _ = temp_capture.read()
                    if ret:
                        success_count += 1
                    else:
                        logger.warning(f"   清空缓冲区时读取失败 (帧{i+1}/5)")
                logger.info(f"✓ [拍照步骤3] 缓冲区清空完成，成功读取 {success_count}/5 帧")
                
                # 🔧 等待0.5秒获取新画面
                logger.info(f"📸 [拍照步骤4] 等待0.5秒获取新画面...")
                time.sleep(0.5)
                logger.info(f"✓ [拍照步骤4] 等待完成")
                
                # 🔧 读取最新画面
                logger.info(f"📸 [拍照步骤5] 读取最新画面...")
                ret, frame = temp_capture.read()
                
                if ret and frame is not None:
                    logger.info(f"✓ [拍照步骤5] 画面读取成功")
                else:
                    logger.info(f"✗ [拍照步骤5] 画面读取失败")
                
                if frame is None:
                    logger.error("✗ [拍照步骤5] 无法读取RTSP画面")
                    return None
                
                # 生成文件名（包含更精确的时间戳）
                logger.info(f"📸 [拍照步骤6] 保存照片")
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:21]
                photo_filename = f"waypoint_{waypoint_index}_{timestamp}.jpg"
                photo_path = os.path.join(self.photo_dir, photo_filename)
                logger.info(f"   文件名: {photo_filename}")
                logger.info(f"   保存路径: {photo_path}")
                logger.info(f"   画面尺寸: {frame.shape[1]}x{frame.shape[0]}")
                
                # 保存照片
                cv2.imwrite(photo_path, frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                
                # 验证文件是否保存成功
                if os.path.exists(photo_path):
                    file_size = os.path.getsize(photo_path)
                    logger.info(f"✓ [拍照步骤6] 照片保存成功")
                    logger.info(f"   文件大小: {file_size/1024:.2f} KB")
                    logger.info(f"✅ 航点 {waypoint_index} 拍照完成: {photo_filename}")
                    return photo_filename
                else:
                    logger.error(f"✗ [拍照步骤6] 照片文件未找到: {photo_path}")
                    return None
                
            except Exception as e:
                logger.error(f"✗ [拍照失败] 异常: {e}")
                import traceback
                logger.error(f"   堆栈跟踪:\n{traceback.format_exc()}")
                return None
            finally:
                # 🔥 关键修复：拍照完成后立即释放RTSP连接
                if temp_capture is not None:
                    temp_capture.release()
                    logger.info(f"📸 [拍照步骤7] RTSP临时连接已释放")
    
    def check_drone_position(self, drone_lat, drone_lon):
        """
        检查无人机位置，如果接近未拍照的航点则自动拍照
        
        Args:
            drone_lat: 无人机纬度
            drone_lon: 无人机经度
            
        Returns:
            拍照结果列表 [(waypoint_index, photo_filename), ...]
        """
        logger.debug(f"🔍 [航点检查] 当前无人机位置: ({drone_lat}, {drone_lon})")
        
        for i, waypoint in enumerate(self.waypoints):
            # 🔧 跳过已拍照或正在拍照的航点（防止重复拍照）
            if self.waypoint_captured[i] or i in self.capturing:
                continue
            
            # 计算距离
            distance = self.calculate_distance(
                drone_lat, drone_lon,
                waypoint['latitude'], waypoint['longitude']
            )
            
            logger.debug(f"   航点{i}: 距离={distance:.2f}m, 阈值={self.distance_threshold}m, 已拍照={self.waypoint_captured[i]}")
            
            # 如果距离小于阈值，异步拍照
            if distance <= self.distance_threshold:
                logger.info("=" * 80)
                logger.info(f"📍 [航点触发] 无人机接近航点 {i}")
                logger.info(f"   无人机位置: ({drone_lat}, {drone_lon})")
                logger.info(f"   航点位置: ({waypoint['latitude']}, {waypoint['longitude']})")
                logger.info(f"   距离: {distance:.2f}米 (阈值: {self.distance_threshold}米)")
                logger.info(f"   🚀 启动异步拍照线程（不阻塞GPS接收）...")
                
                # 🔧 立即标记为正在拍照（防止重复触发）
                self.capturing.add(i)
                
                # 🔥 关键修复：使用异步线程拍照，不阻塞主线程
                threading.Thread(
                    target=self._async_capture_photo,
                    args=(i,),
                    daemon=True
                ).start()
                
                logger.info("=" * 80)
        
        # 🔧 不再返回results，因为是异步的
        return []
    
    def _async_capture_photo(self, waypoint_index):
        """
        异步拍照方法（在独立线程中执行）
        
        Args:
            waypoint_index: 航点索引
        """
        try:
            logger.info(f"🎬 [异步拍照] 航点 {waypoint_index} 拍照线程已启动")
            photo_filename = self.capture_photo(waypoint_index)
            
            if photo_filename:
                self.waypoint_captured[waypoint_index] = True
                logger.info(f"✅ [异步拍照] 航点 {waypoint_index} 拍照完成: {photo_filename}")
                
                # 🔥 通过回调通知外部（如果有设置回调）
                if hasattr(self, 'photo_callback') and self.photo_callback:
                    photo_url = f"/static/waypoint_photos/real/{photo_filename}"
                    self.photo_callback(waypoint_index, photo_url)
            else:
                logger.error(f"❌ [异步拍照] 航点 {waypoint_index} 拍照失败")
        except Exception as e:
            logger.error(f"❌ [异步拍照] 航点 {waypoint_index} 拍照异常: {e}")
            import traceback
            logger.error(f"   堆栈跟踪:\n{traceback.format_exc()}")
        finally:
            # 🔧 拍照完成后移除标记
            self.capturing.discard(waypoint_index)
            logger.info(f"🏁 [异步拍照] 航点 {waypoint_index} 拍照线程已结束")
    
    def reset(self):
        """重置所有航点状态"""
        self.waypoint_captured = [False] * len(self.waypoints)
        logger.info("航点状态已重置")
    
    def get_status(self):
        """获取拍照状态"""
        return {
            'total': len(self.waypoints),
            'captured': sum(self.waypoint_captured),
            'remaining': len(self.waypoints) - sum(self.waypoint_captured),
            'waypoints': [
                {
                    'index': i,
                    'captured': self.waypoint_captured[i],
                    'longitude': wp['longitude'],
                    'latitude': wp['latitude']
                }
                for i, wp in enumerate(self.waypoints)
            ]
        }