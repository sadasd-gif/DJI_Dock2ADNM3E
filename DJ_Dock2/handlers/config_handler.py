#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置处理器
向前端提供系统配置信息
"""

import tornado.web
import logging

logger = logging.getLogger(__name__)


class ConfigHandler(tornado.web.RequestHandler):
    """配置信息处理器"""
    
    def initialize(self, config):
        """初始化处理器"""
        self.config = config
    
    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
    
    def options(self):
        """处理OPTIONS请求"""
        self.set_status(200)
        self.finish()
    
    async def get(self):
        """
        GET /api/config - 获取前端需要的配置信息
        """
        try:
            logger.info("📋 前端请求配置信息")
            
            # 只返回前端需要的配置,不暴露敏感信息
            frontend_config = {
                "target_host": {
                    "ip": self.config.TARGET_HOST_IP,
                    "port": self.config.TARGET_HOST_PORT,
                    "drone_data_port": self.config.TARGET_HOST_DRONE_DATA_PORT
                },
                "live_stream": {
                    "webrtc_server_ip": self.config.WEBRTC_SERVER_IP,
                    "webrtc_server_port": self.config.WEBRTC_SERVER_PORT,
                    "webrtc_url": f"http://{self.config.WEBRTC_SERVER_IP}:{self.config.WEBRTC_SERVER_PORT}/drone/",
                    "rtsp_server_ip": self.config.RTSP_SERVER_IP,
                    "rtsp_server_port": self.config.RTSP_SERVER_PORT
                },
                "server": {
                    "port": self.config.PORT
                }
            }
            
            self.write({
                "success": True,
                "data": frontend_config
            })
            
            logger.info(f"✅ 配置信息已返回: WebRTC={self.config.WEBRTC_SERVER_IP}:{self.config.WEBRTC_SERVER_PORT}")
            
        except Exception as e:
            logger.error(f"❌ 获取配置信息失败: {e}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "error": str(e)
            })
