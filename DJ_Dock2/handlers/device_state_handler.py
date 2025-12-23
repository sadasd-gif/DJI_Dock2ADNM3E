import tornado.web
import json
import logging

logger = logging.getLogger('DeviceStateHandler')

class DeviceStateHandler(tornado.web.RequestHandler):
    """
    处理获取设备状态的请求
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config, device_state_service):
        """初始化Handler，注入配置和服务"""
        self.config = config
        self.logger = logging.getLogger('DeviceStateHandler')
        self.device_state_service = device_state_service
        self.logger.info("【日志】DeviceStateHandler初始化完成")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.info("【日志】处理OPTIONS预检请求")

    async def get(self):
        """处理GET请求，获取设备状态"""
        try:
            self.logger.info("【日志】=====================================")
            self.logger.info("【日志】接收到获取设备状态请求")
            self.logger.info(f"【日志】请求方法: {self.request.method}")
            self.logger.info(f"【日志】请求URL: {self.request.uri}")
            self.logger.info(f"【日志】请求头: {dict(self.request.headers)}")
            
            # 获取查询参数
            device_sn = self.get_query_argument('device_sn', None)
            self.logger.info(f"【日志】设备序列号: {device_sn}")
            
            # 获取设备状态
            self.logger.info("【日志】开始获取设备状态")
            result = await self.device_state_service.get_device_state(device_sn=device_sn)
            self.logger.info(f"【日志】获取设备状态结果: {json.dumps(result, ensure_ascii=False)[:200]}...")
            
            # 构建响应数据
            if 'code' in result and result['code'] != 0:
                # 如果API返回错误码
                response = {
                    "code": result.get('code', 500),
                    "message": result.get('message', '获取设备状态失败'),
                    "data": result
                }
                self.set_status(200)  # 仍然返回200，但包含错误信息
            else:
                # 成功获取设备状态
                response = {
                    "code": 0,
                    "message": "成功获取设备状态",
                    "data": result
                }
            
            self.logger.info(f"【日志】发送给前端的响应数据: {json.dumps(response, ensure_ascii=False)[:200]}...")
            self.write(response)
            self.logger.info("【日志】响应已成功发送到前端")
            self.logger.info("【日志】=====================================")
            
        except Exception as e:
            self.logger.error(f"【日志】处理获取设备状态请求失败: {str(e)}", exc_info=True)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": {}
            }
            self.logger.info(f"【日志】发送给前端的异常响应数据: {json.dumps(response, ensure_ascii=False)}")
            self.set_status(500)
            self.write(response)
            self.logger.info("【日志】异常响应已发送到前端") 