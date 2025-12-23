import logging
import http.client
import json
import re
import os
from tornado.httpclient import AsyncHTTPClient, HTTPRequest, HTTPError
from urllib.parse import quote  # 用于URL编码文件名


class WaylineFinishUploadNotifyService:
    """
    航线上传完成通知服务，单独处理航线上传完成通知
    """

    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('WaylineFinishUploadNotifyService')
        self.http_client = AsyncHTTPClient()

    def sanitize_wayline_name(self, name):
        """
        清理航线名称，移除不允许的特殊字符

        Args:
            name: 原始航线名称

        Returns:
            str: 清理后的航线名称
        """
        # 检查文件是否有扩展名
        base_name = name
        extension = ""
        
        if name.lower().endswith('.kmz'):
            base_name = name[:-4]  # 去掉 .kmz
            extension = ".kmz"
            
        # 移除这些特殊字符: < > : " / | ? * \ _  .
        invalid_chars = r'[<>:"/|?*\\\\_\.]'
        sanitized_name = re.sub(invalid_chars, '', base_name)
        
        # 将下划线替换为连字符
        sanitized_name = sanitized_name.replace('_', '-')

        # 如果清理后的名称为空，使用默认名称
        if not sanitized_name:
            sanitized_name = "Wayline"

        # 重新添加扩展名
        return sanitized_name + extension

    async def notify_wayline_finish_upload(self, project_uuid, user_token, object_key_prefix, original_filename):
        """
        通知航线上传完成（异步版本）

        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            object_key_prefix: 对象键前缀
            original_filename: 原始文件名

        Returns:
            dict: 通知结果
        """
        try:
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "项目UUID不能为空"
                }

            if not user_token:
                self.logger.error("用户Token为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "用户Token不能为空"
                }

            if not object_key_prefix:
                self.logger.error("对象键前缀为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "对象键前缀不能为空"
                }

            if not original_filename:
                self.logger.error("原始文件名为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "原始文件名不能为空"
                }

            # 清理并准备文件名
            cleaned_filename = self.sanitize_wayline_name(original_filename)
            self.logger.info(f"清理后的文件名: {cleaned_filename}")

            # 确保object_key_prefix以斜杠结尾
            if not object_key_prefix.endswith('/'):
                object_key_prefix += '/'

            # 构建完整的object_key
            object_key = f"{object_key_prefix}{cleaned_filename}"
            self.logger.info(f"构建的object_key: {object_key}")

            # 构建请求体 - 使用原始文件名作为航线名称，而不是固定名称
            # 移除文件扩展名作为航线名称
            wayline_name = os.path.splitext(original_filename)[0]
            request_body = {
                "name": wayline_name,  # 使用原始文件名（不含扩展名）作为航线名称
                "object_key": object_key
            }

            payload_str = json.dumps(request_body, ensure_ascii=False)

            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'X-User-Token': user_token,
                'Content-Type': 'application/json'
            }

            url = "https://es-flight-api-cn.djigate.com/openapi/v0.1/wayline/finish-upload"
            self.logger.info(f"航线上传完成通知 - 请求URL: {url}")
            self.logger.info(f"航线上传完成通知 - 项目UUID: {project_uuid}")
            self.logger.info(f"航线上传完成通知 - 请求头: {headers}")
            self.logger.info(f"航线上传完成通知 - 请求体: {payload_str}")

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
                self.logger.info(f"航线上传完成通知 - 响应状态码: {status_code}")
                self.logger.info(f"航线上传完成通知 - 响应内容: {data}")

                if status_code == 200:
                    json_data = json.loads(data) if data else {}
                    self.logger.info(
                        f"航线上传完成通知成功 - 响应码: {json_data.get('code')}, 消息: {json_data.get('message')}")
                    return {
                        "success": True,
                        "data": json_data,
                        "message": "航线上传完成通知成功"
                    }
                else:
                    self.logger.warning(f"航线上传完成通知失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"航线上传完成通知失败，状态码: {status_code}"
                    }

            except HTTPError as e:
                self.logger.error(f"航线上传完成通知请求失败: {str(e)}")
                if hasattr(e, 'response') and e.response:
                    try:
                        error_data = e.response.body.decode('utf-8')
                        self.logger.error(f"错误响应内容: {error_data}")
                    except:
                        self.logger.error("无法解析错误响应内容")

                return {
                    "success": False,
                    "error_code": e.code if hasattr(e, 'code') else 500,
                    "message": f"航线上传完成通知失败: {str(e)}"
                }

        except Exception as e:
            self.logger.error(f"航线上传完成通知失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"航线上传完成通知失败: {str(e)}"
            }

    def notify_wayline_finish_upload_sync(self, project_uuid, user_token, object_key_prefix, original_filename):
        """
        通知航线上传完成（同步版本）

        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            object_key_prefix: 对象键前缀
            original_filename: 原始文件名

        Returns:
            dict: 通知结果
        """
        conn = None
        try:
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "项目UUID不能为空"
                }

            if not user_token:
                self.logger.error("用户Token为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "用户Token不能为空"
                }

            if not object_key_prefix:
                self.logger.error("对象键前缀为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "对象键前缀不能为空"
                }

            if not original_filename:
                self.logger.error("原始文件名为空，无法发送通知")
                return {
                    "success": False,
                    "error_code": 400,
                    "message": "原始文件名不能为空"
                }

            # 清理并准备文件名
            cleaned_filename = self.sanitize_wayline_name(original_filename)
            self.logger.info(f"清理后的文件名: {cleaned_filename}")

            # 确保object_key_prefix以斜杠结尾
            if not object_key_prefix.endswith('/'):
                object_key_prefix += '/'

            # 构建完整的object_key
            object_key = f"{object_key_prefix}{cleaned_filename}"
            self.logger.info(f"构建的object_key: {object_key}")

            # 构建请求体 - 使用原始文件名作为航线名称，而不是固定名称
            # 移除文件扩展名作为航线名称
            wayline_name = os.path.splitext(original_filename)[0]
            request_body = {
                "name": wayline_name,  # 使用原始文件名（不含扩展名）作为航线名称
                "object_key": object_key
            }

            payload_str = json.dumps(request_body, ensure_ascii=False)

            conn = http.client.HTTPSConnection("es-flight-api-cn.djigate.com")

            # 设置请求头
            headers = {
                'X-Request-Id': '',
                'X-Language': 'zh',
                'X-Project-Uuid': project_uuid,
                'Content-Type': 'application/json',
                'X-User-Token': user_token
            }

            self.logger.info(f"航线上传完成通知 - 请求主机: es-flight-api-cn.djigate.com")
            self.logger.info(f"航线上传完成通知 - 请求路径: /openapi/v0.1/wayline/finish-upload")
            self.logger.info(f"航线上传完成通知 - 项目UUID: {project_uuid}")
            self.logger.info(f"航线上传完成通知 - 请求头: {headers}")
            self.logger.info(f"航线上传完成通知 - 请求体: {payload_str}")

            try:
                conn.request("POST", "/openapi/v0.1/wayline/finish-upload", payload_str, headers)
                res = conn.getresponse()
                data = res.read().decode("utf-8")

                status_code = res.status
                self.logger.info(f"航线上传完成通知 - 响应状态码: {status_code}")
                self.logger.info(f"航线上传完成通知 - 响应内容: {data}")

                if status_code == 200:
                    json_data = json.loads(data) if data else {}
                    self.logger.info(
                        f"航线上传完成通知成功 - 响应码: {json_data.get('code')}, 消息: {json_data.get('message')}")
                    return {
                        "success": True,
                        "data": json_data,
                        "message": "航线上传完成通知成功"
                    }
                else:
                    self.logger.warning(f"航线上传完成通知失败，状态码: {status_code}")
                    return {
                        "success": False,
                        "error_code": status_code,
                        "message": f"航线上传完成通知失败，状态码: {status_code}"
                    }

            except Exception as e:
                self.logger.error(f"航线上传完成通知请求失败: {str(e)}")
                return {
                    "success": False,
                    "error_code": 500,
                    "message": f"航线上传完成通知失败: {str(e)}"
                }

            finally:
                if conn:
                    conn.close()

        except Exception as e:
            self.logger.error(f"航线上传完成通知失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": f"航线上传完成通知失败: {str(e)}"
            }