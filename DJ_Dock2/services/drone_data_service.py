#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
无人机数据服务
通过TCP长连接接收无人机实时数据
"""

import socket
import threading
import time
import logging
import json
import os
from typing import Callable, Dict, Any, List
from services.waypoint_photo_service import WaypointPhotoService

logger = logging.getLogger(__name__)


class DroneDataService:
    """无人机数据服务类"""
    
    def __init__(self, host: str = None, port: int = None):
        # 如果没有传入参数,从配置文件读取
        if host is None or port is None:
            try:
                from config import Config
                config = Config()
                self.host = host if host is not None else config.TARGET_HOST_IP
                self.port = port if port is not None else config.TARGET_HOST_DRONE_DATA_PORT
            except Exception:
                # 如果配置文件读取失败,使用默认值
                self.host = host if host is not None else "192.168.8.6"
                self.port = port if port is not None else 5555
        else:
            self.host = host
            self.port = port
        self.socket = None
        self.running = False
        self.connected = False
        self.receive_thread = None
        self.heartbeat_thread = None
        self.callbacks: List[Callable] = []
        self.latest_data: Dict[str, Any] = {}
        self.reconnect_interval = 5  # 重连间隔（秒）
        self.heartbeat_interval = 1  # 心跳间隔（秒）
        
        # 航点拍照服务
        self.photo_service: WaypointPhotoService = None
        self.photo_callback: Callable = None
    
    def add_callback(self, callback: Callable):
        """添加数据回调函数"""
        if callback not in self.callbacks:
            self.callbacks.append(callback)
            logger.info(f"添加数据回调，当前回调数: {len(self.callbacks)}")
    
    def remove_callback(self, callback: Callable):
        """移除数据回调函数"""
        if callback in self.callbacks:
            self.callbacks.remove(callback)
            logger.info(f"移除数据回调，当前回调数: {len(self.callbacks)}")
    
    def _notify_callbacks(self, data: Dict[str, Any]):
        """通知所有回调函数"""
        logger.info(f"📤 [步骤3] 准备通知 {len(self.callbacks)} 个回调函数")
        for i, callback in enumerate(self.callbacks):
            try:
                logger.info(f"📤 [步骤3.{i+1}] 调用回调函数: {callback.__name__ if hasattr(callback, '__name__') else 'anonymous'}")
                callback(data)
                logger.info(f"✓ [步骤3.{i+1}] 回调函数执行成功")
            except Exception as e:
                logger.error(f"✗ [步骤3.{i+1}] 回调函数执行失败: {e}")
    
    def connect(self) -> bool:
        """连接到无人机数据源"""
        logger.info("=" * 80)
        logger.info(f"🔌 [步骤1] 开始连接无人机数据源")
        logger.info(f"   目标地址: {self.host}:{self.port}")
        try:
            logger.info(f"   创建TCP Socket...")
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(10)
            logger.info(f"   正在连接...")
            self.socket.connect((self.host, self.port))
            self.connected = True
            logger.info(f"✓ [步骤1] 成功连接到无人机数据源: {self.host}:{self.port}")
            logger.info("=" * 80)
            return True
        except Exception as e:
            logger.error(f"✗ [步骤1] 连接无人机数据源失败: {e}")
            logger.error(f"   请检查: 1) 无人机是否开机 2) IP地址是否正确 3) 端口是否正确 4) 网络是否连通")
            logger.info("=" * 80)
            self.connected = False
            return False
    
    def disconnect(self):
        """断开连接"""
        self.connected = False
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
        logger.info("已断开无人机数据源连接")
    
    def _receive_loop(self):
        """接收数据循环"""
        buffer = ""
        
        while self.running:
            if not self.connected:
                # 尝试重连
                logger.info("尝试重新连接...")
                if self.connect():
                    buffer = ""
                else:
                    time.sleep(self.reconnect_interval)
                    continue
            
            try:
                # 接收数据
                data = self.socket.recv(4096).decode('utf-8')
                
                if not data:
                    logger.warning("接收到空数据，连接可能已断开")
                    self.disconnect()
                    continue
                
                buffer += data
                
                # 处理完整的JSON数据包
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    line = line.strip()
                    
                    if line:
                        try:
                            drone_data = json.loads(line)
                            
                            # ✅ 数据验证：检查GPS数据是否有效
                            lat = drone_data.get('latitude')
                            lon = drone_data.get('longitude')
                            gps_valid = False
                            
                            if lat is not None and lon is not None:
                                # 检查经纬度范围是否合理
                                if -90 <= lat <= 90 and -180 <= lon <= 180:
                                    gps_valid = True
                                else:
                                    logger.warning(f"⚠️  GPS数据超出正常范围: 纬度={lat}, 经度={lon}")
                            
                            # 打印实时数据到日志
                            logger.info("=" * 60)
                            logger.info("收到无人机实时数据:")
                            logger.info(f"  纬度: {lat}")
                            logger.info(f"  经度: {lon}")
                            logger.info(f"  高度: {drone_data.get('altitude', 'N/A')} 米")
                            logger.info(f"  GPS卫星数: {drone_data.get('gpsSatelliteCount', 'N/A')}")
                            logger.info(f"  GPS信号强度: {drone_data.get('gpsSignalLevel', 'N/A')}")
                            logger.info(f"  姿态角: Yaw={drone_data.get('yaw', 'N/A')}° Pitch={drone_data.get('pitch', 'N/A')}° Roll={drone_data.get('roll', 'N/A')}°")
                            logger.info(f"  GPS数据有效: {'✓ 是' if gps_valid else '✗ 否'}")
                            logger.info("=" * 60)
                            
                            # 只有GPS数据有效时才更新和通知
                            if gps_valid:
                                self.latest_data = drone_data
                                self._notify_callbacks(drone_data)
                                
                                # 🔥 已禁用RTSP截图方式，改用照片接收服务
                                # 照片由目标主机(192.168.8.6)直接上传到照片接收服务
                                # if self.photo_service:
                                #     self.photo_service.check_drone_position(lat, lon)
                            else:
                                logger.warning("⚠️  GPS数据无效，跳过此次数据更新")
                        except json.JSONDecodeError as e:
                            logger.error(f"JSON解析失败: {e}, 数据: {line}")
            
            except socket.timeout:
                # 超时是正常的，继续循环
                continue
            except Exception as e:
                logger.error(f"接收数据时出错: {e}")
                self.disconnect()
                time.sleep(self.reconnect_interval)
    
    def _heartbeat_loop(self):
        """心跳循环"""
        while self.running:
            if self.connected and self.socket:
                try:
                    # 发送心跳包
                    heartbeat = json.dumps({"type": "heartbeat", "timestamp": time.time()}) + "\n"
                    self.socket.sendall(heartbeat.encode('utf-8'))
                    logger.debug("发送心跳包")
                except Exception as e:
                    logger.error(f"发送心跳包失败: {e}")
                    self.disconnect()
            
            time.sleep(self.heartbeat_interval)
    
    def start(self):
        """启动服务"""
        if self.running:
            logger.warning("服务已在运行中")
            return
        
        self.running = True
        
        # 启动接收线程
        self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self.receive_thread.start()
        
        # 启动心跳线程
        self.heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self.heartbeat_thread.start()
        
        logger.info("✓ 无人机数据服务已启动")
    
    def stop(self):
        """停止服务"""
        if not self.running:
            return
        
        self.running = False
        self.disconnect()
        
        # 等待线程结束
        if self.receive_thread:
            self.receive_thread.join(timeout=2)
        if self.heartbeat_thread:
            self.heartbeat_thread.join(timeout=2)
        
        logger.info("✓ 无人机数据服务已停止")
    
    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self.connected
    
    def get_latest_data(self) -> Dict[str, Any]:
        """获取最新数据"""
        return self.latest_data.copy()
    
    def enable_waypoint_photo(self, rtsp_url: str, waypoints: List[Dict],
                             photo_callback: Callable = None,
                             distance_threshold: float = 5.0):
        """
        启用航点自动拍照功能
        
        Args:
            rtsp_url: RTSP流地址
            waypoints: 航点列表
            photo_callback: 拍照回调函数 callback(waypoint_index, photo_filename)
            distance_threshold: 触发拍照的距离阈值（米）
        """
        # 获取照片保存目录
        current_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        photo_dir = os.path.join(current_dir, 'static', 'waypoint_photos', 'real')
        
        # 创建航点拍照服务
        self.photo_service = WaypointPhotoService(
            rtsp_url=rtsp_url,
            photo_dir=photo_dir,
            waypoints=waypoints,
            distance_threshold=distance_threshold
        )
        
        # 🔥 设置拍照完成回调
        if photo_callback:
            self.photo_service.set_photo_callback(photo_callback)
        
        # 连接RTSP流
        if not self.photo_service.connect_rtsp():
            logger.error("无法连接RTSP流，航点拍照功能未启用")
            self.photo_service = None
            return False
        
        self.photo_callback = photo_callback
        logger.info(f"✓ 航点自动拍照功能已启用，共{len(waypoints)}个航点")
        return True
    
    def disable_waypoint_photo(self):
        """禁用航点自动拍照功能"""
        if self.photo_service:
            self.photo_service.disconnect_rtsp()
            self.photo_service = None
            self.photo_callback = None
            logger.info("航点自动拍照功能已禁用")
    
    def get_photo_status(self) -> Dict:
        """获取拍照状态"""
        if self.photo_service:
            return self.photo_service.get_status()
        return None


# 全局单例
_drone_data_service = None


def get_drone_data_service(host: str = None, port: int = None) -> DroneDataService:
    """获取无人机数据服务单例"""
    global _drone_data_service
    if _drone_data_service is None:
        _drone_data_service = DroneDataService(host, port)
    return _drone_data_service
