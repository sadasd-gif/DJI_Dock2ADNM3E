import tornado.web
import logging
import json


class RouteTestHandler(tornado.web.RequestHandler):
    """
    路由测试处理器，用于测试DJI API连接
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
    
    def initialize(self, config):
        """初始化Handler，注入配置"""
        self.config = config
        self.logger = logging.getLogger('RouteTestHandler')
    
    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
    
    async def get(self):
        """处理GET请求，测试DJI API连接"""
        try:
            self.logger.info("接收到测试DJI API连接请求")
            self.logger.info(f"请求方法: {self.request.method}")
            self.logger.info(f"请求URL: {self.request.uri}")
            
            # 从URL参数获取项目UUID和用户Token
            project_uuid = self.get_query_argument("projectUuid", None)
            user_token = self.get_query_argument("userToken", None)
            
            self.logger.info(f"请求参数 - 项目UUID: {project_uuid}")
            if user_token:
                # 只记录Token的前10个字符，保护隐私
                self.logger.info(f"请求参数 - 用户Token前10个字符: {user_token[:10]}...")
            
            # 验证参数
            if not project_uuid:
                project_uuid = self.config.PROJECT_UUID
                self.logger.info(f"使用配置中的默认项目UUID: {project_uuid}")
            
            if not user_token:
                user_token = self.config.DJI_API_USER_TOKEN
                self.logger.info(f"使用配置中的默认用户Token前10个字符: {user_token[:10]}...")
            
            # 返回验证参数结果
            response = {
                "success": True,
                "message": "收到测试请求",
                "data": {
                    "project_uuid": project_uuid,
                    "user_token_prefix": user_token[:10] if user_token else None,
                    "config_project_uuid": self.config.PROJECT_UUID,
                    "config_user_token_prefix": self.config.DJI_API_USER_TOKEN[:10] if self.config.DJI_API_USER_TOKEN else None
                }
            }
            
            self.logger.info("返回测试结果")
            self.write(response)
            
        except Exception as e:
            self.logger.error(f"处理测试DJI API连接请求失败: {str(e)}", exc_info=True)
            response = {
                "success": False,
                "message": f"处理测试请求失败: {str(e)}"
            }
            self.set_status(500)
            self.write(response) 