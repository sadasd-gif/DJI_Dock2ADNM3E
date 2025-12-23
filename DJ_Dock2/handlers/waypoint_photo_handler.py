#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
航点自动拍照Handler
"""

import tornado.web
import tornado.ioloop
import json
import logging
from services.drone_data_service import get_drone_data_service
from handlers.drone_data_handler import DroneDataWebSocketHandler

logger = logging.getLogger(__name__)


class EnableWaypointPhotoHandler(tornado.web.RequestHandler):
    """启用航点自动拍照"""
    
    def initialize(self, config):
        self.config = config
        self.drone_service = get_drone_data_service()
    
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        self.set_status(204)
        self.finish()
    
    def post(self):
        """
        启用航点自动拍照
        
        请求体:
        {
            "rtsp_url": "rtsp://...",
            "waypoints": [
                {"longitude": x, "latitude": y, "altitude": z},
                ...
            ],
            "distance_threshold": 5.0  // 可选，默认5米
        }
        """
        try:
            data = json.loads(self.request.body)
            rtsp_url = data.get('rtsp_url')
            waypoints = data.get('waypoints', [])
            distance_threshold = data.get('distance_threshold', 5.0)
            
            if not rtsp_url:
                self.set_status(400)
                self.write({"success": False, "message": "缺少rtsp_url参数"})
                return
            
            if not waypoints:
                self.set_status(400)
                self.write({"success": False, "message": "缺少waypoints参数"})
                return
            
            # 定义拍照回调函数
            def photo_callback(waypoint_index, photo_url):
                """拍照完成回调"""
                logger.info(f"✓ 航点{waypoint_index}拍照完成: {photo_url}")
                
                # 使用新的广播方法通知前端航点已到达
                DroneDataWebSocketHandler.broadcast_waypoint_reached(waypoint_index)
                
                # 使用新的广播方法通知前端照片已保存
                DroneDataWebSocketHandler.broadcast_waypoint_photo(waypoint_index, photo_url)
            
            # 启用航点拍照
            success = self.drone_service.enable_waypoint_photo(
                rtsp_url=rtsp_url,
                waypoints=waypoints,
                photo_callback=photo_callback,
                distance_threshold=distance_threshold
            )
            
            if success:
                self.write({
                    "success": True,
                    "message": f"航点自动拍照已启用，共{len(waypoints)}个航点",
                    "waypoint_count": len(waypoints),
                    "distance_threshold": distance_threshold
                })
            else:
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": "启用航点自动拍照失败，请检查RTSP连接"
                })
                
        except Exception as e:
            logger.error(f"启用航点拍照失败: {e}", exc_info=True)
            self.set_status(500)
            self.write({"success": False, "message": str(e)})


class DisableWaypointPhotoHandler(tornado.web.RequestHandler):
    """禁用航点自动拍照"""
    
    def initialize(self, config):
        self.config = config
        self.drone_service = get_drone_data_service()
    
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        self.set_status(204)
        self.finish()
    
    def post(self):
        """禁用航点自动拍照"""
        try:
            self.drone_service.disable_waypoint_photo()
            self.write({
                "success": True,
                "message": "航点自动拍照已禁用"
            })
        except Exception as e:
            logger.error(f"禁用航点拍照失败: {e}")
            self.set_status(500)
            self.write({"success": False, "message": str(e)})


class WaypointPhotoStatusHandler(tornado.web.RequestHandler):
    """获取航点拍照状态"""
    
    def initialize(self, config):
        self.config = config
        self.drone_service = get_drone_data_service()
    
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        self.set_status(204)
        self.finish()
    
    def get(self):
        """获取航点拍照状态"""
        try:
            status = self.drone_service.get_photo_status()
            if status:
                self.write({
                    "success": True,
                    "enabled": True,
                    "status": status
                })
            else:
                self.write({
                    "success": True,
                    "enabled": False,
                    "message": "航点自动拍照未启用"
                })
        except Exception as e:
            logger.error(f"获取拍照状态失败: {e}")
            self.set_status(500)
            self.write({"success": False, "message": str(e)})