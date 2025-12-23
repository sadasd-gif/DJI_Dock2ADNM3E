import logging
import http.client
import json
import ssl
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError


class GetProjectDevicesService:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('GetProjectDevicesService')
        self.http_client = AsyncHTTPClient()
        # 创建不验证SSL证书的上下文
        self.ssl_context = ssl._create_unverified_context()

    async def get_project_devices(self, project_uuid, user_token):
        """
        获取项目设备列表（异步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            
        Returns:
            dict: API响应数据
        """
        try:
            self.logger.info(f"开始获取项目设备列表: 项目UUID={project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法获取项目设备列表")
                raise ValueError("项目UUID不能为空")
                
            if not user_token:
                self.logger.error("用户Token为空，无法获取项目设备列表")
                raise ValueError("用户Token不能为空")
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/project/device"
            self.logger.info(f"请求URL: {url}")
            self.logger.info(f"请求头: {headers}")
            
            request = HTTPRequest(
                url=url,
                method="GET",
                headers=headers,
                request_timeout=0,
                validate_cert=False
            )
            
            try:
                response = await self.http_client.fetch(request)
                data = response.body.decode("utf-8")
                
                status_code = response.code
                self.logger.info(f"获取项目设备列表请求响应状态码: {status_code}")
                self.logger.info(f"获取项目设备列表请求响应体: {data}")
                
                if status_code == 200:
                    self.logger.info(f"成功获取项目设备列表，使用的项目UUID: {project_uuid}")
                    return {
                        "success": True,
                        "data": json.loads(data) if data else {},
                        "message": f"成功获取项目设备列表，使用的项目UUID: {project_uuid}"
                    }
                else:
                    self.logger.warning(f"获取项目设备列表失败，状态码: {status_code}，使用的项目UUID: {project_uuid}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"获取项目设备列表失败，状态码: {status_code}"
                    }
                
            except HTTPError as e:
                self.logger.error(f"获取项目设备列表失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": f"获取项目设备列表失败: {str(e)}"
                }
            
        except Exception as e:
            self.logger.error(f"获取项目设备列表失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"获取项目设备列表失败: {str(e)}"
            }
            
    def get_project_devices_sync(self, project_uuid, user_token):
        """
        获取项目设备列表（同步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            
        Returns:
            dict: API响应数据
        """
        conn = None
        try:
            self.logger.info(f"开始获取项目设备列表: 项目UUID={project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法获取项目设备列表")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法获取项目设备列表")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
            
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com", context=self.ssl_context)
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            self.logger.info(f"请求主机: es-flight-api-cn.djigate.com")
            self.logger.info(f"请求路径: /openapi/v0.1/project/device")
            self.logger.info(f"请求头: {headers}")
            
            try:
                conn.request("GET", "/openapi/v0.1/project/device", "", headers)
                res = conn.getresponse()
                data = res.read().decode("utf-8")
                
                status_code = res.status
                self.logger.info(f"获取项目设备列表请求响应状态码: {status_code}")
                self.logger.info(f"获取项目设备列表请求响应体: {data}")
                
                if status_code == 200:
                    self.logger.info(f"成功获取项目设备列表，使用的项目UUID: {project_uuid}")
                    return {
                        "success": True,
                        "data": json.loads(data) if data else {},
                        "message": f"成功获取项目设备列表，使用的项目UUID: {project_uuid}"
                    }
                else:
                    self.logger.warning(f"获取项目设备列表失败，状态码: {status_code}，使用的项目UUID: {project_uuid}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"获取项目设备列表失败，状态码: {status_code}"
                    }
            except Exception as e:
                self.logger.error(f"HTTP请求失败: {str(e)}")
                return {"success": False, "error_code": 500, "message": f"获取项目设备列表失败: {str(e)}"}
            
        except Exception as e:
            self.logger.error(f"获取项目设备列表失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"获取项目设备列表失败: {str(e)}"}
        finally:
            if conn:
                conn.close() 