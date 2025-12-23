import requests
import json
import logging


class FlightTaskService:
    """
    服务类，负责创建航线飞行任务
    """
    
    def __init__(self, config):
        """
        初始化服务
        
        Args:
            config: 应用配置对象
        """
        self.config = config
        self.logger = logging.getLogger('FlightTaskService')
        self.api_base_url = "https://es-flight-api-cn.djigate.com"
        self.media_service = None  # 将在外部设置
        self.logger.info("【日志】FlightTaskService初始化完成，API基础URL: %s", self.api_base_url)
        
    def set_media_service(self, media_service):
        """设置媒体服务实例"""
        self.media_service = media_service
        self.logger.info("【日志】已设置媒体服务实例: %s", media_service.__class__.__name__)
        
    def create_flight_task(self, wayline_id, wayline_name, project_uuid=None, user_token=None):
        """
        创建航线飞行任务
        
        Args:
            wayline_id: 航线UUID
            wayline_name: 航线名称
            project_uuid: 项目UUID，如果为None则使用配置中的默认值
            user_token: 用户Token，如果为None则使用配置中的默认值
            
        Returns:
            dict: 包含请求结果的字典
        """
        try:
            self.logger.info("【日志】========================================")
            self.logger.info("【日志】开始创建航线飞行任务流程")
            self.logger.info("【日志】航线ID: %s", wayline_id)
            self.logger.info("【日志】航线名称: %s", wayline_name)
            
            # 检查是否为默认值，如果是则替换为配置中的正确值
            if project_uuid == "default_project":
                self.logger.info("【日志】检测到默认项目UUID: %s，将替换为配置中的值: %s", 
                                project_uuid, self.config.PROJECT_UUID)
                project_uuid = None  # 设为None以使用配置值
                
            if user_token == "default_token":
                self.logger.info("【日志】检测到默认用户Token: default_token，将替换为配置中的值")
                user_token = None  # 设为None以使用配置值
            
            # 使用传入的值或配置中的默认值
            project_uuid = project_uuid or self.config.PROJECT_UUID
            user_token = user_token or self.config.DJI_API_USER_TOKEN
            
            self.logger.info("【日志】开始创建航线飞行任务，航线ID: %s, 航线名称: %s", wayline_id, wayline_name)
            self.logger.info("【日志】使用项目UUID: %s", project_uuid)
            if user_token:
                self.logger.info("【日志】使用用户Token的前10个字符: %s...", user_token[:10] if user_token else '无')
            else:
                self.logger.info("【日志】警告: 未提供用户Token")
            
            # 构建请求体
            self.logger.info("【日志】开始构建请求体")
            request_body = {
                "name": wayline_name,
                "sn": "7CTXN3C00B07XL",
                "time_zone": "Asia/Beijing",
                "wayline_uuid": wayline_id,
                "rth_altitude": 110,
                "rth_mode": "preset",
                "wayline_precision_type": "rtk",
                "out_of_control_action_in_flight": "return_home",
                "resumable_status": "manual",
                "task_type": "immediate"
            }
            
            request_body_json = json.dumps(request_body, ensure_ascii=False)
            self.logger.info("【日志】请求体JSON: %s", request_body_json)
            
            # 设置请求头
            self.logger.info("【日志】设置请求头")
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'Content-Type': 'application/json',
                'X-User-Token': user_token
            }
            
            # 记录请求头(隐藏敏感信息)
            headers_log = headers.copy()
            if user_token:
                headers_log['X-User-Token'] = user_token[:10] + '...'
            self.logger.info("【日志】请求头: %s", headers_log)
            
            # 发送POST请求
            url = f"{self.api_base_url}/openapi/v0.1/flight-task"
            self.logger.info("【日志】发送POST请求到: %s", url)
            self.logger.info("【日志】请求头: %s", headers_log)
            
            self.logger.info("【日志】开始发送请求...")
            try:
                response = requests.post(
                    url,
                    headers=headers,
                    data=request_body_json,
                    timeout=60  # 设置超时时间为60秒
                )
                self.logger.info("【日志】请求已发送，等待响应...")
            except requests.exceptions.RequestException as req_err:
                self.logger.error("【日志】发送请求时发生网络错误: %s", str(req_err), exc_info=True)
                return {
                    "code": 500,
                    "message": f"网络请求错误: {str(req_err)}",
                    "data": None
                }
            
            # 解析响应
            status_code = response.status_code
            response_text = response.text
            
            self.logger.info("【日志】创建航线飞行任务响应状态码: %s", status_code)
            self.logger.info("【日志】创建航线飞行任务原始响应: %s", response_text)
            
            try:
                response_json = response.json()
                self.logger.info("【日志】成功解析创建航线飞行任务响应JSON: %s", json.dumps(response_json, ensure_ascii=False, indent=2))
                
                # 构建结果
                result = {
                    "code": response_json.get("code", 0),
                    "message": response_json.get("message", "success"),
                    "data": response_json.get("data")
                }
                
                # 如果请求成功并且返回了task_uuid，记录任务信息
                if status_code == 200 and response_json.get("code") == 0 and "data" in response_json and "task_uuid" in response_json["data"]:
                    task_uuid = response_json["data"]["task_uuid"]
                    self.logger.info("【日志】飞行任务创建成功，任务UUID: %s", task_uuid)
                    self.logger.info("【日志】记录任务信息: task_uuid=%s, name=%s, wayline_uuid=%s", task_uuid, wayline_name, wayline_id)
                    
                    # 如果媒体服务已设置，添加任务记录
                    if self.media_service:
                        self.logger.info("【日志】开始添加任务记录到媒体服务")
                        self.media_service.add_task_record(task_uuid, wayline_name, wayline_id)
                        self.logger.info("【日志】已添加任务记录")
                    else:
                        self.logger.warning("【日志】媒体服务未设置，跳过添加任务记录")
                else:
                    self.logger.warning("【日志】飞行任务可能未成功创建，状态码: %s, 响应码: %s", status_code, response_json.get('code'))
                    if "data" not in response_json or "task_uuid" not in response_json.get("data", {}):
                        self.logger.warning("【日志】响应中未包含task_uuid")
                
                self.logger.info("【日志】创建航线飞行任务结果: %s", json.dumps(result, ensure_ascii=False, indent=2))
                self.logger.info("【日志】========================================")
                return result
                
            except json.JSONDecodeError as je:
                self.logger.error("【日志】解析响应JSON失败: %s", str(je))
                self.logger.error("【日志】原始响应文本: %s", response_text)
                return {
                    "code": 500,
                    "message": f"解析响应失败: {str(je)}",
                    "data": None
                }
                
        except requests.RequestException as e:
            self.logger.error("【日志】创建航线飞行任务请求失败: %s", str(e), exc_info=True)
            return {
                "code": 500,
                "message": f"请求失败: {str(e)}",
                "data": None
            }
        except Exception as e:
            self.logger.error("【日志】创建航线飞行任务过程中发生异常: %s", str(e), exc_info=True)
            return {
                "code": 500,
                "message": f"服务器异常: {str(e)}",
                "data": None
            } 