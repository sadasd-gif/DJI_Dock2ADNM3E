import tornado.websocket
import json
import logging
import time
import asyncio
from tornado.ioloop import IOLoop

logger = logging.getLogger('GNSSWebSocketHandler')

class GNSSWebSocketHandler(tornado.websocket.WebSocketHandler):
    """
    WebSocket处理器，用于实时推送GNSS位置信息
    """
    
    # 保存所有活跃的WebSocket连接
    active_connections = set()
    
    # GNSS服务实例
    gnss_service = None
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        
    def check_origin(self, origin):
        """允许跨域WebSocket连接"""
        return True
        
    def initialize(self, config, gnss_service):
        """初始化处理器，注入配置和服务"""
        self.config = config
        self.gnss_service = gnss_service
        self.logger = logging.getLogger('GNSSWebSocketHandler')
        self.logger.info("【日志】GNSSWebSocketHandler初始化完成")
        
        # 设置全局GNSS服务实例
        GNSSWebSocketHandler.gnss_service = gnss_service
        
    def open(self):
        """处理WebSocket连接打开"""
        self.logger.info("【日志】GNSS WebSocket连接已打开")
        GNSSWebSocketHandler.active_connections.add(self)
        self.logger.info(f"【日志】当前活跃连接数: {len(GNSSWebSocketHandler.active_connections)}")
        
    def on_close(self):
        """处理WebSocket连接关闭"""
        self.logger.info("【日志】GNSS WebSocket连接已关闭")
        GNSSWebSocketHandler.active_connections.remove(self)
        self.logger.info(f"【日志】当前活跃连接数: {len(GNSSWebSocketHandler.active_connections)}")
        
        # 如果没有活跃连接，停止GNSS服务
        if len(GNSSWebSocketHandler.active_connections) == 0 and GNSSWebSocketHandler.gnss_service:
            if GNSSWebSocketHandler.gnss_service.is_active():
                GNSSWebSocketHandler.gnss_service.stop()
            
    def on_message(self, message):
        """处理接收到的消息"""
        try:
            self.logger.info(f"【日志】接收到消息: {message}")
            data = json.loads(message)
            
            # 处理开启GNSS请求
            if data.get("action") == "start_gnss":
                self.logger.info("【日志】接收到开启GNSS请求")
                
                # 启动GNSS服务
                port = data.get("port", "COM3")  # 可以从前端传入端口号
                baudrate = data.get("baudrate", 460800)  # 可以从前端传入波特率
                simulation = data.get("simulation", True)  # 是否使用模拟数据
                
                self.start_gnss_service(port, baudrate, simulation)
                
            # 处理停止GNSS请求
            elif data.get("action") == "stop_gnss":
                self.logger.info("【日志】接收到停止GNSS请求")
                self.stop_gnss_service()
                
            # 处理心跳包
            elif data.get("action") == "heartbeat":
                self.write_message({"type": "heartbeat", "timestamp": time.time()})
                
        except json.JSONDecodeError:
            self.logger.error("【日志】无效的JSON消息")
            self.write_message({"error": "无效的JSON消息"})
        except Exception as e:
            self.logger.error(f"【日志】处理消息失败: {str(e)}")
            self.write_message({"error": f"处理消息失败: {str(e)}"})
    
    def start_gnss_service(self, port=None, baudrate=None, simulation=True):
        """启动GNSS服务"""
        if not GNSSWebSocketHandler.gnss_service:
            self.logger.error("【日志】GNSS服务未初始化")
            self.write_message({"error": "GNSS服务未初始化"})
            return
            
        if GNSSWebSocketHandler.gnss_service.is_active():
            self.logger.info("【日志】GNSS服务已在运行中")
            self.write_message({"type": "gnss_status", "status": "running"})
            return
            
        # 设置模拟模式
        GNSSWebSocketHandler.gnss_service.simulation_mode = simulation
        self.logger.info(f"【日志】GNSS服务模拟模式: {simulation}")
            
        # 注册位置更新回调
        GNSSWebSocketHandler.gnss_service.register_callback(self.on_position_update)
        
        # 异步启动GNSS服务
        IOLoop.current().add_callback(self._start_gnss_async, port, baudrate)
    
    async def _start_gnss_async(self, port=None, baudrate=None):
        """异步启动GNSS服务"""
        try:
            result = await GNSSWebSocketHandler.gnss_service.start(port, baudrate)
            if result:
                self.logger.info("【日志】GNSS服务启动成功")
                self.broadcast_message({"type": "gnss_status", "status": "started"})
            else:
                self.logger.error("【日志】GNSS服务启动失败")
                self.broadcast_message({"type": "gnss_status", "status": "error", "message": "启动失败"})
        except Exception as e:
            self.logger.error(f"【日志】启动GNSS服务异常: {str(e)}")
            self.broadcast_message({"type": "gnss_status", "status": "error", "message": str(e)})
    
    def stop_gnss_service(self):
        """停止GNSS服务"""
        if not GNSSWebSocketHandler.gnss_service:
            self.logger.error("【日志】GNSS服务未初始化")
            self.write_message({"error": "GNSS服务未初始化"})
            return
            
        if not GNSSWebSocketHandler.gnss_service.is_active():
            self.logger.info("【日志】GNSS服务未在运行")
            self.write_message({"type": "gnss_status", "status": "stopped"})
            return
            
        # 取消注册位置更新回调
        GNSSWebSocketHandler.gnss_service.unregister_callback(self.on_position_update)
        
        # 停止GNSS服务
        result = GNSSWebSocketHandler.gnss_service.stop()
        
        if result:
            self.logger.info("【日志】GNSS服务停止成功")
            self.broadcast_message({"type": "gnss_status", "status": "stopped"})
        else:
            self.logger.error("【日志】GNSS服务停止失败")
            self.broadcast_message({"type": "gnss_status", "status": "error", "message": "停止失败"})
    
    def on_position_update(self, position_data):
        """处理位置更新回调"""
        if position_data:
            self.broadcast_message({
                "type": "gnss_position",
                "data": position_data
            })
    
    @classmethod
    def broadcast_message(cls, message):
        """向所有活跃连接广播消息"""
        for connection in cls.active_connections:
            try:
                connection.write_message(message)
            except Exception as e:
                logger.error(f"【日志】广播消息失败: {str(e)}") 