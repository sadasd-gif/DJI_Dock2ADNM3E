import http.client
import logging
import json
import requests
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError
from tornado import gen

class DeviceStateService:
    """
    设备状态服务类，用于获取设备的物模型状态
    """
    
    def __init__(self, config):
        """
        初始化设备状态服务
        
        Args:
            config: 配置对象
        """
        self.config = config
        self.logger = logging.getLogger('DeviceStateService')
        self.http_client = AsyncHTTPClient()
        self.default_device_sn = "1581F6QAD247Q00GH062"  # 默认设备序列号
        
    async def get_device_state(self, device_sn=None, request_id=None, user_token=None, project_uuid=None):
        """
        获取设备状态（异步版本）
        
        Args:
            device_sn: 设备序列号，如果为None则使用默认值
            request_id: 请求ID
            user_token: 用户Token，如果为None则使用配置中的值
            project_uuid: 项目UUID，如果为None则使用配置中的值
            
        Returns:
            dict: 设备状态数据
        """
        try:
            # 使用提供的参数或默认值
            device_sn = device_sn or self.default_device_sn
            user_token = user_token or self.config.DJI_API_USER_TOKEN
            project_uuid = project_uuid or self.config.PROJECT_UUID
            
            self.logger.info(f"开始获取设备状态: device_sn={device_sn}")
            
            # 构建请求头
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            # 构建URL
            url = f"{self.config.DJI_API_BASE_URL}/openapi/v0.1/device/{device_sn}/state"
            self.logger.info(f"请求URL: {url}")
            self.logger.info(f"请求头: {headers}")
            
            # 创建请求
            request = HTTPRequest(
                url=url,
                method="GET",
                headers=headers,
                request_timeout=10,
                validate_cert=False  # 禁用SSL证书验证
            )
            
            # 发送请求
            response = await self.http_client.fetch(request)
            data = response.body.decode("utf-8")
            
            self.logger.info(f"请求成功: 状态码={response.code}")
            self.logger.info(f"响应数据: {data}")
            
            return json.loads(data) if data else {}
            
        except HTTPError as e:
            self.logger.error(f"请求失败: {str(e)}")
            if hasattr(e, 'response') and e.response:
                try:
                    error_data = e.response.body.decode('utf-8')
                    self.logger.error(f"错误响应内容: {error_data}")
                    return json.loads(error_data) if error_data else {"code": e.code, "message": str(e)}
                except:
                    self.logger.error("无法解析错误响应内容")
            return {"code": getattr(e, 'code', 500), "message": str(e)}
            
        except Exception as e:
            self.logger.error(f"获取设备状态失败: {str(e)}", exc_info=True)
            return {"code": 500, "message": f"获取设备状态失败: {str(e)}"}
    
    def get_device_state_sync(self, device_sn=None, request_id=None, user_token=None, project_uuid=None):
        """
        获取设备状态（同步版本）
        
        Args:
            device_sn: 设备序列号，如果为None则使用默认值
            request_id: 请求ID
            user_token: 用户Token，如果为None则使用配置中的值
            project_uuid: 项目UUID，如果为None则使用配置中的值
            
        Returns:
            dict: 设备状态数据
        """
        conn = None
        try:
            # 使用提供的参数或默认值
            device_sn = device_sn or self.default_device_sn
            user_token = user_token or self.config.DJI_API_USER_TOKEN
            project_uuid = project_uuid or self.config.PROJECT_UUID
            
            self.logger.info(f"开始获取设备状态: device_sn={device_sn}")
            
            # 创建连接
            conn = http.client.HTTPSConnection(self.config.DJI_API_BASE_URL.replace("https://", ""))
            
            # 构建请求头
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            # 发送请求
            path = f"/openapi/v0.1/device/{device_sn}/state"
            self.logger.info(f"请求路径: {path}")
            self.logger.info(f"请求头: {headers}")
            
            conn.request("GET", path, "", headers)
            res = conn.getresponse()
            data = res.read().decode("utf-8")
            
            self.logger.info(f"请求成功: 状态码={res.status}")
            self.logger.info(f"响应数据: {data}")
            
            return json.loads(data) if data else {}
            
        except Exception as e:
            self.logger.error(f"获取设备状态失败: {str(e)}", exc_info=True)
            return {"code": 500, "message": f"获取设备状态失败: {str(e)}"}
            
        finally:
            if conn:
                conn.close()
                
    def get_device_state_requests(self, device_sn=None, request_id=None, user_token=None, project_uuid=None):
        """
        使用requests库获取设备状态
        
        Args:
            device_sn: 设备序列号，如果为None则使用默认值
            request_id: 请求ID
            user_token: 用户Token，如果为None则使用配置中的值
            project_uuid: 项目UUID，如果为None则使用配置中的值
            
        Returns:
            dict: 设备状态数据
        """
        try:
            # 使用提供的参数或默认值
            device_sn = device_sn or self.default_device_sn
            user_token = user_token or self.config.DJI_API_USER_TOKEN
            project_uuid = project_uuid or self.config.PROJECT_UUID
            
            self.logger.info(f"开始获取设备状态: device_sn={device_sn}")
            
            # 构建请求头
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            # 构建URL
            url = f"{self.config.DJI_API_BASE_URL}/openapi/v0.1/device/{device_sn}/state"
            self.logger.info(f"请求URL: {url}")
            self.logger.info(f"请求头: {headers}")
            
            # 发送请求
            response = requests.get(
                url,
                headers=headers,
                verify=False  # 禁用SSL证书验证
            )
            
            self.logger.info(f"请求成功: 状态码={response.status_code}")
            
            # 解析响应
            if response.status_code == 200:
                data = response.text
                self.logger.info(f"响应数据: {data}")
                return json.loads(data) if data else {}
            else:
                self.logger.error(f"请求失败: 状态码={response.status_code}, 响应={response.text}")
                try:
                    return response.json()
                except:
                    return {"code": response.status_code, "message": response.text}
                
        except Exception as e:
            self.logger.error(f"获取设备状态失败: {str(e)}", exc_info=True)
            return {"code": 500, "message": f"获取设备状态失败: {str(e)}"}
            
    def direct_api_call(self):
        """
        直接调用API获取设备状态，按照用户提供的代码示例
        
        Returns:
            str: API响应数据
        """
        try:
            device_sn = self.default_device_sn
            self.logger.info(f"开始直接调用API获取设备状态: device_sn={device_sn}")
            
            conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com")
            payload = ''
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': self.config.PROJECT_UUID,
                'X-User-Token': self.config.DJI_API_USER_TOKEN
            }
            
            path = f"/openapi/v0.1/device/{device_sn}/state"
            self.logger.info(f"请求路径: {path}")
            self.logger.info(f"请求头: {headers}")
            
            conn.request("GET", path, payload, headers)
            res = conn.getresponse()
            data = res.read().decode("utf-8")
            
            self.logger.info(f"请求成功: 状态码={res.status}")
            self.logger.info(f"响应数据: {data}")
            
            return data
            
        except Exception as e:
            error_msg = f"直接调用API获取设备状态失败: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            return error_msg
        finally:
            if conn:
                conn.close() 