import logging
import http.client
import json
import os
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError


class CreateWaylineService:
    """
    创建航线服务，用于在上传文件前先创建航线记录
    """
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('CreateWaylineService')
        self.http_client = AsyncHTTPClient()

    async def create_wayline(self, project_uuid, user_token, file_path):
        """
        创建航线记录（异步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            file_path: 航线文件路径
            
        Returns:
            dict: API响应数据，包含wayline_id
        """
        try:
            self.logger.info(f"开始创建航线记录: 项目UUID={project_uuid}, 文件路径={file_path}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法创建航线记录")
                raise ValueError("项目UUID不能为空")
                
            if not user_token:
                self.logger.error("用户Token为空，无法创建航线记录")
                raise ValueError("用户Token不能为空")
                
            if not os.path.isfile(file_path):
                self.logger.error(f"文件不存在: {file_path}")
                raise ValueError(f"文件不存在: {file_path}")
            
            # 获取文件名（不含路径）和文件大小
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            
            # 构建请求体
            request_body = {
                "name": file_name,
                "template_types": ["wayline"],
                "file_size": file_size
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
            
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/wayline"
            self.logger.info(f"创建航线记录 - 请求URL: {url}")
            self.logger.info(f"创建航线记录 - 请求头: {headers}")
            self.logger.info(f"创建航线记录 - 请求体: {payload_str}")
            
            request = HTTPRequest(
                url=url,
                method="POST",
                headers=headers,
                body=payload_str,
                request_timeout=0,
                validate_cert=False
            )
            
            try:
                response = await self.http_client.fetch(request)
                data = response.body.decode("utf-8")
                
                status_code = response.code
                self.logger.info(f"创建航线记录 - 响应状态码: {status_code}")
                self.logger.info(f"创建航线记录 - 响应内容: {data}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data) if data else {}
                    
                    # 检查是否成功创建航线记录
                    if json_data.get("code") == 0:
                        wayline_id = json_data.get("data", {}).get("id")
                        self.logger.info(f"成功创建航线记录，wayline_id: {wayline_id}")
                        
                        return {
                            "success": True,
                            "data": json_data,
                            "wayline_id": wayline_id,
                            "message": "成功创建航线记录"
                        }
                    else:
                        self.logger.warning(f"创建航线记录失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": f"创建航线记录失败: {json_data.get('message')}"
                        }
                else:
                    self.logger.warning(f"创建航线记录失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"创建航线记录失败，状态码: {status_code}"
                    }
                
            except HTTPError as e:
                # 捕获HTTP错误，记录详细信息
                self.logger.error(f"创建航线记录失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": f"创建航线记录失败: {str(e)}"
                }
            
        except Exception as e:
            self.logger.error(f"创建航线记录失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"创建航线记录失败: {str(e)}"
            }
            
    def create_wayline_sync(self, project_uuid, user_token, file_path):
        """
        创建航线记录（同步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            file_path: 航线文件路径
            
        Returns:
            dict: API响应数据，包含wayline_id
        """
        conn = None
        try:
            self.logger.info(f"开始创建航线记录: 项目UUID={project_uuid}, 文件路径={file_path}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法创建航线记录")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法创建航线记录")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
                
            if not os.path.isfile(file_path):
                self.logger.error(f"文件不存在: {file_path}")
                return {"success": False, "error_code": 404, "message": f"文件不存在: {file_path}"}
            
            # 获取文件名（不含路径）和文件大小
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            
            # 构建请求体
            request_body = {
                "name": file_name,
                "template_types": ["wayline"],
                "file_size": file_size
            }
            
            payload_str = json.dumps(request_body)
            
            conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com")
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': 'application/json'
            }
            
            self.logger.info(f"创建航线记录 - 请求主机: es-flight-api-cn.djigate.com")
            self.logger.info(f"创建航线记录 - 请求路径: /openapi/v0.1/wayline")
            self.logger.info(f"创建航线记录 - 请求头: {headers}")
            self.logger.info(f"创建航线记录 - 请求体: {payload_str}")
            
            try:
                conn.request("POST", "/openapi/v0.1/wayline", payload_str, headers)
                res = conn.getresponse()
                data = res.read().decode("utf-8")
                
                status_code = res.status
                self.logger.info(f"创建航线记录 - 响应状态码: {status_code}")
                self.logger.info(f"创建航线记录 - 响应内容: {data}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data) if data else {}
                    
                    # 检查是否成功创建航线记录
                    if json_data.get("code") == 0:
                        wayline_id = json_data.get("data", {}).get("id")
                        self.logger.info(f"成功创建航线记录，wayline_id: {wayline_id}")
                        
                        return {
                            "success": True,
                            "data": json_data,
                            "wayline_id": wayline_id,
                            "message": "成功创建航线记录"
                        }
                    else:
                        self.logger.warning(f"创建航线记录失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": f"创建航线记录失败: {json_data.get('message')}"
                        }
                else:
                    self.logger.warning(f"创建航线记录失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"创建航线记录失败，状态码: {status_code}"
                    }
            except Exception as e:
                self.logger.error(f"HTTP请求失败: {str(e)}")
                return {"success": False, "error_code": 500, "message": f"创建航线记录失败: {str(e)}"}
            
        except Exception as e:
            self.logger.error(f"创建航线记录失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"创建航线记录失败: {str(e)}"}
        finally:
            if conn:
                conn.close() 