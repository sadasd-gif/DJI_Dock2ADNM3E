import logging
import http.client
import json
import ssl
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError


class AddUserToProjectService:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('AddUserToProjectService')
        self.http_client = AsyncHTTPClient()
        # 创建不验证SSL证书的上下文
        self.ssl_context = ssl._create_unverified_context()

    async def add_user_to_project(self, project_uuid, user_token, user_id=None, role=None):
        """
        将用户添加到项目（异步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            user_id: 要添加的用户ID，默认从配置中获取
            role: 用户角色，默认从配置中获取
            
        Returns:
            dict: API响应数据
        """
        try:
            # 使用配置中的默认值
            user_id = user_id or self.config.DEFAULT_USER_ID
            role = role or self.config.DEFAULT_USER_ROLE
            
            self.logger.info(f"开始添加用户到项目: 项目UUID={project_uuid}, 用户ID={user_id}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法添加用户到项目")
                raise ValueError("项目UUID不能为空")
                
            if not user_token:
                self.logger.error("用户Token为空，无法添加用户到项目")
                raise ValueError("用户Token不能为空")
            
            # 构建请求体 - 与Java代码保持一致
            request_body = {
                "add_users": [
                    {
                        "user_id": user_id,
                        "role":"project-admin",
                        "nickname": ""
                    }
                ]
            }
            
            payload_str = json.dumps(request_body)
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': 'application/json'
            }
            
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/project/member"
            self.logger.info(f"请求URL: {url}")
            self.logger.info(f"请求头: {headers}")
            self.logger.info(f"请求体: {payload_str}")
            
            request = HTTPRequest(
                url=url,
                method="PUT",
                headers=headers,
                body=payload_str,
                request_timeout=0,
                validate_cert=False
            )
            
            try:
                response = await self.http_client.fetch(request)
                data = response.body.decode("utf-8")
                
                status_code = response.code
                self.logger.info(f"添加用户到项目请求响应状态码: {status_code}")
                self.logger.info(f"添加用户到项目请求响应体: {data}")
                
                if status_code == 200:
                    self.logger.info(f"用户成功添加到项目，使用的项目UUID: {project_uuid}")
                    return {
                        "success": True,
                        "data": json.loads(data) if data else {},
                        "message": f"用户成功添加到项目，使用的项目UUID: {project_uuid}"
                    }
                else:
                    self.logger.warning(f"添加用户到项目失败，状态码: {status_code}，使用的项目UUID: {project_uuid}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"添加用户到项目失败，状态码: {status_code}"
                    }
                
            except HTTPError as e:
                self.logger.error(f"添加用户到项目失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": f"添加用户到项目失败: {str(e)}"
                }
            
        except Exception as e:
            self.logger.error(f"添加用户到项目失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"添加用户到项目失败: {str(e)}"
            }
            
    def add_user_to_project_sync(self, project_uuid, user_token, user_id=None, role=None):
        """
        将用户添加到项目（同步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            user_id: 要添加的用户ID，默认从配置中获取
            role: 用户角色，默认从配置中获取
            
        Returns:
            dict: API响应数据
        """
        conn = None
        try:
            # 使用配置中的默认值
            user_id = user_id or self.config.DEFAULT_USER_ID
            role = role or self.config.DEFAULT_USER_ROLE
            
            self.logger.info(f"开始添加用户到项目: 项目UUID={project_uuid}, 用户ID={user_id}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法添加用户到项目")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法添加用户到项目")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
            
            # 构建请求体 - 与Java代码保持一致
            request_body = {
                "add_users": [
                    {
                        "user_id": user_id,
                        "role": role,
                        "nickname": ""
                    }
                ]
            }
            
            payload_str = json.dumps(request_body)
            
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com", context=self.ssl_context)
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': 'application/json'
            }
            
            self.logger.info(f"请求主机: es-flight-api-cn.djigate.com")
            self.logger.info(f"请求路径: /openapi/v0.1/project/member")
            self.logger.info(f"请求头: {headers}")
            self.logger.info(f"请求体: {payload_str}")
            
            try:
                conn.request("PUT", "/openapi/v0.1/project/member", payload_str, headers)
                res = conn.getresponse()
                data = res.read().decode("utf-8")
                
                status_code = res.status
                self.logger.info(f"添加用户到项目请求响应状态码: {status_code}")
                self.logger.info(f"添加用户到项目请求响应体: {data}")
                
                if status_code == 200:
                    self.logger.info(f"用户成功添加到项目，使用的项目UUID: {project_uuid}")
                    return {
                        "success": True,
                        "data": json.loads(data) if data else {},
                        "message": f"用户成功添加到项目，使用的项目UUID: {project_uuid}"
                    }
                else:
                    self.logger.warning(f"添加用户到项目失败，状态码: {status_code}，使用的项目UUID: {project_uuid}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"添加用户到项目失败，状态码: {status_code}"
                    }
            except Exception as e:
                self.logger.error(f"HTTP请求失败: {str(e)}")
                return {"success": False, "error_code": 500, "message": f"添加用户到项目失败: {str(e)}"}
            
        except Exception as e:
            self.logger.error(f"添加用户到项目失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"添加用户到项目失败: {str(e)}"}
        finally:
            if conn:
                conn.close() 