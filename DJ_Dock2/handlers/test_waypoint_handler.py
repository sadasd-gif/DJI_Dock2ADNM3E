#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试航点Handler
用于测试模拟器发送航点数据和状态更新
"""

import tornado.web
import logging
import json
from handlers.drone_data_handler import DroneDataWebSocketHandler

logger = logging.getLogger(__name__)


class TestWaypointsHandler(tornado.web.RequestHandler):
    """接收测试航线数据"""
    
    def initialize(self, config):
        self.config = config
    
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
        """接收航线数据"""
        try:
            data = json.loads(self.request.body)
            waypoints = data.get('waypoints', [])
            
            logger.info(f"收到测试航线数据，共 {len(waypoints)} 个航点")
            
            # 广播到所有WebSocket客户端
            message = json.dumps({
                "type": "test_waypoints",
                "waypoints": waypoints
            })
            DroneDataWebSocketHandler.broadcast(message)
            
            self.write({"success": True, "message": f"已接收 {len(waypoints)} 个航点"})
            
        except Exception as e:
            logger.error(f"处理航线数据失败: {e}")
            self.set_status(500)
            self.write({"success": False, "error": str(e)})


class TestWaypointReachedHandler(tornado.web.RequestHandler):
    """接收航点到达通知"""
    
    def initialize(self, config):
        self.config = config
    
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
        """接收航点到达通知"""
        try:
            data = json.loads(self.request.body)
            waypoint_index = data.get('waypoint_index')
            
            logger.info(f"航点 {waypoint_index} 已到达")
            
            # 广播到所有WebSocket客户端
            message = json.dumps({
                "type": "waypoint_reached",
                "waypoint_index": waypoint_index
            })
            DroneDataWebSocketHandler.broadcast(message)
            
            self.write({"success": True})
            
        except Exception as e:
            logger.error(f"处理航点到达通知失败: {e}")
            self.set_status(500)
            self.write({"success": False, "error": str(e)})


class TestWaypointPhotoHandler(tornado.web.RequestHandler):
    """接收航点照片通知"""
    
    def initialize(self, config):
        self.config = config
    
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
        """接收航点照片通知"""
        try:
            data = json.loads(self.request.body)
            waypoint_index = data.get('waypoint_index')
            photo_url = data.get('photo_url')
            
            logger.info(f"航点 {waypoint_index} 照片已保存: {photo_url}")
            
            # 广播到所有WebSocket客户端
            message = json.dumps({
                "type": "waypoint_photo",
                "waypoint_index": waypoint_index,
                "photo_url": photo_url
            })
            DroneDataWebSocketHandler.broadcast(message)
            
            self.write({"success": True})
            
        except Exception as e:
            logger.error(f"处理航点照片通知失败: {e}")
            self.set_status(500)
            self.write({"success": False, "error": str(e)})