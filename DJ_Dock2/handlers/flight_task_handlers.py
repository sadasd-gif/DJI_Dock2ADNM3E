import tornado.web
import json
import logging
import urllib.parse
import base64
import re
from datetime import datetime

logger = logging.getLogger('FlightTaskHandlers')

class FlightTaskListHandler(tornado.web.RequestHandler):
    """
    处理获取飞行任务列表的请求
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config, flight_task_media_service):
        """初始化Handler，注入配置和服务"""
        self.config = config
        self.logger = logging.getLogger('FlightTaskListHandler')
        self.flight_task_media_service = flight_task_media_service
        self.logger.info("【日志】FlightTaskListHandler初始化完成")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.info("【日志】处理OPTIONS预检请求")

    async def get(self):
        """处理GET请求，获取飞行任务列表"""
        try:
            self.logger.info("【日志】=====================================")
            self.logger.info("【日志】接收到获取飞行任务列表请求")
            self.logger.info(f"【日志】请求方法: {self.request.method}")
            self.logger.info(f"【日志】请求URL: {self.request.uri}")
            self.logger.info(f"【日志】请求头: {dict(self.request.headers)}")
            
            # 获取所有任务记录
            self.logger.info("【日志】开始获取任务记录")
            task_records = self.flight_task_media_service.get_task_records()
            self.logger.info(f"【日志】获取到{len(task_records)}条任务记录")
            
            # 构建响应数据
            response = {
                "code": 0,
                "message": "成功获取飞行任务列表",
                "data": {
                    "list": task_records
                }
            }
            
            self.logger.info(f"【日志】发送给前端的响应数据: {json.dumps(response, ensure_ascii=False)}")
            self.write(response)
            self.logger.info("【日志】响应已成功发送到前端")
            self.logger.info("【日志】=====================================")
            
        except Exception as e:
            self.logger.error(f"【日志】处理获取飞行任务列表请求失败: {str(e)}", exc_info=True)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": {
                    "list": []
                }
            }
            self.logger.info(f"【日志】发送给前端的异常响应数据: {json.dumps(response, ensure_ascii=False)}")
            self.set_status(500)
            self.write(response)
            self.logger.info("【日志】异常响应已发送到前端")


class MediaResourceHandler(tornado.web.RequestHandler):
    """
    处理获取媒体资源的请求
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config, flight_task_media_service):
        """初始化Handler，注入配置和服务"""
        self.config = config
        self.logger = logging.getLogger('MediaResourceHandler')
        self.flight_task_media_service = flight_task_media_service
        self.backend_url = f"http://localhost:{self.config.PORT}"
        self.logger.info(f"【日志】MediaResourceHandler初始化完成，使用后端URL: {self.backend_url}")
        self.logger.info("【日志】设置CORS响应头")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.info("【日志】处理OPTIONS预检请求")
        
    def _create_direct_access_urls(self, data):
        """
        生成直接访问图片的URL（不需要代理）
        """
        self.logger.info("【日志】开始生成直接访问URL")
        if not data or not isinstance(data, dict):
            self.logger.warning("【日志】无效的数据格式，无法生成直接访问URL")
            return data
            
        # 对于每个媒体项，添加额外的 direct_preview_url 和 direct_download_url 字段
        if "list" in data and isinstance(data["list"], list):
            self.logger.info(f"【日志】处理{len(data['list'])}个媒体项")
            for i, item in enumerate(data["list"]):
                if isinstance(item, dict):
                    # 对于预览图URL，直接编码原始DJI URL
                    if "dji_preview_url" in item and item["dji_preview_url"]:
                        # 使用原始DJI URL，而不是代理URL
                        original_url = item["dji_preview_url"]
                        # 确保URL是完整的
                        if not original_url.startswith(('http://', 'https://')):
                            self.logger.warning(f"【日志】媒体项{i+1}的DJI预览URL不完整: {original_url}")
                            continue
                            
                        # 提取文件名
                        filename = item.get("name", "image.jpeg")
                        if not filename.endswith(item.get("suffix", ".jpeg")):
                            filename += item.get("suffix", ".jpeg")
                        
                        # 创建直接下载链接，确保使用正确的Base64编码
                        encoded_url = base64.urlsafe_b64encode(original_url.encode()).decode()
                        # 确保编码后的字符串有正确的填充
                        while len(encoded_url) % 4 != 0:
                            encoded_url += '='
                            
                        direct_preview_link = f"{self.backend_url}/api/direct_image/{encoded_url}/{filename}"
                        item["direct_preview_url"] = direct_preview_link
                        self.logger.info(f"【日志】媒体项{i+1}添加预览直接访问URL: {direct_preview_link[:50]}...")
                    else:
                        self.logger.warning(f"【日志】媒体项{i+1}缺少dji_preview_url，无法生成预览直接访问URL")
                    
                    # 对于原图URL
                    if "dji_original_url" in item and item["dji_original_url"]:
                        original_url = item["dji_original_url"]
                        # 确保URL是完整的
                        if not original_url.startswith(('http://', 'https://')):
                            self.logger.warning(f"【日志】媒体项{i+1}的DJI原图URL不完整: {original_url}")
                            continue
                            
                        # 提取文件名
                        filename = item.get("name", "image.jpeg")
                        if not filename.endswith(item.get("suffix", ".jpeg")):
                            filename += item.get("suffix", ".jpeg")
                        
                        # 创建直接下载链接，确保使用正确的Base64编码
                        encoded_url = base64.urlsafe_b64encode(original_url.encode()).decode()
                        # 确保编码后的字符串有正确的填充
                        while len(encoded_url) % 4 != 0:
                            encoded_url += '='
                            
                        direct_download_link = f"{self.backend_url}/api/direct_image/{encoded_url}/{filename}"
                        item["direct_download_url"] = direct_download_link
                        self.logger.info(f"【日志】媒体项{i+1}添加下载直接访问URL: {direct_download_link[:50]}...")
                    else:
                        self.logger.warning(f"【日志】媒体项{i+1}缺少dji_original_url，无法生成下载直接访问URL")
        
        self.logger.info("【日志】直接访问URL生成完成")
        return data
        
    def _proxy_image_urls(self, data):
        """
        将DJI CDN图片URL转换为使用代理服务的URL
        
        Args:
            data: 包含图片URL的数据
            
        Returns:
            dict: 转换后的数据
        """
        self.logger.info("【日志】开始转换图片URL为代理URL")
        if not data or not isinstance(data, dict):
            self.logger.warning("【日志】无效的数据格式，无法转换为代理URL")
            return data
            
        # 如果有列表，递归处理每个项目
        if "list" in data and isinstance(data["list"], list):
            self.logger.info(f"【日志】处理{len(data['list'])}个媒体项的URL")
            for i, item in enumerate(data["list"]):
                if isinstance(item, dict):
                    # 保存原始DJI URL，供直接访问使用
                    if "preview_url" in item and item["preview_url"]:
                        item["dji_preview_url"] = item["preview_url"]
                        self.logger.info(f"【日志】媒体项{i+1}保存原始预览URL: {item['preview_url'][:50]}...")
                    
                    if "original_url" in item and item["original_url"]:
                        item["dji_original_url"] = item["original_url"]
                        self.logger.info(f"【日志】媒体项{i+1}保存原始原图URL: {item['original_url'][:50]}...")
                    
                    # 处理预览图URL
                    if "preview_url" in item and item["preview_url"]:
                        original_url = item["preview_url"]
                        # 确保URL是完整的
                        if not original_url.startswith(('http://', 'https://')):
                            self.logger.warning(f"【日志】媒体项{i+1}的预览URL不完整: {original_url}")
                            continue
                            
                        encoded_url = urllib.parse.quote(original_url, safe='')
                        # 使用完整的后端URL
                        item["preview_url"] = f"{self.backend_url}/api/proxy/image?url={encoded_url}"
                        self.logger.info(f"【日志】媒体项{i+1}转换预览图URL: {original_url[:50]}... -> {item['preview_url'][:50]}...")
                    
                    # 处理原始图URL
                    if "original_url" in item and item["original_url"]:
                        original_url = item["original_url"]
                        # 确保URL是完整的
                        if not original_url.startswith(('http://', 'https://')):
                            self.logger.warning(f"【日志】媒体项{i+1}的原图URL不完整: {original_url}")
                            continue
                            
                        encoded_url = urllib.parse.quote(original_url, safe='')
                        # 使用完整的后端URL
                        item["original_url"] = f"{self.backend_url}/api/proxy/image?url={encoded_url}"
                        self.logger.info(f"【日志】媒体项{i+1}转换原始图URL: {original_url[:50]}... -> {item['original_url'][:50]}...")
        
        self.logger.info("【日志】图片URL转换完成")
        return data

    def _convert_to_frontend_format(self, dji_response):
        """
        将DJI API返回的数据转换为前端期望的格式
        
        Args:
            dji_response: DJI API返回的原始响应
            
        Returns:
            dict: 转换后符合前端期望格式的响应
        """
        self.logger.info("【日志】开始转换DJI API响应为前端期望的格式")
        
        # 初始化结果
        result = {
            "code": dji_response.get("code", 500),
            "message": "成功获取媒体资源" if dji_response.get("code") == 0 else dji_response.get("message", "获取媒体资源失败"),
            "data": {
                "media_list": []
            }
        }
        
        # 检查是否有媒体列表
        if dji_response.get("code") == 0 and "data" in dji_response and dji_response["data"] and "list" in dji_response["data"]:
            dji_media_list = dji_response["data"]["list"]
            self.logger.info(f"【日志】转换{len(dji_media_list)}个媒体项")
            
            for item in dji_media_list:
                # 获取文件名
                file_name = item.get("name", "未命名")
                if "suffix" in item and item["suffix"]:
                    if not file_name.endswith(item["suffix"]):
                        file_name += item["suffix"]
                
                # 确定文件URL - 优先使用已经处理过的代理URL
                file_url = ""
                
                # 1. 首选: 如果有preview_url且已经是代理URL (包含/api/proxy/image)
                if "preview_url" in item and item["preview_url"] and "/api/proxy/image" in item["preview_url"]:
                    file_url = item["preview_url"]
                    self.logger.info(f"【日志】使用代理预览URL: {file_url[:50]}...")
                
                # 2. 次选: 如果有direct_preview_url (应该是已经处理过的直接访问URL)
                elif "direct_preview_url" in item and item["direct_preview_url"]:
                    file_url = item["direct_preview_url"]
                    self.logger.info(f"【日志】使用直接预览URL: {file_url[:50]}...")
                
                # 3. 再次: 如果有direct_download_url
                elif "direct_download_url" in item and item["direct_download_url"]:
                    file_url = item["direct_download_url"]
                    self.logger.info(f"【日志】使用直接下载URL: {file_url[:50]}...")
                
                # 4. 最后: 如果都没有，但有原始DJI URL，创建一个代理URL
                elif "dji_preview_url" in item and item["dji_preview_url"]:
                    # 创建一个代理URL
                    encoded_url = urllib.parse.quote(item["dji_preview_url"], safe='')
                    file_url = f"{self.backend_url}/api/proxy/image?url={encoded_url}"
                    self.logger.info(f"【日志】创建新的代理URL: {file_url[:50]}...")
                
                # 5. 如果还是没有，尝试使用original_url通过代理
                elif "original_url" in item and item["original_url"]:
                    encoded_url = urllib.parse.quote(item["original_url"], safe='')
                    file_url = f"{self.backend_url}/api/proxy/image?url={encoded_url}"
                    self.logger.info(f"【日志】使用原始URL创建代理: {file_url[:50]}...")
                
                # 如果文件类型是图片，但URL为空，记录警告
                if item.get("file_type") == "image" and not file_url:
                    self.logger.warning(f"【日志】警告: 图片资源 {file_name} 没有可用的URL")
                
                # 转换时间格式
                create_time = item.get("create_at", "")
                if create_time:
                    try:
                        # 尝试将ISO格式转换为前端期望的格式
                        from datetime import datetime
                        dt = datetime.fromisoformat(create_time.replace("Z", "+00:00"))
                        create_time = dt.strftime("%Y-%m-%d %H:%M:%S")
                    except Exception as e:
                        self.logger.warning(f"【日志】转换时间格式失败: {str(e)}")
                
                # 构建前端期望的媒体项
                media_item = {
                    "file_name": file_name,
                    "file_url": file_url,
                    "file_type": item.get("file_type", "unknown"),
                    "create_time": create_time
                }
                
                # 记录转换后的媒体项
                self.logger.info(f"【日志】转换后的媒体项: {json.dumps(media_item, ensure_ascii=False)}")
                
                result["data"]["media_list"].append(media_item)
        
        self.logger.info(f"【日志】转换完成，共{len(result['data']['media_list'])}个媒体项")
        return result

    async def get(self):
        """处理GET请求，获取媒体资源"""
        try:
            self.logger.info("【日志】========== 接收到获取媒体资源请求 ==========")
            self.logger.info(f"【日志】请求方法: {self.request.method}")
            self.logger.info(f"【日志】原始请求URL: {self.request.uri}")
            self.logger.info(f"【日志】请求头: {dict(self.request.headers)}")
            
            # 记录所有查询参数
            all_query_params = {}
            for key in self.request.arguments.keys():
                value = self.get_query_argument(key)
                all_query_params[key] = value
            
            self.logger.info(f"【日志】所有查询参数: {all_query_params}")
            
            # 从URL参数获取task_uuid和wayline_uuid
            task_uuid = self.get_query_argument("task_uuid", None)
            wayline_uuid = self.get_query_argument("wayline_uuid", None)
            self.logger.info(f"【日志】提取的参数: task_uuid={task_uuid or '未提供'}, wayline_uuid={wayline_uuid or '未提供'}")
            
            if not task_uuid and not wayline_uuid:
                self.logger.warning("【日志】未提供task_uuid和wayline_uuid参数")
                response = {
                    "code": 400,
                    "message": "缺少必要的参数: task_uuid或wayline_uuid",
                    "data": {
                        "media_list": []
                    }
                }
                self.set_status(400)
                self.write(response)
                self.logger.info(f"【日志】返回400错误响应: {json.dumps(response, ensure_ascii=False)}")
                return
            
            # 检查配置中是否有用户令牌
            if not self.config.DJI_API_USER_TOKEN:
                self.logger.error("【日志】配置中没有设置DJI_API_USER_TOKEN")
                response = {
                    "code": 401,
                    "message": "未配置用户令牌(DJI_API_USER_TOKEN)，无法访问DJI API",
                    "data": {
                        "media_list": []
                    }
                }
                self.set_status(401)
                self.write(response)
                self.logger.info(f"【日志】返回401错误响应: {json.dumps(response, ensure_ascii=False)}")
                return
            
            # 调用服务获取媒体资源
            self.logger.info(f"【日志】开始调用媒体服务获取资源，使用task_uuid={task_uuid}, wayline_uuid={wayline_uuid}")
            result = self.flight_task_media_service.get_media_resource(
                task_uuid=task_uuid,
                wayline_uuid=wayline_uuid
            )
            self.logger.info(f"【日志】媒体服务返回结果: code={result['code']}, message={result['message']}")
            
            # 检查结果是否包含媒体资源
            if result['code'] == 0 and 'data' in result and result['data'] and 'list' in result['data']:
                media_list = result['data']['list']
                self.logger.info(f"【日志】成功获取到{len(media_list)}个媒体资源")
                
                # 处理媒体资源URL，添加直接访问链接
                processed_result = self._create_direct_access_urls(result)
                processed_result = self._proxy_image_urls(processed_result)
                
                # 转换为前端期望的格式
                frontend_result = self._convert_to_frontend_format(processed_result)
                
                # 记录处理后的数据结构
                self.logger.info(f"【日志】处理后的响应数据结构: {json.dumps({'code': frontend_result['code'], 'message': frontend_result['message'], 'media_list_count': len(frontend_result['data']['media_list'])}, ensure_ascii=False)}")
                
                # 返回处理后的结果
                self.write(frontend_result)
                self.logger.info("【日志】已返回处理后的媒体资源数据")
            else:
                # 返回空的媒体列表
                self.logger.info(f"【日志】API返回无媒体资源或发生错误，返回空媒体列表")
                
                empty_result = {
                    "code": result.get("code", 0),
                    "message": result.get("message", "未找到媒体资源"),
                    "data": {
                        "media_list": []
                    }
                }
                
                self.write(empty_result)
                self.logger.info(f"【日志】返回空媒体列表响应: {json.dumps(empty_result, ensure_ascii=False)}")
            
            self.logger.info("【日志】响应已成功发送到前端")
            self.logger.info("【日志】========== 媒体资源请求处理完成 ==========")
            
        except Exception as e:
            self.logger.error(f"【日志】处理获取媒体资源请求失败: {str(e)}", exc_info=True)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": {
                    "media_list": []
                }
            }
            self.set_status(500)
            self.write(response)
            self.logger.error(f"【日志】返回500错误响应: {json.dumps(response, ensure_ascii=False)}") 