import tornado.web
import json
import logging

logger = logging.getLogger('DroneStatusHandler')

class DroneStatusHandler(tornado.web.RequestHandler):
    """
    无人机状态处理器，用于获取设备的实时状态信息
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        logger.info("【日志】设置CORS响应头")
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config, device_state_service):
        """初始化处理器，注入配置和服务"""
        logger.info("【日志】初始化DroneStatusHandler")
        self.config = config
        self.logger = logger
        self.device_state_service = device_state_service
        logger.info(f"【日志】服务注入完成: device_state_service")

    def options(self):
        """处理OPTIONS预检请求"""
        logger.info("【日志】接收到OPTIONS预检请求")
        self.set_status(204)
        self.finish()

    async def get(self):
        """处理GET请求，获取设备状态"""
        try:
            self.logger.info("【日志】=====================================")
            self.logger.info("【日志】接收到获取设备状态请求")
            self.logger.info(f"【日志】请求方法: {self.request.method}")
            self.logger.info(f"【日志】请求URL: {self.request.uri}")
            self.logger.info(f"【日志】请求头: {dict(self.request.headers)}")
            
            # 设置默认设备序列号
            device_sn = "1581F6QAD247Q00GH062"
            self.logger.info(f"【日志】使用默认设备序列号: {device_sn}")
            
            # 调用设备状态服务获取状态
            self.logger.info("【日志】开始获取设备状态")
            result = await self.device_state_service.get_device_state(device_sn)
            
            # 记录结果
            if isinstance(result, dict) and "code" in result:
                self.logger.info(f"【日志】设备状态获取结果: code={result['code']}")
            else:
                self.logger.warning(f"【日志】设备状态获取结果格式异常: {type(result)}")
            
            # 返回响应
            self.write(result)
            self.logger.info(f"【日志】返回响应: {json.dumps(result, ensure_ascii=False)[:200]}...")
            self.logger.info("【日志】=====================================")
            
        except Exception as e:
            self.logger.error(f"【日志】处理获取设备状态请求失败: {str(e)}", exc_info=True)
            self.set_status(500)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": None
            }
            self.write(response)
            self.logger.error(f"【日志】返回500错误响应: {json.dumps(response, ensure_ascii=False)}") 