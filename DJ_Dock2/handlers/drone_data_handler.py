#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
无人机数据WebSocket处理器
实时推送无人机数据到前端
"""

import tornado.web
import tornado.websocket
import tornado.ioloop
import logging
import json
from services.drone_data_service import get_drone_data_service

logger = logging.getLogger(__name__)


class DroneDataWebSocketHandler(tornado.websocket.WebSocketHandler):
    """无人机数据WebSocket处理器"""
    
    clients = set()
    io_loop = None  # 类变量：保存主IOLoop引用
    
    def initialize(self, config):
        self.config = config
        self.drone_service = get_drone_data_service()
        
        # 在第一个连接时保存IOLoop引用
        if DroneDataWebSocketHandler.io_loop is None:
            DroneDataWebSocketHandler.io_loop = tornado.ioloop.IOLoop.current()
            logger.info(f"💾 [WebSocket] 保存IOLoop引用: {DroneDataWebSocketHandler.io_loop}")
    
    def check_origin(self, origin):
        """允许跨域"""
        return True
    
    def open(self):
        """WebSocket连接建立"""
        DroneDataWebSocketHandler.clients.add(self)
        logger.info("=" * 80)
        logger.info(f"🌐 [WebSocket] 前端连接建立")
        logger.info(f"   当前连接数: {len(DroneDataWebSocketHandler.clients)}")
        logger.info(f"   客户端地址: {self.request.remote_ip}")
        logger.info("=" * 80)
        
        # 启动无人机数据服务
        if not self.drone_service.is_connected():
            logger.info("🚀 [WebSocket] 启动无人机数据服务...")
            self.drone_service.start()
        else:
            logger.info("✓ [WebSocket] 无人机数据服务已在运行中")
        
        # 添加数据回调
        logger.info("📝 [WebSocket] 注册数据回调函数")
        self.drone_service.add_callback(self.on_drone_data)
        
        # 发送连接成功消息
        logger.info("📤 [WebSocket] 发送连接成功消息到前端")
        self.write_message(json.dumps({
            "type": "connected",
            "message": "无人机数据连接已建立"
        }))
        logger.info("✓ [WebSocket] WebSocket初始化完成")
    
    def on_drone_data(self, data):
        """无人机数据回调 - 广播到所有客户端"""
        try:
            logger.info("📡 [WebSocket回调] 收到无人机数据，准备广播到所有客户端")
            logger.info(f"   数据: 纬度={data.get('latitude')}, 经度={data.get('longitude')}, 高度={data.get('altitude')}m")
            logger.info(f"   当前客户端数: {len(DroneDataWebSocketHandler.clients)}")
            
            message = {
                "type": "drone_data",
                "data": data
            }
            message_json = json.dumps(message)
            
            # 广播到所有连接的客户端
            success_count = 0
            for client in DroneDataWebSocketHandler.clients:
                try:
                    tornado.ioloop.IOLoop.current().add_callback(
                        client.write_message, message_json
                    )
                    success_count += 1
                except Exception as e:
                    logger.error(f"✗ 发送到客户端失败: {e}")
            
            logger.info(f"✓ [WebSocket回调] 数据已广播到 {success_count}/{len(DroneDataWebSocketHandler.clients)} 个客户端")
        except Exception as e:
            logger.error(f"✗ [WebSocket回调] 广播无人机数据失败: {e}")
    
    def on_message(self, message):
        """接收客户端消息"""
        try:
            data = json.loads(message)
            msg_type = data.get("type")
            
            if msg_type == "ping":
                # 心跳响应
                self.write_message(json.dumps({"type": "pong"}))
            elif msg_type == "get_status":
                # 获取当前状态
                latest_data = self.drone_service.get_latest_data()
                self.write_message(json.dumps({
                    "type": "status",
                    "connected": self.drone_service.is_connected(),
                    "data": latest_data
                }))
        except Exception as e:
            logger.error(f"处理客户端消息失败: {e}")
    
    def on_close(self):
        """WebSocket连接关闭"""
        DroneDataWebSocketHandler.clients.discard(self)
        self.drone_service.remove_callback(self.on_drone_data)
        logger.info("=" * 80)
        logger.info(f"🔌 [WebSocket] 前端连接关闭")
        logger.info(f"   当前连接数: {len(DroneDataWebSocketHandler.clients)}")
        logger.info("=" * 80)
        
        # 如果没有客户端连接，停止服务
        if len(DroneDataWebSocketHandler.clients) == 0:
            logger.info("⏹️  [WebSocket] 所有客户端已断开，停止无人机数据服务")
            self.drone_service.stop()
    
    @classmethod
    def broadcast(cls, message):
        """广播消息到所有客户端（线程安全）"""
        logger.info(f"📡 [broadcast] 开始广播，客户端数: {len(cls.clients)}")
        
        # 检查是否有保存的IOLoop引用
        if cls.io_loop is None:
            logger.error("   ✗ [broadcast] IOLoop引用未初始化！")
            return
        
        logger.info(f"   [broadcast] 使用保存的IOLoop: {cls.io_loop}")
        
        def send_to_client(client, msg, index, total):
            """在IOLoop线程中发送消息"""
            try:
                logger.info(f"   [broadcast-callback] 发送到客户端 {index}/{total}")
                client.write_message(msg)
                logger.info(f"   ✓ [broadcast-callback] 客户端 {index} 发送成功")
            except Exception as e:
                logger.error(f"   ✗ [broadcast-callback] 客户端 {index} 发送失败: {e}", exc_info=True)
        
        # 使用保存的IOLoop引用，确保在正确的线程中执行
        for i, client in enumerate(cls.clients, 1):
            try:
                cls.io_loop.add_callback(send_to_client, client, message, i, len(cls.clients))
                logger.info(f"   [broadcast] 客户端 {i} 回调已添加到IOLoop")
            except Exception as e:
                logger.error(f"   ✗ [broadcast] 添加回调失败 {i}: {e}")
        
        logger.info(f"✓ [broadcast] 广播任务已提交到IOLoop")
    
    @classmethod
    def broadcast_waypoint_reached(cls, waypoint_index):
        """广播航点到达通知"""
        message = json.dumps({
            "type": "waypoint_reached",
            "waypoint_index": waypoint_index
        })
        cls.broadcast(message)
        logger.info(f"✓ 广播航点到达通知: 航点 {waypoint_index}")
    
    @classmethod
    def broadcast_waypoint_photo(cls, waypoint_index, photo_url):
        """广播航点照片通知"""
        logger.info("=" * 80)
        logger.info(f"📸 [广播] 准备广播航点照片通知")
        logger.info(f"   航点索引: {waypoint_index}")
        logger.info(f"   照片URL: {photo_url}")
        logger.info(f"   接收客户端数: {len(cls.clients)}")
        message = json.dumps({
            "type": "waypoint_photo",
            "waypoint_index": waypoint_index,
            "photo_url": photo_url
        })
        cls.broadcast(message)
        logger.info(f"✓ [广播] 航点照片通知已发送到所有客户端")
        logger.info("=" * 80)

    
    @classmethod
    def broadcast_photo_uploaded(cls, photo_info):
        """广播照片上传通知"""
        logger.info("=" * 80)
        logger.info(f"📸 [广播] 准备广播照片上传通知")
        logger.info(f"   文件名: {photo_info.get('filename')}")
        logger.info(f"   匹配状态: {'已匹配' if photo_info.get('matched') else '未匹配'}")
        if photo_info.get('matched'):
            logger.info(f"   航点索引: {photo_info.get('waypoint_index')}")
            logger.info(f"   图斑ID: {photo_info.get('spot_code')}")
            logger.info(f"   聚类ID: {photo_info.get('cluster_id')}")
        logger.info(f"   接收客户端数: {len(cls.clients)}")
        
        message = json.dumps({
            "type": "photo_uploaded",
            "photo": {
                "filename": photo_info.get('filename'),
                "url": photo_info.get('url'),
                "size": photo_info.get('size'),
                "matched": photo_info.get('matched', False),
                "waypoint_index": photo_info.get('waypoint_index'),
                "spot_code": photo_info.get('spot_code'),
                "cluster_id": photo_info.get('cluster_id'),
                "distance": photo_info.get('distance'),
                "gps": photo_info.get('gps'),
                "timestamp": photo_info.get('timestamp')
            }
        })
        cls.broadcast(message)
        logger.info(f"✓ [广播] 照片上传通知已发送到所有客户端")
        logger.info("=" * 80)
