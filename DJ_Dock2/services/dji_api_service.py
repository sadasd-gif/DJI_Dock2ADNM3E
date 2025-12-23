# services/dji_api.py
import http.client
import logging
import json
import os
import time
import requests  # 添加 requests 库导入
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError
from tornado import gen
import urllib.parse
import urllib.request
import asyncio
import ssl  # 添加SSL模块导入
import re

logger = logging.getLogger(__name__)

class DJIApiService:
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('DJIApiService')
        self.http_client = AsyncHTTPClient()
        # 创建不验证SSL证书的上下文
        self.ssl_context = ssl._create_unverified_context()

    def _parse_url(self, url):
        """
        解析URL，提取主机名部分
        
        Args:
            url: 完整URL字符串
            
        Returns:
            str: 提取出的主机名
        """
        # 如果URL不是以http或https开头，添加https://前缀
        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"
            
        # 从URL中解析主机名（移除协议和路径）
        from urllib.parse import urlparse
        parsed_url = urlparse(url)
        hostname = parsed_url.netloc
        
        # 确保返回的主机名不含端口号或多余的斜杠
        if not hostname:
            # 如果解析失败，回退到原始的处理方式
            if url.startswith("http://"):
                hostname = url[7:].split('/')[0]
            elif url.startswith("https://"):
                hostname = url[8:].split('/')[0]
            else:
                hostname = url.split('/')[0]
                
        return hostname

    async def get_system_status(self, request_id=None):
        """获取系统状态（异步版本）"""
        try:
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-User-Token': self.config.DJI_API_USER_TOKEN
            }

            url = f"{self.config.DJI_API_BASE_URL}/openapi/v0.1/system_status"
            self.logger.info(f"请求DJI系统状态: {url}")

            request = HTTPRequest(
                url=url,
                method="GET",
                headers=headers,
                request_timeout=10,
                validate_cert=False  # 禁用 SSL 证书验证
            )

            response = await self.http_client.fetch(request)
            data = response.body.decode("utf-8")

            self.logger.info(f"请求成功: 状态码={response.code}, 数据={data[:200]}")
            return json.loads(data) if data else {}

        except Exception as e:
            self.logger.error(f"请求失败: {str(e)}", exc_info=True)
            raise

    def get_system_status_sync(self, request_id=None):
        """获取系统状态（同步版本）"""
        conn = None
        try:
            # 解析URL以提取主机名
            hostname = self._parse_url(self.config.DJI_API_BASE_URL)
            
            self.logger.info(f"请求DJI系统状态: 主机名={hostname}")
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection(hostname, context=self.ssl_context)
            
            payload = ''
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-User-Token': self.config.DJI_API_USER_TOKEN
            }

            conn.request("GET", "/openapi/v0.1/system_status", payload, headers)
            res = conn.getresponse()
            data = res.read().decode("utf-8")

            self.logger.info(f"请求成功: 状态码={res.status}, 数据={data}")
            return json.loads(data) if data else {}

        except Exception as e:
            self.logger.error(f"请求失败: {str(e)}", exc_info=True)
            raise
        finally:
            if conn:
                conn.close()

    async def notify_wayline_upload_finished(self, project_uuid, user_token, wayline_name, object_key, request_id=None):
        """
        通知航线上传完成（异步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            wayline_name: 航线名称
            object_key: OSS对象键
            request_id: 请求ID，可选
            
        Returns:
            dict: API响应数据
        """
        try:
            self.logger.info(f"开始通知航线上传完成: {wayline_name}, object_key: {object_key}")
            self.logger.info(f"项目UUID: {project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法发送通知")
                raise ValueError("项目UUID不能为空")
                
            if not user_token:
                self.logger.error("用户Token为空，无法发送通知")
                raise ValueError("用户Token不能为空")
                
            if not object_key:
                self.logger.error("OSS对象键为空，无法发送通知")
                raise ValueError("OSS对象键不能为空")
            
            # 使用json.dumps确保正确处理中文字符
            payload = {
                "name": wayline_name,  # 使用传入的航线名称
                "object_key": object_key
            }
            payload_str = json.dumps(payload, ensure_ascii=False)
            
            # 按照Java代码设置请求头
            headers = {
                'X-Request-Id': "", # Java代码中这个字段为空
                'X-Language': "zh",
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': "application/json"
            }
            
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/wayline/finish-upload"
            self.logger.info(f"请求URL: {url}")
            self.logger.info(f"请求头: {headers}")
            self.logger.info(f"请求体: {payload_str}")
            
            request = HTTPRequest(
                url=url,
                method="POST",
                headers=headers,
                body=payload_str,
                request_timeout=0,  # 设置为0表示无超时限制，与Java代码中的setTimeouts(0, 0)一致
                validate_cert=False
            )
            
            try:
                response = await self.http_client.fetch(request)
                data = response.body.decode("utf-8")
                
                status_code = response.code
                self.logger.info(f"航线上传通知完成请求响应状态码: {status_code}")
                self.logger.info(f"航线上传通知完成请求响应体: {data[:200]}")
                
                if status_code == 200:
                    # 解析响应体
                    self.logger.info(f"航线上传通知完成成功，使用的项目UUID: {project_uuid}，object_key: {object_key}")
                    return json.loads(data) if data else {}
                else:
                    self.logger.warning(f"航线上传通知完成失败，状态码: {status_code}，使用的项目UUID: {project_uuid}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"航线上传通知完成失败，状态码: {status_code}"
                    }
                
            except HTTPError as e:
                # 捕获HTTP错误，记录详细信息
                self.logger.error(f"航线上传通知完成失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": f"航线上传通知完成失败: {str(e)}"
                }
            
        except Exception as e:
            self.logger.error(f"航线上传通知完成失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"航线上传通知完成失败: {str(e)}"
            }
            
    def notify_wayline_upload_finished_sync(self, project_uuid, user_token, wayline_name, object_key, request_id=None):
        """
        通知航线上传完成（同步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            wayline_name: 航线名称
            object_key: OSS对象键
            request_id: 请求ID，可选
            
        Returns:
            dict: API响应数据
        """
        conn = None
        try:
            self.logger.info(f"开始通知航线上传完成: {wayline_name}, object_key: {object_key}")
            self.logger.info(f"项目UUID: {project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法发送通知")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法发送通知")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
                
            if not object_key:
                self.logger.error("OSS对象键为空，无法发送通知")
                return {"success": False, "error_code": 400, "message": "OSS对象键不能为空"}
            
            # 解析URL以提取主机名
            hostname = self._parse_url(self.config.DJI_API_BASE_URL)
            
            self.logger.info(f"连接到DJI API主机: {hostname}")
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection(hostname, context=self.ssl_context)
            
            # 使用传入的航线名称
            payload = {
                "name": wayline_name,  # 使用传入的航线名称
                "object_key": object_key
            }
            payload_str = json.dumps(payload, ensure_ascii=False)
            
            # 按照Java代码设置请求头
            headers = {
                'X-Request-Id': "",  # Java代码中这个字段为空
                'X-Language': "zh",
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': "application/json"
            }
            
            self.logger.info(f"请求主机: {hostname}")
            self.logger.info(f"请求路径: /openapi/v0.1/wayline/finish-upload")
            self.logger.info(f"请求头: {headers}")
            self.logger.info(f"请求体: {payload_str}")
            
            try:
                conn.request("POST", "/openapi/v0.1/wayline/finish-upload", payload_str, headers)
                res = conn.getresponse()
                data = res.read().decode("utf-8")
                
                status_code = res.status
                self.logger.info(f"航线上传通知完成请求响应状态码: {status_code}")
                self.logger.info(f"航线上传通知完成请求响应体: {data[:200]}")
                
                if status_code == 200:
                    # 解析响应体
                    self.logger.info(f"航线上传通知完成成功，使用的项目UUID: {project_uuid}，object_key: {object_key}")
                    return json.loads(data) if data else {}
                else:
                    self.logger.warning(f"航线上传通知完成失败，状态码: {status_code}，使用的项目UUID: {project_uuid}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"航线上传通知完成失败，状态码: {status_code}"
                    }
            except Exception as e:
                self.logger.error(f"HTTP请求失败: {str(e)}")
                return {"success": False, "error_code": 500, "message": f"航线上传通知完成失败: {str(e)}"}
            
        except Exception as e:
            self.logger.error(f"航线上传通知完成失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"航线上传通知完成失败: {str(e)}"}
        finally:
            if conn:
                conn.close()

    def notify_wayline_upload_finished_requests(self, project_uuid, user_token, wayline_name, object_key, request_id=None):
        """
        使用requests库通知航线上传完成
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            wayline_name: 航线名称
            object_key: OSS对象键
            request_id: 请求ID，可选
            
        Returns:
            dict: API响应数据
        """
        try:
            self.logger.info(f"开始通知航线上传完成(requests版): {wayline_name}, object_key: {object_key}")
            self.logger.info(f"项目UUID: {project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法发送通知")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法发送通知")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
                
            if not object_key:
                self.logger.error("OSS对象键为空，无法发送通知")
                return {"success": False, "error_code": 400, "message": "OSS对象键不能为空"}
            
            # 构建完整URL - 修改这里，使用修复后的URL格式
            # 确保API基础URL格式正确
            if self.config.DJI_API_BASE_URL.startswith("http"):
                api_base_url = self.config.DJI_API_BASE_URL.rstrip('/')
            else:
                api_base_url = f"https://{self.config.DJI_API_BASE_URL.rstrip('/')}"
                
            url = f"{api_base_url}/openapi/v0.1/wayline/finish-upload"
            
            # 处理航线名称，根据司空2平台要求移除特殊字符
            # 司空2平台不允许航线名称包含以下字符：< > : " / | ? * . _ \
            # 替换所有不允许的特殊字符为空字符
            special_chars = r'[<>:"/|?*._\\]'
            cleaned_wayline_name = re.sub(special_chars, '', wayline_name)
            
            # 如果清理后的名称为空，使用默认名称
            if not cleaned_wayline_name:
                cleaned_wayline_name = f"wayline{int(time.time())}"
                
            self.logger.info(f"原始航线名称: {wayline_name}, 清理后的航线名称: {cleaned_wayline_name}")
            
            # 使用处理后的航线名称
            payload = {
                "name": cleaned_wayline_name,
                "object_key": object_key
            }
            
            # 按照Java代码设置请求头
            headers = {
                'X-Request-Id': "",
                'X-Language': "zh",
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': "application/json"
            }
            
            self.logger.info(f"请求URL: {url}")
            self.logger.info(f"请求头: {headers}")
            self.logger.info(f"请求体: {payload}")
            
            # 使用requests库发送请求
            response = requests.post(url, json=payload, headers=headers, verify=False)
            
            status_code = response.status_code
            self.logger.info(f"航线上传通知完成请求响应状态码: {status_code}")
            
            try:
                response_data = response.json() if response.text else {}
                self.logger.info(f"航线上传通知完成请求响应体: {response.text}")
            except ValueError:
                response_data = {"text": response.text}
            
            if status_code == 200:
                # 检查响应中是否包含错误码
                if response_data.get("code") == 0:
                    # 真正成功的情况
                    self.logger.info(f"航线上传通知完成成功，使用的项目UUID: {project_uuid}，object_key: {object_key}")
                    return {
                        "success": True,
                        "data": response_data,
                        "message": "航线上传通知完成成功"
                    }
                else:
                    # 虽然状态码是200，但API返回了错误码
                    error_message = f"航线上传通知完成失败，API错误码: {response_data.get('code')}, 错误信息: {response_data.get('message')}"
                    self.logger.warning(error_message)
                    
                    # 特殊处理文件名错误
                    if response_data.get("code") == 217035 and "file name" in response_data.get("message", ""):
                        self.logger.warning("检测到文件名错误，尝试使用更简单的名称重试")
                        # 使用更简单的名称重试，完全不包含任何特殊字符
                        simple_name = f"wayline{int(time.time())}"
                        self.logger.info(f"使用简化的航线名称重试: {simple_name}")
                        
                        # 更新payload并重试
                        payload["name"] = simple_name
                        retry_response = requests.post(url, json=payload, headers=headers, verify=False)
                        
                        retry_status_code = retry_response.status_code
                        self.logger.info(f"重试请求响应状态码: {retry_status_code}")
                        
                        try:
                            retry_data = retry_response.json() if retry_response.text else {}
                            self.logger.info(f"重试请求响应体: {retry_response.text}")
                            
                            if retry_status_code == 200 and retry_data.get("code") == 0:
                                self.logger.info(f"使用简化名称重试成功")
                                return {
                                    "success": True,
                                    "data": retry_data,
                                    "message": "航线上传通知完成成功(使用简化名称)",
                                    "original_error": error_message
                                }
                        except Exception as retry_error:
                            self.logger.error(f"处理重试响应时出错: {str(retry_error)}")
                    
                    # 如果重试失败或不需要重试，返回原始错误
                    return {
                        "success": False,
                        "error_code": response_data.get("code"),
                        "message": error_message,
                        "data": response_data
                    }
            else:
                error_message = f"航线上传通知完成失败，状态码: {status_code}"
                self.logger.warning(error_message)
                return {
                    "success": False,
                    "error_code": status_code,
                    "message": error_message,
                    "data": response_data
                }
            
        except Exception as e:
            error_message = f"航线上传通知完成失败: {str(e)}"
            self.logger.error(error_message, exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": error_message
            }

    async def get_project_list(self, user_token, request_id=None):
        """
        获取组织下的项目列表（异步版本）
        
        Args:
            user_token: 用户Token
            request_id: 请求ID，可选
            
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
            
            # 构建URL，包含查询参数
            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/project?page=1&page_size=10&q=test&prj_authorized_status=project-status-authorized&usage=simple&sort_column=created_at&sort_type=ASC"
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
                self.logger.info(f"获取项目列表请求响应体: {data[:200]}")
                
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
                        
                        return json_data
                    else:
                        self.logger.warning(f"获取项目列表失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                        return json_data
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
            
    def get_project_list_sync(self, user_token, request_id=None):
        """
        获取项目列表（同步版本）
        
        Args:
            user_token: 用户Token
            request_id: 请求ID，可选
            
        Returns:
            dict: 包含项目列表的响应数据
        """
        conn = None
        try:
            self.logger.info("开始获取组织下的项目列表")
            # 解析URL以提取主机名
            hostname = self._parse_url("es-flight-api-cn.djigate.com")
            
            self.logger.info(f"请求URL: {hostname}/openapi/v0.1/project")
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection(hostname, context=self.ssl_context)
            
            payload = ''
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-User-Token': user_token
            }
            
            self.logger.info(f"请求头: {headers}")
            
            conn.request("GET", "/openapi/v0.1/project", payload, headers)
            res = conn.getresponse()
            data = res.read().decode("utf-8")
            
            status_code = res.status
            self.logger.info(f"获取项目列表请求响应状态码: {status_code}")
            self.logger.info(f"获取项目列表请求响应体: {data[:200]}")
            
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
                    
                    return json_data
                else:
                    self.logger.warning(f"获取项目列表失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}")
                    return json_data
            else:
                self.logger.warning(f"获取项目列表失败，状态码: {status_code}")
                return {
                    "success": False,
                    "error_code": status_code,
                    "message": f"获取项目列表失败，状态码: {status_code}"
                }
            
        except Exception as e:
            self.logger.error(f"获取项目列表失败: {str(e)}", exc_info=True)
            return {"success": False, "error_code": 500, "message": f"获取项目列表失败: {str(e)}"}
        finally:
            if conn:
                conn.close()

    async def get_project_sts_token(self, project_uuid, user_token, request_id=None):
        """
        获取项目的存储上传凭证（异步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            request_id: 请求ID，可选
            
        Returns:
            dict: 包含STS凭证信息的字典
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
                self.logger.info(f"获取存储上传凭证请求响应状态码: {status_code}")
                self.logger.info(f"获取存储上传凭证请求响应体: {data[:200]}")
                
                if status_code == 200:
                    # 解析响应体
                    json_data = json.loads(data) if data else {}
                    
                    # 检查是否成功获取STS凭证
                    if json_data.get("code") == 0:
                        sts_data = json_data.get("data", {})
                        self.logger.info(f"成功获取存储上传凭证")
                        
                        # 提取STS凭证信息
                        return {
                            "success": True,
                            "data": sts_data,
                            "message": "成功获取存储上传凭证"
                        }
                    else:
                        error_message = f"获取存储上传凭证失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}"
                        self.logger.warning(error_message)
                        return {
                            "success": False,
                            "error_code": json_data.get("code", 500),
                            "message": error_message
                        }
                else:
                    error_message = f"获取存储上传凭证失败，状态码: {status_code}"
                    self.logger.warning(error_message)
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": error_message
                    }
                
            except HTTPError as e:
                # 捕获HTTP错误，记录详细信息
                error_message = f"获取存储上传凭证失败: {str(e)}"
                self.logger.error(error_message)
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")
                
                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": error_message
                }
            
        except Exception as e:
            error_message = f"获取存储上传凭证失败: {str(e)}"
            self.logger.error(error_message, exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": error_message
            }
            
    def get_project_sts_token_sync(self, project_uuid, user_token, request_id=None):
        """
        获取项目的STS Token（同步版本）
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            request_id: 请求ID，可选
            
        Returns:
            dict: STS Token响应数据
        """
        conn = None
        try:
            self.logger.info(f"开始获取项目存储上传凭证: 项目UUID={project_uuid}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法获取STS Token")
                return {"success": False, "error_code": 400, "message": "项目UUID不能为空"}
                
            if not user_token:
                self.logger.error("用户Token为空，无法获取STS Token")
                return {"success": False, "error_code": 400, "message": "用户Token不能为空"}
            
            # 解析URL以提取主机名
            hostname = self._parse_url("es-flight-api-cn.djigate.com")
            
            self.logger.info(f"请求URL: {hostname}/openapi/v0.1/project/sts-token")
            # 使用不验证SSL证书的上下文创建HTTPS连接
            conn = http.client.HTTPSConnection(hostname, context=self.ssl_context)
            
            payload = ''
            headers = {
                'X-Request-Id': request_id or '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token
            }
            
            self.logger.info(f"请求头: {headers}")
            
            conn.request("GET", "/openapi/v0.1/project/sts-token", payload, headers)
            res = conn.getresponse()
            data = res.read().decode("utf-8")
            
            status_code = res.status
            self.logger.info(f"获取存储上传凭证请求响应状态码: {status_code}")
            self.logger.info(f"获取存储上传凭证请求响应体: {data[:200]}")
            
            if status_code == 200:
                # 解析响应体
                json_data = json.loads(data) if data else {}
                
                # 检查是否成功获取STS凭证
                if json_data.get("code") == 0:
                    sts_data = json_data.get("data", {})
                    self.logger.info(f"成功获取存储上传凭证")
                    
                    # 提取STS凭证信息
                    return {
                        "success": True,
                        "data": sts_data,
                        "message": "成功获取存储上传凭证"
                    }
                else:
                    error_message = f"获取存储上传凭证失败，错误码: {json_data.get('code')}, 错误信息: {json_data.get('message')}"
                    self.logger.warning(error_message)
                    return {
                        "success": False,
                        "error_code": json_data.get("code", 500),
                        "message": error_message
                    }
            else:
                error_message = f"获取存储上传凭证失败，状态码: {status_code}"
                self.logger.warning(error_message)
                return {
                    "success": False,
                    "error_code": status_code,
                    "message": error_message
                }
            
        except Exception as e:
            error_message = f"获取存储上传凭证失败: {str(e)}"
            self.logger.error(error_message, exc_info=True)
            return {"success": False, "error_code": 500, "message": error_message}
        finally:
            if conn:
                conn.close()

    # 其他大疆API方法...