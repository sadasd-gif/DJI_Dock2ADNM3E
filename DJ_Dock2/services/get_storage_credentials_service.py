import logging
import http.client
import json
import ssl
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError


class GetStorageCredentialsService:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('GetStorageCredentialsService')
        self.http_client = AsyncHTTPClient()
        # 创建不验证SSL证书的上下文
        self.ssl_context = ssl._create_unverified_context()

    async def get_storage_credentials(self, project_uuid, user_token):
        """
        获取项目的存储上传凭证（异步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            
        Returns:
            dict: API响应数据，包含存储凭证
        """
        try:
            self.logger.info(f"开始获取项目存储上传凭证: 项目UUID={project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法获取存储上传凭证")
                raise ValueError("项目UUID不能为空")
                
            if not user_token:
                self.logger.error("用户Token为空，无法获取存储上传凭证")
                raise ValueError("用户Token不能为空")
            
            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            # 使用正确的API端点 - 从Java代码中获取的正确端点是 project/sts-token
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/project/sts-token"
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
                self.logger.info(f"获取存储上传凭证响应状态码: {status_code}")
                self.logger.info(f"获取存储上传凭证响应体: {data}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data) if data else {}
                    
                    # 检查是否成功获取存储凭证
                    if json_data.get("code") == 0:
                        self.logger.info(f"成功获取存储上传凭证")
                        
                        # 检查凭证是否完整
                        credentials = json_data.get("data", {})
                        if not credentials.get("access_key_id") or not credentials.get("access_key_secret") or not credentials.get("bucket"):
                            self.logger.warning("获取的存储凭证不完整")
                            self.logger.info(f"存储凭证详情: {json.dumps(credentials)}")
                        
                        return {
                            "success": True,
                            "data": json_data,
                            "message": "成功获取存储上传凭证"
                        }
                    else:
                        self.logger.warning(f"获取存储上传凭证失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": f"获取存储上传凭证失败: {json_data.get('message')}"
                        }
                else:
                    self.logger.warning(f"获取存储上传凭证失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"获取存储上传凭证失败，状态码: {status_code}"
                    }
                
            except HTTPError as e:
                # 捕获HTTP错误，记录详细信息
                self.logger.error(f"获取存储上传凭证失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                # 尝试备用端点
                self.logger.info("尝试备用端点获取存储凭证...")
                backup_url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/project/sts"
                self.logger.info(f"备用请求URL: {backup_url}")
                
                backup_request = HTTPRequest(
                    url=backup_url,
                    method="GET",
                    headers=headers,
                    request_timeout=0,
                    validate_cert=False
                )
                
                try:
                    backup_response = await self.http_client.fetch(backup_request)
                    backup_data = backup_response.body.decode("utf-8")
                    
                    backup_status_code = backup_response.code
                    self.logger.info(f"备用端点响应状态码: {backup_status_code}")
                    self.logger.info(f"备用端点响应体: {backup_data}")
                    
                    if backup_status_code == 200:
                        # 解析响应体
                        backup_json_data = json.loads(backup_data) if backup_data else {}
                        
                        # 检查是否成功获取存储凭证
                        if backup_json_data.get("code") == 0:
                            self.logger.info(f"成功从备用端点获取存储上传凭证")
                            return {
                                "success": True,
                                "data": backup_json_data,
                                "message": "成功获取存储上传凭证"
                            }
                    
                    # 如果备用端点也失败，返回原始错误
                    return {
                        "success": False,
                        "error_code": e.code if hasattr(e, 'code') else 500,
                        "message": f"获取存储上传凭证失败: {str(e)}"
                    }
                    
                except Exception as backup_e:
                    self.logger.error(f"备用端点请求也失败: {str(backup_e)}")
                    return {
                        "success": False,
                        "error_code": e.code if hasattr(e, 'code') else 500,
                        "message": f"获取存储上传凭证失败: {str(e)}"
                    }
            
        except Exception as e:
            self.logger.error(f"获取存储上传凭证失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"获取存储上传凭证失败: {str(e)}"
            }
            
    def get_storage_credentials_sync(self, project_uuid, user_token):
        """
        获取项目的存储上传凭证（同步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            
        Returns:
            dict: API响应数据，包含存储凭证
        """
        conn = None
        try:
            self.logger.info(f"开始获取项目存储上传凭证: 项目UUID={project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法获取存储上传凭证")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法获取存储上传凭证")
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
            self.logger.info(f"请求路径: /openapi/v0.1/project/sts-token")
            self.logger.info(f"请求头: {headers}")
            
            try:
                conn.request("GET", "/openapi/v0.1/project/sts-token", "", headers)
                res = conn.getresponse()
                data = res.read().decode("utf-8")
                
                status_code = res.status
                self.logger.info(f"获取存储上传凭证响应状态码: {status_code}")
                self.logger.info(f"获取存储上传凭证响应体: {data}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data) if data else {}
                    
                    # 检查是否成功获取存储凭证
                    if json_data.get("code") == 0:
                        self.logger.info(f"成功获取存储上传凭证")
                        
                        # 检查凭证是否完整
                        credentials = json_data.get("data", {})
                        if not credentials.get("access_key_id") or not credentials.get("access_key_secret") or not credentials.get("bucket"):
                            self.logger.warning("获取的存储凭证不完整")
                            self.logger.info(f"存储凭证详情: {json.dumps(credentials)}")
                        
                        return {
                            "success": True,
                            "data": json_data,
                            "message": "成功获取存储上传凭证"
                        }
                    else:
                        self.logger.warning(f"获取存储上传凭证失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": f"获取存储上传凭证失败: {json_data.get('message')}"
                        }
                else:
                    self.logger.warning(f"获取存储上传凭证失败，状态码: {status_code}")
                    
                    # 尝试备用端点
                    self.logger.info("尝试备用端点获取存储凭证...")
                    conn.close()
                    # 使用不验证SSL证书的上下文创建新的HTTPS连接
                    conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com", context=self.ssl_context)
                    conn.request("GET", "/openapi/v0.1/project/sts", "", headers)
                    backup_res = conn.getresponse()
                    backup_data = backup_res.read().decode("utf-8")
                    
                    backup_status_code = backup_res.status
                    self.logger.info(f"备用端点响应状态码: {backup_status_code}")
                    self.logger.info(f"备用端点响应体: {backup_data}")
                    
                    if backup_status_code == 200:
                        # 解析响应体
                        backup_json_data = json.loads(backup_data) if backup_data else {}
                        
                        # 检查是否成功获取存储凭证
                        if backup_json_data.get("code") == 0:
                            self.logger.info(f"成功从备用端点获取存储上传凭证")
                            return {
                                "success": True,
                                "data": backup_json_data,
                                "message": "成功获取存储上传凭证"
                            }
                    
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"获取存储上传凭证失败，状态码: {status_code}"
                    }
            except Exception as e:
                self.logger.error(f"HTTP请求失败: {str(e)}")
                return {"success": False, "error_code": 500, "message": f"获取存储上传凭证失败: {str(e)}"}
            
        except Exception as e:
            self.logger.error(f"获取存储上传凭证失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"获取存储上传凭证失败: {str(e)}"}
        finally:
            if conn:
                conn.close() 