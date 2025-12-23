import logging
import http.client
import json
import ssl
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError


class GetProjectListService:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('GetProjectListService')
        self.http_client = AsyncHTTPClient()
        # 创建不验证SSL证书的上下文
        self.ssl_context = ssl._create_unverified_context()

    async def get_project_list(self, user_token):
        """
        获取组织下的项目列表（异步版本）
        
        Args:
            user_token: 用户Token
            
        Returns:
            dict: API响应数据，包含项目列表
        """
        try:
            self.logger.info(f"开始获取组织下的项目列表")
            
            # 验证参数
            if not user_token:
                self.logger.error("用户Token为空，无法获取项目列表")
                raise ValueError("用户Token不能为空")
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-User-Token': user_token
            }
            
            # 构建URL - 修正为与Java代码一致，不添加任何查询参数
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/project"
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
                self.logger.info(f"获取项目列表请求响应状态码: {status_code}")
                self.logger.info(f"获取项目列表请求响应体: {data}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data) if data else {}
                    
                    # 检查是否成功获取项目列表
                    if json_data.get("code") == 0:
                        project_list = json_data.get("data", {}).get("list", [])
                        self.logger.info(f"成功获取项目列表，共 {len(project_list)} 个项目")
                        
                        # 提取项目UUID
                        project_uuids = [project.get("uuid") for project in project_list if project.get("uuid")]
                        self.logger.info(f"项目UUID列表: {project_uuids}")
                        
                        return {
                            "success": True,
                            "data": json_data,
                            "project_uuids": project_uuids,
                            "message": "成功获取项目列表"
                        }
                    else:
                        self.logger.warning(f"获取项目列表失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": f"获取项目列表失败: {json_data.get('message')}"
                        }
                else:
                    self.logger.warning(f"获取项目列表失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"获取项目列表失败，状态码: {status_code}"
                    }
                
            except HTTPError as e:
                # 捕获HTTP错误，记录详细信息
                self.logger.error(f"获取项目列表失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": f"获取项目列表失败: {str(e)}"
                }
            
        except Exception as e:
            self.logger.error(f"获取项目列表失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"获取项目列表失败: {str(e)}"
            }
            
    def get_project_list_sync(self, user_token):
        """
        获取组织下的项目列表（同步版本）
        
        Args:
            user_token: 用户Token
            
        Returns:
            dict: API响应数据，包含项目列表
        """
        conn = None
        try:
            self.logger.info(f"开始获取组织下的项目列表")
            
            # 验证参数
            if not user_token:
                self.logger.error("用户Token为空，无法获取项目列表")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
            
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com", context=self.ssl_context)
            payload = ''
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-User-Token': user_token
            }
            
            self.logger.info(f"请求主机: es-flight-api-cn.djigate.com")
            self.logger.info(f"请求路径: /openapi/v0.1/project")
            self.logger.info(f"请求头: {headers}")
            
            try:
                # 修正为与Java代码一致，不添加任何查询参数
                conn.request("GET", "/openapi/v0.1/project", payload, headers)
                res = conn.getresponse()
                data = res.read()
                data_str = data.decode("utf-8")
                
                status_code = res.status
                self.logger.info(f"获取项目列表请求响应状态码: {status_code}")
                self.logger.info(f"获取项目列表请求响应体: {data_str}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data_str) if data_str else {}
                    
                    # 检查是否成功获取项目列表
                    if json_data.get("code") == 0:
                        project_list = json_data.get("data", {}).get("list", [])
                        self.logger.info(f"成功获取项目列表，共 {len(project_list)} 个项目")
                        
                        # 提取项目UUID
                        project_uuids = [project.get("uuid") for project in project_list if project.get("uuid")]
                        self.logger.info(f"项目UUID列表: {project_uuids}")
                        
                        return {
                            "success": True,
                            "data": json_data,
                            "project_uuids": project_uuids,
                            "message": "成功获取项目列表"
                        }
                    else:
                        self.logger.warning(f"获取项目列表失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": f"获取项目列表失败: {json_data.get('message')}"
                        }
                else:
                    self.logger.warning(f"获取项目列表失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"获取项目列表失败，状态码: {status_code}"
                    }
            except Exception as e:
                self.logger.error(f"HTTP请求失败: {str(e)}")
                return {"success": False, "error_code": 500, "message": f"获取项目列表失败: {str(e)}"}
            
        except Exception as e:
            self.logger.error(f"获取项目列表失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"获取项目列表失败: {str(e)}"}
        finally:
            if conn:
                conn.close() 