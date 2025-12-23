import os
import json
import tornado.web
import logging
import uuid
from tornado.ioloop import IOLoop
# 不需要修改导入语句，因为我们已经在 app.py 中修改了 kmz_service 的初始化
from services.kmz_generator import KMZGeneratorService
from services.dji_workflow_service import DJIWorkflowService
from config import Config

logger = logging.getLogger('RouteHandler')


class RouteHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'POST, OPTIONS')

    def initialize(self, kmz_service, config):
        """初始化Handler，注入服务和配置"""
        self.kmz_service = kmz_service
        self.config = config
        self.logger = logger
        self.dji_workflow_service = DJIWorkflowService(config)

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    async def post(self):
        """处理POST请求，生成航线KMZ文件"""
        try:
            self.logger.info("接收到生成航线请求")

            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": str(e)
                })
                return

            # 验证请求参数
            start_point = data.get('startPoint')
            end_point = data.get('endPoint')
            route_name = data.get('routeName', '无人机航线')
            
            # 获取项目UUID和用户Token，如果请求中包含则使用请求中的值，否则使用配置中的默认值
            project_uuid = data.get('projectUuid', self.config.PROJECT_UUID)
            user_token = data.get('userToken', self.config.DJI_API_USER_TOKEN)

            self.logger.info(f"用户输入: start_point={start_point}, end_point={end_point}, route_name={route_name}")
            self.logger.info(f"项目UUID: {project_uuid}")

            # 验证坐标格式
            if not isinstance(start_point, dict) or 'longitude' not in start_point or 'latitude' not in start_point:
                self.logger.warning(f"起始点坐标格式错误: {start_point}")
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": "起始点坐标格式不正确，需要包含longitude和latitude字段"
                })
                return

            if not isinstance(end_point, dict) or 'longitude' not in end_point or 'latitude' not in end_point:
                self.logger.warning(f"终止点坐标格式错误: {end_point}")
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": "终止点坐标格式不正确，需要包含longitude和latitude字段"
                })
                return

            # 调用KMZ生成服务
            self.logger.info("调用 KMZGeneratorService.generate_kmz 开始")
            try:
                # 直接调用 generate_kmz，不再计算和传递 width 参数
                # shp_processor 中的 KMZGeneratorService.generate_kmz 会自行处理 width
                kmz_file, filename = await IOLoop.current().run_in_executor(
                    None, lambda: self.kmz_service.generate_kmz(route_name, start_point, end_point)
                )
                self.logger.info(f"KMZ 文件生成成功: {filename}, 路径: {kmz_file}")
                
                # 处理大疆工作流
                object_key = None
                if self.config.ENABLE_OSS_UPLOAD:
                    self.logger.info("开始执行大疆工作流")
                    try:
                        if not user_token:
                            self.logger.warning("用户Token为空，无法执行大疆工作流")
                            raise ValueError("用户Token为空")
                        
                        # 执行工作流，包括项目列表获取、添加用户到项目、获取项目设备信息、上传航线文件及通知完成
                        workflow_result = await self.dji_workflow_service.execute_workflow(
                            user_token=user_token,
                            file_path=kmz_file,
                            route_name=route_name
                        )
                        
                        if workflow_result.get("success"):
                            object_key = workflow_result.get("object_key")
                            notify_result = workflow_result.get("notify_result")
                            
                            if object_key:
                                self.logger.info(f"大疆工作流执行成功，object_key: {object_key}")
                                
                                if notify_result and not notify_result.get("success"):
                                    self.logger.warning(f"航线上传完成通知失败: {notify_result.get('message')}")
                            else:
                                self.logger.warning("大疆工作流执行成功，但未返回object_key")
                        else:
                            self.logger.warning(f"大疆工作流执行失败: {workflow_result.get('message')}")
                    except Exception as e:
                        self.logger.error(f"执行大疆工作流时发生错误: {str(e)}", exc_info=True)
                else:
                    self.logger.info("大疆工作流功能已禁用，跳过工作流步骤")
            except Exception as e:
                self.logger.error(f"KMZ 文件生成失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "status": "error",
                    "message": f"生成航线失败: {str(e)}"
                })
                return

            # 构建响应
            response_data = {
                "status": "success",
                "route": {
                    "name": route_name,  # 使用用户提供的航线名称
                    "file_url": f"{self.config.DRONE_API_BASE_URL}/api/route/download/{filename}"
                }
            }
            
            # 如果OSS上传成功，添加OSS对象信息
            if self.config.ENABLE_OSS_UPLOAD and object_key:
                response_data["route"]["oss_object_key"] = object_key
            
            # 返回文件下载链接
            self.logger.info(f"返回下载链接: {self.config.DRONE_API_BASE_URL}/api/route/download/{filename}")
            self.write(response_data)
            self.logger.info(f"航线生成成功: {route_name}")

        except tornado.web.HTTPError as he:
            self.set_status(he.status_code)
            self.write({
                "status": "error",
                "message": he.log_message
            })
            self.logger.error(f"HTTP错误: {he.status_code} - {he.log_message}")
        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"服务器内部错误: {str(e)}"
            })
            self.logger.error(f"生成航线失败: {str(e)}", exc_info=True)