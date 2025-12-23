# -*- coding: utf-8 -*-
"""
直播流处理器
处理直播相关的API请求
"""

import json
import logging
import tornado.web
import tornado.gen
import aiohttp
import asyncio
from datetime import datetime

# 设置日志
logger = logging.getLogger(__name__)

class LiveStreamHandler(tornado.web.RequestHandler):
    """直播流管理处理器"""
    
    def initialize(self, config):
        """初始化处理器"""
        self.config = config
        self.logger = logger
        
        # 直播源配置
        self.stream_sources = {
            'jichang': {
                'name': '机场实时画面',
                'rtmp_url': 'rtmp://120.53.234.253:1935/live/jichang',
                'hls_url': 'http://120.53.234.253:8080/live/jichang.m3u8',
                'description': '机场全景监控画面'
            },
            'wurenjiguang': {
                'name': '无人机广角画面', 
                'rtmp_url': 'rtmp://120.53.234.253:1935/live/wurenjiguang',
                'hls_url': 'http://120.53.234.253:8080/live/wurenjiguang.m3u8',
                'description': '无人机搭载的广角摄像头画面'
            },
            'wurenjibianjiao': {
                'name': '无人机变焦画面',
                'rtmp_url': 'rtmp://120.53.234.253:1935/live/wurenjibianjiao', 
                'hls_url': 'http://120.53.234.253:8080/live/wurenjibianjiao.m3u8',
                'description': '无人机搭载的变焦摄像头画面'
            }
        }

    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")

    def options(self):
        """处理OPTIONS请求"""
        self.set_status(200)
        self.finish()

    async def get(self):
        """
        GET /api/live/sources - 获取所有直播源信息
        GET /api/live/status/{stream_key} - 获取指定流的状态
        """
        try:
            # 解析路径参数
            path_parts = self.request.path.strip('/').split('/')
            
            if len(path_parts) == 3 and path_parts[2] == 'sources':
                # 获取所有直播源
                await self.get_stream_sources()
            elif len(path_parts) == 4 and path_parts[2] == 'status':
                # 获取指定流状态
                stream_key = path_parts[3]
                await self.get_stream_status(stream_key)
            else:
                # 默认返回所有直播源
                await self.get_stream_sources()
                
        except Exception as e:
            self.logger.error(f"获取直播信息失败: {str(e)}")
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取直播信息失败: {str(e)}",
                "data": None
            })

    async def get_stream_sources(self):
        """获取所有直播源信息"""
        try:
            self.logger.info("📡 获取直播源列表")
            
            # 为每个流添加状态检查
            sources_with_status = {}
            
            for stream_key, stream_info in self.stream_sources.items():
                sources_with_status[stream_key] = {
                    **stream_info,
                    'stream_key': stream_key,
                    'last_updated': datetime.now().isoformat()
                }
                
                # 异步检查流状态（不阻塞主流程）
                asyncio.create_task(self._check_stream_async(stream_key))
            
            self.write({
                "code": 0,
                "message": "获取直播源成功",
                "data": {
                    "sources": sources_with_status,
                    "total": len(sources_with_status),
                    "server_info": {
                        "rtmp_server": "120.53.234.253:1935",
                        "hls_server": "120.53.234.253:8080",
                        "application": "live"
                    }
                }
            })
            
        except Exception as e:
            self.logger.error(f"获取直播源失败: {str(e)}")
            raise

    async def get_stream_status(self, stream_key):
        """获取指定流的状态"""
        try:
            self.logger.info(f"🔍 检查流状态: {stream_key}")
            
            if stream_key not in self.stream_sources:
                self.set_status(404)
                self.write({
                    "code": 404,
                    "message": f"直播源不存在: {stream_key}",
                    "data": None
                })
                return
            
            stream_info = self.stream_sources[stream_key]
            
            # 检查流状态
            status = await self._check_stream_status(stream_key, stream_info['hls_url'])
            
            self.write({
                "code": 0,
                "message": "获取流状态成功",
                "data": {
                    "stream_key": stream_key,
                    "stream_info": stream_info,
                    "status": status,
                    "check_time": datetime.now().isoformat()
                }
            })
            
        except Exception as e:
            self.logger.error(f"检查流状态失败: {str(e)}")
            raise

    async def _check_stream_status(self, stream_key, hls_url):
        """检查单个流的状态"""
        try:
            # 检查HLS流是否可访问
            timeout = aiohttp.ClientTimeout(total=5)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.head(hls_url) as response:
                    if response.status == 200:
                        return {
                            "online": True,
                            "status": "active",
                            "message": "流正常",
                            "response_code": response.status
                        }
                    else:
                        return {
                            "online": False,
                            "status": "inactive", 
                            "message": f"HTTP {response.status}",
                            "response_code": response.status
                        }
                        
        except asyncio.TimeoutError:
            return {
                "online": False,
                "status": "timeout",
                "message": "连接超时",
                "response_code": None
            }
        except Exception as e:
            return {
                "online": False,
                "status": "error",
                "message": str(e),
                "response_code": None
            }

    async def _check_stream_async(self, stream_key):
        """异步检查流状态（后台任务）"""
        try:
            stream_info = self.stream_sources[stream_key]
            status = await self._check_stream_status(stream_key, stream_info['hls_url'])
            self.logger.info(f"📊 流 {stream_key} 状态: {status['status']}")
        except Exception as e:
            self.logger.error(f"后台检查流 {stream_key} 失败: {str(e)}")

    async def post(self):
        """
        POST /api/live/control - 控制直播流（将来扩展）
        """
        try:
            self.logger.info("🎛️ 接收直播控制请求")
            
            # 解析请求数据
            try:
                request_data = json.loads(self.request.body.decode('utf-8'))
            except json.JSONDecodeError:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "无效的JSON数据",
                    "data": None
                })
                return
            
            action = request_data.get('action')
            stream_key = request_data.get('stream_key')
            
            if not action:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少action参数",
                    "data": None
                })
                return
            
            # 处理不同的控制动作
            if action == 'status_check':
                if stream_key:
                    status = await self._check_stream_status(
                        stream_key, 
                        self.stream_sources[stream_key]['hls_url']
                    )
                    self.write({
                        "code": 0,
                        "message": "状态检查完成",
                        "data": {
                            "stream_key": stream_key,
                            "status": status
                        }
                    })
                else:
                    # 检查所有流
                    all_status = {}
                    for key in self.stream_sources.keys():
                        all_status[key] = await self._check_stream_status(
                            key, 
                            self.stream_sources[key]['hls_url']
                        )
                    
                    self.write({
                        "code": 0,
                        "message": "全部状态检查完成",
                        "data": {
                            "all_streams": all_status
                        }
                    })
            else:
                self.write({
                    "code": 400,
                    "message": f"不支持的操作: {action}",
                    "data": None
                })
                
        except Exception as e:
            self.logger.error(f"处理直播控制请求失败: {str(e)}")
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"处理请求失败: {str(e)}",
                "data": None
            })