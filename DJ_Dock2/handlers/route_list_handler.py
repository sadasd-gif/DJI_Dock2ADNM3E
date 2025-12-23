import tornado.web
import logging
import json
import os
from services.wayline_list_service import WaylineListService

logger = logging.getLogger('RouteListHandler')

class RouteListHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config):
        """初始化Handler，注入配置"""
        self.config = config
        self.logger = logger
        self.wayline_list_service = WaylineListService(config)
        self.route_map_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp", "route_map.json")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    def update_route_mapping(self, routes):
        """更新航线映射表"""
        try:
            # 创建简单的ID到name的映射
            route_map = {}
            
            # 遍历新的航线列表，提取ID和name
            for route in routes:
                route_id = route.get("id") or route.get("route_uuid")
                route_name = route.get("name")
                
                if route_id and route_name:
                    route_map[route_id] = route_name
            
            # 保存到文件
            route_map_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp", "route_map.json")
            with open(route_map_path, 'w', encoding='utf-8') as f:
                json.dump(route_map, f, ensure_ascii=False, indent=2)
            
            self.logger.info(f"成功更新航线ID到name映射表，共{len(route_map)}条记录")
            return True
        except Exception as e:
            self.logger.error(f"更新航线映射表失败: {str(e)}", exc_info=True)
            return False

    async def get(self):
        """处理GET请求，获取航线列表"""
        try:
            self.logger.info("接收到获取航线列表请求")
            self.logger.info(f"请求方法: {self.request.method}")
            self.logger.info(f"请求URL: {self.request.uri}")
            self.logger.info(f"请求头: {dict(self.request.headers)}")
            
            # 从URL参数获取项目UUID和用户Token（可选）
            project_uuid = self.get_query_argument("projectUuid", None)
            user_token = self.get_query_argument("userToken", None)
            
            self.logger.info(f"请求参数 - 项目UUID: {project_uuid or '使用默认值'}")
            if user_token:
                self.logger.info(f"请求参数 - 用户Token前10个字符: {user_token[:10]}...")
            else:
                self.logger.info("请求参数 - 用户Token: 使用默认值")
            
            # 调用服务获取航线列表
            result = self.wayline_list_service.get_wayline_list(project_uuid, user_token)
            
            # 处理结果
            if result["success"]:
                self.logger.info(f"成功获取航线列表，共{len(result['data']['list'])}条记录")
                
                # 更新航线映射表
                if 'data' in result and 'list' in result['data']:
                    self.update_route_mapping(result['data']['list'])
                
                response = {
                    "code": result["code"],
                    "message": result["message"],
                    "data": result["data"]
                }
                self.logger.info(f"发送给前端的响应数据: {json.dumps(response, ensure_ascii=False, indent=2)}")
                self.write(response)
                self.logger.info("响应已成功发送到前端")
            else:
                self.logger.warning(f"获取航线列表失败: {result['message']}")
                response = {
                    "code": result["code"],
                    "message": result["message"],
                    "data": result["data"]
                }
                self.logger.info(f"发送给前端的错误响应数据: {json.dumps(response, ensure_ascii=False, indent=2)}")
                self.set_status(500)
                self.write(response)
                self.logger.info("错误响应已发送到前端")
                
        except Exception as e:
            self.logger.error(f"处理获取航线列表请求失败: {str(e)}", exc_info=True)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": {"list": []}
            }
            self.logger.info(f"发送给前端的异常响应数据: {json.dumps(response, ensure_ascii=False, indent=2)}")
            self.set_status(500)
            self.write(response)
            self.logger.info("异常响应已发送到前端") 