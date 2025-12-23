import requests
import json
import logging
import os
from datetime import datetime


class FlightTaskMediaService:
    """
    服务类，负责获取飞行任务产生的媒体资源
    """
    
    def __init__(self, config):
        """
        初始化服务
        
        Args:
            config: 应用配置对象
        """
        self.config = config
        self.logger = logging.getLogger('FlightTaskMediaService')
        self.api_base_url = "https://es-flight-api-cn.djigate.com"
        
        # 设置持久化文件路径
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data')
        os.makedirs(self.data_dir, exist_ok=True)
        self.task_records_file = os.path.join(self.data_dir, 'task_records.json')
        self.logger.info(f"【日志】任务记录将保存到: {self.task_records_file}")
        
        # 存储任务记录，格式为 {task_uuid: {name: xxx, wayline_uuid: xxx, create_time: xxx}}
        self.task_records = {}
        # 默认的测试任务UUID
        self.default_task_uuid = "185afd0b-c01a-4c02-ab65-d319f22b5aa1"
        
        # 从文件加载记录
        self._load_records()
        
        self.logger.info("【日志】FlightTaskMediaService初始化完成，API基础URL: %s", self.api_base_url)
        
        # 添加一个默认的测试任务记录（如果不存在）
        if self.default_task_uuid not in self.task_records:
            self.add_task_record(
                self.default_task_uuid,
                "默认测试航线",
                "1280bab3-3b0d-4517-a53c-3257e48319e5"
            )
            self.logger.info("【日志】已添加默认测试任务记录: task_uuid=%s", self.default_task_uuid)
        
        # 添加指定的记录（如果不存在）
        specified_task_uuid = "60f7e502-e68d-4401-88e7-a173a2bbeb57"
        if specified_task_uuid not in self.task_records:
            self.add_task_record(
                specified_task_uuid,
                "wayline1234",
                "bf662012-a2ed-4159-b6b7-7c03029514d4"
            )
            self.logger.info("【日志】已添加指定任务记录: wayline1234, task_uuid=%s", specified_task_uuid)
    
    def _load_records(self):
        """从文件加载任务记录"""
        try:
            if os.path.exists(self.task_records_file):
                with open(self.task_records_file, 'r', encoding='utf-8') as f:
                    self.task_records = json.load(f)
                self.logger.info(f"【日志】从文件加载了{len(self.task_records)}条任务记录")
            else:
                self.logger.info("【日志】任务记录文件不存在，将创建新文件")
        except Exception as e:
            self.logger.error(f"【日志】加载任务记录失败: {str(e)}", exc_info=True)
            self.task_records = {}
    
    def _save_records(self):
        """保存任务记录到文件"""
        try:
            with open(self.task_records_file, 'w', encoding='utf-8') as f:
                json.dump(self.task_records, f, ensure_ascii=False, indent=2)
            self.logger.info(f"【日志】保存了{len(self.task_records)}条任务记录到文件")
        except Exception as e:
            self.logger.error(f"【日志】保存任务记录失败: {str(e)}", exc_info=True)
        
    def add_task_record(self, task_uuid, name, wayline_uuid):
        """
        添加任务记录
        
        Args:
            task_uuid: 任务UUID
            name: 航线名称
            wayline_uuid: 航线UUID
        """
        self.logger.info("【日志】添加任务记录: task_uuid=%s, name=%s, wayline_uuid=%s", task_uuid, name, wayline_uuid)
        self.task_records[task_uuid] = {
            "name": name,
            "wayline_uuid": wayline_uuid,
            "create_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self.logger.info("【日志】当前记录的任务数量: %d", len(self.task_records))
        self.logger.info("【日志】当前所有任务记录: %s", json.dumps(self.task_records, ensure_ascii=False))
        
        # 保存到文件
        self._save_records()
        
    def get_task_records(self):
        """
        获取所有任务记录
        
        Returns:
            list: 所有任务记录的列表
        """
        self.logger.info("【日志】获取所有任务记录，共%d条", len(self.task_records))
        records = []
        for task_uuid, info in self.task_records.items():
            record = {
                "task_uuid": task_uuid,
                "name": info["name"],
                "wayline_uuid": info["wayline_uuid"],
                "create_time": info["create_time"]
            }
            records.append(record)
            self.logger.debug("【日志】任务记录: %s", json.dumps(record, ensure_ascii=False))
        return records
        
    def get_media_resource(self, task_uuid=None, wayline_uuid=None, project_uuid=None, user_token=None):
        """
        获取飞行任务媒体资源
        
        Args:
            task_uuid: 任务UUID
            wayline_uuid: 航线UUID
            project_uuid: 项目UUID，如果为None则使用配置中的默认值
            user_token: 用户Token，如果为None则使用配置中的默认值
            
        Returns:
            dict: 包含请求结果的字典
        """
        try:
            self.logger.info("【日志】========================================")
            self.logger.info("【日志】开始获取飞行任务媒体资源流程")
            self.logger.info(f"【日志】传入参数: task_uuid={task_uuid}, wayline_uuid={wayline_uuid}")
            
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
            
            self.logger.info("【日志】使用项目UUID: %s", project_uuid)
            if user_token:
                self.logger.info("【日志】使用用户Token的前10个字符: %s...", user_token[:10])
                self.logger.info("【日志】完整用户Token: %s", user_token)
            else:
                self.logger.info("【日志】警告: 未提供用户Token")
            
            # 如果提供了wayline_uuid但没有task_uuid，尝试查找对应的task_uuid
            if not task_uuid and wayline_uuid:
                self.logger.info("【日志】尝试根据wayline_uuid=%s查找task_uuid", wayline_uuid)
                self.logger.info("【日志】当前任务记录: %s", json.dumps(self.task_records, ensure_ascii=False))
                
                for uuid, info in self.task_records.items():
                    self.logger.debug("【日志】检查任务: %s, wayline_uuid=%s", uuid, info["wayline_uuid"])
                    if info["wayline_uuid"] == wayline_uuid:
                        task_uuid = uuid
                        self.logger.info("【日志】找到对应的task_uuid=%s", task_uuid)
                        break
                
                if not task_uuid:
                    self.logger.warning("【日志】未找到与wayline_uuid=%s对应的task_uuid", wayline_uuid)
                    return {
                        "code": 404,
                        "message": f"未找到与航线UUID对应的任务记录: {wayline_uuid}",
                        "data": None
                    }
            
            # 如果仍然没有task_uuid，使用默认值
            if not task_uuid:
                task_uuid = self.default_task_uuid
                self.logger.info("【日志】使用默认的task_uuid=%s", task_uuid)
            
            # 检查task_uuid是否存在于记录中
            if task_uuid not in self.task_records:
                self.logger.warning("【日志】未找到task_uuid=%s对应的任务记录", task_uuid)
                return {
                    "code": 404,
                    "message": f"未找到任务记录: {task_uuid}",
                    "data": None
                }
            
            # 如果提供了wayline_uuid，验证它是否与task_uuid匹配
            if wayline_uuid:
                task_info = self.task_records[task_uuid]
                if task_info["wayline_uuid"] != wayline_uuid:
                    self.logger.warning("【日志】task_uuid=%s对应的wayline_uuid不匹配: 期望=%s, 实际=%s", 
                                      task_uuid, wayline_uuid, task_info["wayline_uuid"])
                    return {
                        "code": 400,
                        "message": f"任务UUID与航线UUID不匹配: task_uuid={task_uuid}, wayline_uuid={wayline_uuid}",
                        "data": None
                    }
            
            self.logger.info("【日志】开始获取飞行任务媒体资源，任务UUID: %s", task_uuid)
            
            # 设置请求头
            self.logger.info("【日志】设置请求头")
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            # 记录请求头(隐藏敏感信息)
            headers_log = headers.copy()
            if user_token:
                headers_log['X-User-Token'] = user_token[:10] + '...'
            self.logger.info("【日志】请求头: %s", headers_log)
            
            # 记录完整的请求信息，以http.client格式显示
            self.logger.info("【日志】=== 等效的http.client请求代码 ===")
            self.logger.info('''
import http.client

conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com")
payload = ''
headers = {
   'X-Request-Id': '',
   'X-Language': 'zh',
   'X-Project-Uuid': '%s',
   'X-User-Token': '%s'
}
conn.request("GET", "/openapi/v0.1/flight-task/%s/media", payload, headers)
res = conn.getresponse()
data = res.read()
print(data.decode("utf-8"))
            ''', project_uuid, user_token, task_uuid)
            
            # 发送GET请求
            url = f"{self.api_base_url}/openapi/v0.1/flight-task/{task_uuid}/media"
            self.logger.info("【日志】发送GET请求到: %s", url)
            
            self.logger.info("【日志】开始发送请求...")
            try:
                response = requests.get(
                    url,
                    headers=headers,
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
            
            # 记录完整的响应信息
            self.logger.info("【日志】=== 响应详情 ===")
            self.logger.info("【日志】响应状态码: %s", status_code)
            self.logger.info("【日志】响应头: %s", dict(response.headers))
            self.logger.info("【日志】获取飞行任务媒体资源响应状态码: %s", status_code)
            self.logger.info("【日志】获取飞行任务媒体资源原始响应: %s", response_text)
            
            try:
                response_json = response.json()
                self.logger.info("【日志】成功解析获取飞行任务媒体资源响应JSON")
                
                # 记录媒体资源数量和类型
                if response_json.get("code") == 0 and "data" in response_json:
                    media_list = response_json["data"].get("list", [])
                    self.logger.info("【日志】获取到%d个媒体资源", len(media_list))
                    
                    # 记录每个媒体资源的信息
                    for i, media in enumerate(media_list):
                        media_type = media.get("file_type", "未知类型")
                        media_name = media.get("name", "未命名")
                        preview_url = media.get("preview_url", "")
                        original_url = media.get("original_url", "")
                        
                        self.logger.info("【日志】媒体资源%d: name=%s, type=%s", 
                                        i+1, media_name, media_type)
                        
                        if preview_url:
                            self.logger.info("【日志】媒体资源%d预览URL: %s", i+1, preview_url)
                        
                        if original_url:
                            self.logger.info("【日志】媒体资源%d原始URL: %s", i+1, original_url)
                else:
                    self.logger.warning("【日志】未获取到媒体资源或API返回错误: code=%s, message=%s", 
                                       response_json.get("code"), 
                                       response_json.get("message"))
                
                # 返回结果
                result = {
                    "code": response_json.get("code", 0),
                    "message": response_json.get("message", ""),
                    "data": response_json.get("data", {})
                }
                
                self.logger.info("【日志】获取飞行任务媒体资源成功")
                self.logger.info("【日志】返回结果: code=%s, message=%s", result["code"], result["message"])
                self.logger.info("【日志】========================================")
                return result
                
            except json.JSONDecodeError as je:
                self.logger.error("【日志】解析响应JSON失败: %s", str(je))
                self.logger.error("【日志】原始响应: %s", response_text[:500])
                return {
                    "code": 500,
                    "message": f"解析响应失败: {str(je)}",
                    "data": None
                }
                
        except requests.RequestException as e:
            self.logger.error("【日志】获取飞行任务媒体资源请求失败: %s", str(e), exc_info=True)
            return {
                "code": 500,
                "message": f"请求失败: {str(e)}",
                "data": None
            }
        except Exception as e:
            self.logger.error("【日志】获取飞行任务媒体资源过程中发生异常: %s", str(e), exc_info=True)
            return {
                "code": 500,
                "message": f"服务器异常: {str(e)}",
                "data": None
            } 