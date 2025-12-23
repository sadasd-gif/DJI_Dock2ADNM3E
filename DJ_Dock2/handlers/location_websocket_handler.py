import tornado.websocket
import json
import logging
import asyncio
from tornado.ioloop import IOLoop

logger = logging.getLogger('LocationWebSocketHandler')

class LocationWebSocketHandler(tornado.websocket.WebSocketHandler):
    """
    WebSocket处理器，用于实时推送设备位置信息
    """
    
    # 保存所有活跃的WebSocket连接
    active_connections = set()
    
    # 轮询任务
    polling_task = None
    
    # 是否正在轮询
    is_polling = False
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        
    def check_origin(self, origin):
        """允许跨域WebSocket连接"""
        return True
        
    def initialize(self, config, device_state_service):
        """初始化处理器，注入配置和服务"""
        self.config = config
        self.device_state_service = device_state_service
        self.logger = logging.getLogger('LocationWebSocketHandler')
        self.logger.info("【日志】LocationWebSocketHandler初始化完成")
        
    def open(self):
        """处理WebSocket连接打开"""
        self.logger.info("【日志】WebSocket连接已打开")
        LocationWebSocketHandler.active_connections.add(self)
        self.logger.info(f"【日志】当前活跃连接数: {len(LocationWebSocketHandler.active_connections)}")
        
        # 如果是第一个连接，开始轮询
        if len(LocationWebSocketHandler.active_connections) == 1 and not LocationWebSocketHandler.is_polling:
            self.start_polling()
            
    def on_close(self):
        """处理WebSocket连接关闭"""
        self.logger.info("【日志】WebSocket连接已关闭")
        LocationWebSocketHandler.active_connections.remove(self)
        self.logger.info(f"【日志】当前活跃连接数: {len(LocationWebSocketHandler.active_connections)}")
        
        # 如果没有活跃连接，停止轮询
        if len(LocationWebSocketHandler.active_connections) == 0:
            self.stop_polling()
            
    def on_message(self, message):
        """处理接收到的消息"""
        try:
            self.logger.info(f"【日志】接收到消息: {message}")
            data = json.loads(message)
            
            # 处理开始轮询请求
            if data.get("action") == "start_polling":
                self.logger.info("【日志】接收到开始轮询请求")
                if not LocationWebSocketHandler.is_polling:
                    self.start_polling()
                self.write_message({"status": "polling_started"})
                
            # 处理停止轮询请求
            elif data.get("action") == "stop_polling":
                self.logger.info("【日志】接收到停止轮询请求")
                self.stop_polling()
                self.write_message({"status": "polling_stopped"})
                
        except json.JSONDecodeError:
            self.logger.error("【日志】无效的JSON消息")
            self.write_message({"error": "无效的JSON消息"})
        except Exception as e:
            self.logger.error(f"【日志】处理消息失败: {str(e)}")
            self.write_message({"error": f"处理消息失败: {str(e)}"})
            
    @classmethod
    def start_polling(cls):
        """开始轮询设备状态"""
        if cls.is_polling:
            return
            
        logger.info("【日志】开始轮询设备状态")
        cls.is_polling = True
        
        # 创建轮询任务
        cls.polling_task = IOLoop.current().add_callback(cls._polling_loop)
        
    @classmethod
    def stop_polling(cls):
        """停止轮询设备状态"""
        logger.info("【日志】停止轮询设备状态")
        cls.is_polling = False
        
    @classmethod
    async def _polling_loop(cls):
        """轮询设备状态的循环"""
        logger.info("【日志】轮询循环已启动")
        
        # 获取第一个连接的处理器实例，用于访问device_state_service
        if not cls.active_connections:
            logger.warning("【日志】没有活跃连接，停止轮询")
            cls.is_polling = False
            return
            
        handler_instance = next(iter(cls.active_connections))
        
        while cls.is_polling:
            try:
                # 获取设备状态
                logger.info("【日志】获取设备状态")
                result = await handler_instance.device_state_service.get_device_state()
                
                # 提取经纬度信息
                if result and isinstance(result, dict) and "data" in result:
                    device_state = result.get("data", {}).get("device_state", {})
                    latitude = device_state.get("latitude", 0)
                    longitude = device_state.get("longitude", 0)
                    height = device_state.get("height", 0)
                    
                    # 创建位置数据
                    location_data = {
                        "latitude": latitude,
                        "longitude": longitude,
                        "height": height,
                        "timestamp": IOLoop.current().time()
                    }
                    
                    # 广播位置数据
                    cls.broadcast_message({
                        "type": "location_update",
                        "data": location_data
                    })
                    
                    logger.info(f"【日志】广播位置数据: 经度={longitude}, 纬度={latitude}, 高度={height}")
                else:
                    logger.warning(f"【日志】未能从设备状态中提取位置数据: {result}")
                    
            except Exception as e:
                logger.error(f"【日志】轮询设备状态失败: {str(e)}")
                
            # 等待0.5秒
            await asyncio.sleep(0.5)
            
        logger.info("【日志】轮询循环已停止")
        
    @classmethod
    def broadcast_message(cls, message):
        """向所有活跃连接广播消息"""
        for connection in cls.active_connections:
            try:
                connection.write_message(message)
            except Exception as e:
                logger.error(f"【日志】广播消息失败: {str(e)}") 