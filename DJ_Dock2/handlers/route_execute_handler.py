import tornado.web
import json
import logging
from handlers.location_websocket_handler import LocationWebSocketHandler

logger = logging.getLogger('RouteExecuteHandler')

class RouteExecuteHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        logger.info("【日志】设置CORS响应头")
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'POST, OPTIONS')

    def initialize(self, config, wayline_list_service, flight_task_service, device_state_service=None):
        """初始化Handler，注入配置和服务"""
        logger.info("【日志】初始化RouteExecuteHandler")
        self.config = config
        self.logger = logger
        self.wayline_list_service = wayline_list_service
        self.flight_task_service = flight_task_service
        self.device_state_service = device_state_service
        logger.info(f"【日志】服务注入完成: wayline_list_service和flight_task_service")
        if device_state_service:
            logger.info(f"【日志】设备状态服务注入完成: device_state_service")

    def options(self):
        """处理OPTIONS预检请求"""
        logger.info("【日志】接收到OPTIONS预检请求")
        self.set_status(204)
        self.finish()

    async def post(self):
        """处理POST请求，执行指定航线"""
        try:
            self.logger.info("【日志】=====================================")
            self.logger.info("【日志】接收到执行航线请求")
            self.logger.info(f"【日志】请求方法: {self.request.method}")
            self.logger.info(f"【日志】请求URL: {self.request.uri}")
            self.logger.info(f"【日志】请求头: {dict(self.request.headers)}")
            self.logger.info(f"【日志】请求体原始数据: {self.request.body.decode('utf-8')}")
            
            # 解析请求体
            try:
                self.logger.info("【日志】开始解析请求体JSON数据")
                request_data = json.loads(self.request.body)
                route_id = request_data.get("routeId")
                self.logger.info(f"【日志】请求体: {json.dumps(request_data, ensure_ascii=False)}")
                self.logger.info(f"【日志】提取的航线ID: {route_id}")
                
                if not route_id:
                    self.logger.error("【日志】请求中未提供航线ID")
                    self.set_status(400)
                    response = {
                        "code": 400,
                        "message": "请求中未提供航线ID",
                        "data": None
                    }
                    self.write(response)
                    self.logger.info(f"【日志】返回400错误响应: {json.dumps(response, ensure_ascii=False)}")
                    return
                    
            except json.JSONDecodeError as je:
                self.logger.error(f"【日志】解析请求体失败: {str(je)}")
                self.logger.error(f"【日志】原始请求体: {self.request.body}")
                self.set_status(400)
                response = {
                    "code": 400,
                    "message": f"无效的请求体格式: {str(je)}",
                    "data": None
                }
                self.write(response)
                self.logger.info(f"【日志】返回400错误响应: {json.dumps(response, ensure_ascii=False)}")
                return
                
            # 获取航线列表以查找航线名称
            self.logger.info("【日志】开始获取航线列表以查找航线信息")
            self.logger.info(f"【日志】调用wayline_list_service.get_wayline_list()方法")
            wayline_list_result = self.wayline_list_service.get_wayline_list()
            
            if not wayline_list_result["success"]:
                self.logger.error(f"【日志】获取航线列表失败: {wayline_list_result['message']}")
                self.set_status(500)
                response = {
                    "code": wayline_list_result["code"],
                    "message": f"获取航线列表失败: {wayline_list_result['message']}",
                    "data": None
                }
                self.write(response)
                self.logger.info(f"【日志】返回500错误响应: {json.dumps(response, ensure_ascii=False)}")
                return
            
            self.logger.info(f"【日志】成功获取航线列表，共{len(wayline_list_result['data']['list'])}条航线")
            self.logger.info(f"【日志】航线列表: {json.dumps(wayline_list_result['data']['list'], ensure_ascii=False)}")
                
            # 在航线列表中查找指定航线
            self.logger.info(f"【日志】在航线列表中查找ID为{route_id}的航线")
            wayline_name = None
            for wayline in wayline_list_result["data"]["list"]:
                self.logger.info(f"【日志】检查航线: id={wayline.get('id')}, name={wayline.get('name')}")
                if wayline.get("id") == route_id:
                    wayline_name = wayline.get("name")
                    self.logger.info(f"【日志】找到匹配的航线: id={route_id}, name={wayline_name}")
                    break
                    
            if not wayline_name:
                self.logger.error(f"【日志】在航线列表中未找到ID为{route_id}的航线")
                self.logger.info("【日志】可用的航线ID列表:")
                for wayline in wayline_list_result["data"]["list"]:
                    self.logger.info(f"【日志】  - {wayline.get('id')}: {wayline.get('name')}")
                
                self.set_status(404)
                response = {
                    "code": 404,
                    "message": f"航线不存在: ID={route_id}",
                    "data": None
                }
                self.write(response)
                self.logger.info(f"【日志】返回404错误响应: {json.dumps(response, ensure_ascii=False)}")
                return
                
            self.logger.info(f"【日志】找到航线信息: ID={route_id}, 名称={wayline_name}")
            
            # 创建飞行任务
            self.logger.info(f"【日志】开始创建航线飞行任务: ID={route_id}, 名称={wayline_name}")
            self.logger.info(f"【日志】调用flight_task_service.create_flight_task()方法")
            result = self.flight_task_service.create_flight_task(route_id, wayline_name)
            
            # 记录详细结果
            self.logger.info(f"【日志】创建航线飞行任务结果: code={result['code']}, message={result['message']}")
            self.logger.info(f"【日志】完整结果: {json.dumps(result, ensure_ascii=False)}")
            if result['code'] == 0 and result.get('data') and result['data'].get('task_uuid'):
                self.logger.info(f"【日志】任务创建成功，任务UUID: {result['data']['task_uuid']}")
                
                # 开始轮询设备状态
                self.logger.info("【日志】开始轮询设备状态")
                LocationWebSocketHandler.start_polling()
                
                # 添加WebSocket连接信息到响应中
                result['data']['websocket_url'] = f"ws://{self.request.host}/api/location/ws"
                self.logger.info(f"【日志】添加WebSocket连接信息: {result['data']['websocket_url']}")
                
            else:
                self.logger.warning(f"【日志】任务可能未成功创建，详细结果: {json.dumps(result, ensure_ascii=False)}")
            
            # 直接使用返回的结果，不做额外处理
            self.logger.info(f"【日志】创建航线飞行任务结果: code={result['code']}")
            self.write(result)
            self.logger.info(f"【日志】返回响应: {json.dumps(result, ensure_ascii=False)}")
            self.logger.info("【日志】=====================================")
            
        except Exception as e:
            self.logger.error(f"【日志】处理执行航线请求失败: {str(e)}", exc_info=True)
            self.set_status(500)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": None
            }
            self.write(response)
            self.logger.error(f"【日志】返回500错误响应: {json.dumps(response, ensure_ascii=False)}") 