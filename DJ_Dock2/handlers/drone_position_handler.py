#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
无人机位置数据接收Handler
用于测试模拟器发送位置数据
"""

import tornado.web
import logging
import json
from services.drone_data_service import get_drone_data_service

logger = logging.getLogger(__name__)


class DronePositionHandler(tornado.web.RequestHandler):
    """接收无人机位置数据"""
    
    def initialize(self, config):
        self.config = config
        self.drone_service = get_drone_data_service()
    
    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        """处理OPTIONS请求"""
        self.set_status(204)
        self.finish()
    
    async def post(self):
        """接收位置数据"""
        try:
            # 解析请求数据
            data = json.loads(self.request.body)
            
            logger.info(f"收到模拟器位置数据: 纬度={data.get('latitude')}, 经度={data.get('longitude')}, 高度={data.get('altitude')}m")
            
            # 通知所有回调函数（这会触发WebSocket推送到前端）
            self.drone_service._notify_callbacks(data)
            
            # 更新最新数据
            self.drone_service.latest_data = data
            
            # 检查是否需要在航点拍照
            if self.drone_service.photo_service:
                lat = data.get('latitude')
                lon = data.get('longitude')
                if lat is not None and lon is not None:
                    logger.debug(f"触发航点拍照检查: lat={lat}, lon={lon}")
                    results = self.drone_service.photo_service.check_drone_position(lat, lon)
                    # 如果有拍照结果，调用回调
                    if results and self.drone_service.photo_callback:
                        for waypoint_index, photo_filename in results:
                            photo_url = f"/static/waypoint_photos/real/{photo_filename}"
                            self.drone_service.photo_callback(waypoint_index, photo_url)
                            logger.info(f"✓ 航点{waypoint_index}拍照完成: {photo_url}")
            
            self.write({"success": True, "message": "位置数据已接收"})
            
        except Exception as e:
            logger.error(f"处理位置数据失败: {e}")
            self.set_status(500)
            self.write({"success": False, "error": str(e)})