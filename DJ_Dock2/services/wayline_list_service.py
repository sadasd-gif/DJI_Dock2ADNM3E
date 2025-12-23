import http.client
import json
import logging
import requests  # 添加 requests 库导入


class WaylineListService:
    """
    服务类，负责从DJI API获取航线列表
    """
    
    def __init__(self, config):
        """
        初始化服务
        
        Args:
            config: 应用配置对象
        """
        self.config = config
        self.logger = logging.getLogger('WaylineListService')
        self.api_base_url = "es-flight-api-cn.djigate.com"
        
    def get_wayline_list(self, project_uuid=None, user_token=None):
        """
        从DJI API获取航线列表
        
        Args:
            project_uuid: 项目UUID，如果为None则使用配置中的默认值
            user_token: 用户Token，如果为None则使用配置中的默认值
            
        Returns:
            dict: 包含请求结果的字典，格式为:
            {
                "success": True/False,
                "code": 状态码,
                "message": "状态信息",
                "data": {
                    "list": [
                        {
                            "id": "航线ID",
                            "name": "航线名称"
                        },
                        ...
                    ]
                }
            }
        """
        try:
            # 检查是否为默认值，如果是则替换为配置中的正确值
            if project_uuid == "default_project":
                self.logger.info(f"检测到默认项目UUID: {project_uuid}，将替换为配置中的值: {self.config.PROJECT_UUID}")
                project_uuid = None  # 设为None以使用配置值
                
            if user_token == "default_token":
                self.logger.info("检测到默认用户Token: default_token，将替换为配置中的值")
                user_token = None  # 设为None以使用配置值
            
            # 使用传入的值或配置中的默认值
            project_uuid = project_uuid or self.config.PROJECT_UUID
            user_token = user_token or self.config.DJI_API_USER_TOKEN
            
            self.logger.info(f"开始获取航线列表，项目UUID: {project_uuid}")
            self.logger.info(f"使用用户Token的前10个字符: {user_token[:10] if user_token else '无'}...")
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            # 发送请求，使用 requests 库并禁用 SSL 证书验证
            url = f"https://{self.api_base_url}/openapi/v0.1/wayline"
            self.logger.info(f"请求DJI航线列表API: {url}")
            self.logger.info(f"请求头: {headers}")
            
            response = requests.get(url, headers=headers, verify=False)
            
            # 获取响应
            status_code = response.status_code
            response_data = response.text
            
            self.logger.info(f"DJI航线列表API响应状态码: {status_code}")
            
            # 增强日志 - 记录详细的原始响应数据
            self.logger.info(f"DJI航线列表API原始响应数据: {response_data}")
            
            # 解析响应
            try:
                json_data = response.json()
                self.logger.info("成功解析DJI航线列表API响应")
                
                # 记录完整的JSON响应
                self.logger.info(f"DJI航线列表API解析后的JSON数据: {json.dumps(json_data, ensure_ascii=False, indent=2)}")
                
                # 检查API响应是否成功
                if json_data.get("code") == 0:
                    # 提取需要的字段（id和name）
                    waylines = []
                    if "list" in json_data.get("data", {}):
                        for item in json_data["data"]["list"]:
                            waylines.append({
                                "id": item.get("id"),
                                "name": item.get("name")
                            })
                        
                        self.logger.info(f"成功提取{len(waylines)}个航线信息")
                        self.logger.info(f"提取的航线信息: {json.dumps(waylines, ensure_ascii=False, indent=2)}")
                    else:
                        self.logger.warning("DJI航线列表API响应中没有list字段")
                    
                    # 返回结果
                    result = {
                        "success": True,
                        "code": 0,
                        "message": "成功获取航线列表",
                        "data": {
                            "list": waylines
                        }
                    }
                    self.logger.info(f"最终返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
                    return result
                else:
                    # API响应不成功
                    error_msg = json_data.get("message", "未知错误")
                    self.logger.warning(f"DJI航线列表API返回错误: {error_msg}")
                    result = {
                        "success": False,
                        "code": json_data.get("code", 500),
                        "message": f"DJI API错误: {error_msg}",
                        "data": {"list": []}
                    }
                    self.logger.info(f"最终返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
                    return result
            except json.JSONDecodeError as je:
                self.logger.error(f"解析DJI航线列表API响应失败: {str(je)}")
                self.logger.error(f"原始响应: {response_data[:500]}")
                result = {
                    "success": False,
                    "code": 500,
                    "message": "解析DJI API响应失败",
                    "data": {"list": []}
                }
                self.logger.info(f"最终返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
                return result
                
        except Exception as e:
            self.logger.error(f"请求DJI航线列表API失败: {str(e)}", exc_info=True)
            result = {
                "success": False,
                "code": 500,
                "message": f"请求DJI API失败: {str(e)}",
                "data": {"list": []}
            }
            self.logger.info(f"最终返回结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
            return result 