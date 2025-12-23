import tornado.web
import json
import logging
import os

class ODMUploadHandler(tornado.web.RequestHandler):
    """
    处理ODM图片上传请求的处理器
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'POST, OPTIONS')

    def initialize(self, config, odm_processing_service):
        """初始化Handler，注入配置和服务"""
        self.config = config
        self.logger = logging.getLogger('ODMUploadHandler')
        self.odm_processing_service = odm_processing_service
        self.logger.info("【ODM】ODMUploadHandler初始化完成")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.debug("【ODM】处理OPTIONS预检请求")
    
    async def post(self):
        """处理POST请求，上传图片并启动ODM处理"""
        try:
            self.logger.info("【ODM】=====================================")
            self.logger.info(f"【ODM】接收到ODM图片上传请求 - {self.request.remote_ip}")
            self.logger.debug(f"【ODM】请求方法: {self.request.method}")
            self.logger.debug(f"【ODM】请求URL: {self.request.uri}")
            self.logger.debug(f"【ODM】请求头: {self.request.headers}")
            
            # 获取任务名称
            task_name = self.get_body_argument("taskName", "ODM拼接任务")
            self.logger.info(f"【ODM】任务名称: {task_name}")
            
            # 获取上传的文件
            files = self.request.files.get("files", [])
            self.logger.info(f"【ODM】上传的文件数量: {len(files)}")
            
            # 记录文件信息
            if len(files) > 0:
                file_info = []
                for i, file_obj in enumerate(files[:5]):  # 只记录前5个文件信息
                    filename = file_obj['filename']
                    content_type = file_obj['content_type']
                    size = len(file_obj['body'])
                    file_info.append(f"{filename} ({content_type}, {size/1024:.2f} KB)")
                
                self.logger.info(f"【ODM】文件示例: {', '.join(file_info)}")
                if len(files) > 5:
                    self.logger.info(f"【ODM】...还有 {len(files) - 5} 个文件")
            
            if not files:
                self.logger.warning("【ODM】未上传任何文件")
                self.set_status(400)
                response = {
                    "code": 400,
                    "message": "请上传图片文件",
                    "data": None
                }
                self.write(response)
                self.logger.info(f"【ODM】响应: {response}")
                return
            
            # 创建ODM任务
            self.logger.info(f"【ODM】开始创建ODM任务: {task_name}")
            result = self.odm_processing_service.create_task(task_name, files)
            
            if result['success']:
                self.logger.info(f"【ODM】ODM任务创建成功: {result['task_id']}")
                response = {
                    "code": 0,
                    "message": result['message'],
                    "data": {
                        "task_id": result['task_id'],
                        "file_count": result['file_count'],
                        "name": task_name
                    }
                }
                self.write(response)
                self.logger.info(f"【ODM】响应: {response}")
            else:
                self.logger.error(f"【ODM】ODM任务创建失败: {result['message']}")
                self.set_status(400)
                response = {
                    "code": 400,
                    "message": result['message'],
                    "data": None
                }
                self.write(response)
                self.logger.info(f"【ODM】响应: {response}")
            
            self.logger.info("【ODM】=====================================")
            
        except Exception as e:
            self.logger.error(f"【ODM】处理ODM图片上传请求失败: {str(e)}", exc_info=True)
            self.set_status(500)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": None
            }
            self.write(response)
            self.logger.info(f"【ODM】错误响应: {response}")


class ODMTaskStatusHandler(tornado.web.RequestHandler):
    """
    处理ODM任务状态查询请求的处理器
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config, odm_processing_service):
        """初始化Handler，注入配置和服务"""
        self.config = config
        self.logger = logging.getLogger('ODMTaskStatusHandler')
        self.odm_processing_service = odm_processing_service
        self.logger.info("【ODM】ODMTaskStatusHandler初始化完成")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.debug("【ODM】处理OPTIONS预检请求")
    
    async def get(self, task_id=None):
        """处理GET请求，获取ODM任务状态"""
        try:
            self.logger.info("【ODM】=====================================")
            self.logger.info(f"【ODM】接收到ODM任务状态查询请求 - {self.request.remote_ip}")
            self.logger.debug(f"【ODM】请求方法: {self.request.method}")
            self.logger.debug(f"【ODM】请求URL: {self.request.uri}")
            
            # 如果提供了任务ID，获取特定任务的状态
            if task_id:
                self.logger.info(f"【ODM】查询特定任务状态: {task_id}")
                result = self.odm_processing_service.get_task_status(task_id)
                
                if result['success']:
                    self.logger.info(f"【ODM】任务状态: {result['status']}, 进度: {result['progress']}%")
                    
                    # 打印完整的结果对象，帮助调试
                    self.logger.info(f"【ODM】完整的任务状态结果: {json.dumps(result, ensure_ascii=False)}")
                    
                    response = {
                        "code": 0,
                        "message": "",
                        "data": {
                            "task_id": result['task_id'],
                            "status": result['status'],
                            "progress": result['progress'],
                            "message": result['message'],
                            "result_path": result['result_path'],
                            "name": result['name'],
                            "created_at": result['created_at'],
                            "file_count": result['file_count']
                        }
                    }
                    
                    # 如果有预览和web访问URL，添加到响应中
                    if 'preview_url' in result:
                        response['data']['preview_url'] = result['preview_url']
                    if 'web_url' in result:
                        response['data']['web_url'] = result['web_url']
                    
                    # 添加NodeODM任务ID和ZIP下载URL
                    if 'nodeodm_task_id' in result:
                        response['data']['nodeodm_task_id'] = result['nodeodm_task_id']
                    
                    # 确保包含zip_download_url字段
                    if 'zip_download_url' in result:
                        response['data']['zip_download_url'] = result['zip_download_url']
                    
                    # 如果有ZIP文件，添加zip_url字段
                    if result['status'] == 'completed' and 'zip_path' in result:
                        response['data']['zip_url'] = f"/api/odm/download/{task_id}?type=zip"
                    
                    # 记录最终响应内容
                    self.logger.info(f"【ODM】最终响应内容: {json.dumps(response, ensure_ascii=False)}")
                    
                    self.write(response)
                    self.logger.debug(f"【ODM】响应: {response}")
                else:
                    self.logger.warning(f"【ODM】任务不存在: {task_id}")
                    self.set_status(404)
                    response = {
                        "code": 404,
                        "message": result['message'],
                        "data": None
                    }
                    self.write(response)
                    self.logger.info(f"【ODM】响应: {response}")
            else:
                # 获取所有任务
                self.logger.info("【ODM】查询所有任务状态")
                tasks = self.odm_processing_service.get_all_tasks()
                
                response = {
                    "code": 0,
                    "message": "",
                    "data": {
                        "tasks": tasks
                    }
                }
                self.write(response)
                self.logger.info(f"【ODM】返回任务列表，共 {len(tasks)} 个任务")
                
                # 记录任务状态统计
                status_counts = {}
                for task in tasks:
                    status = task['status']
                    status_counts[status] = status_counts.get(status, 0) + 1
                
                self.logger.info(f"【ODM】任务状态统计: {status_counts}")
            
            self.logger.info("【ODM】=====================================")
            
        except Exception as e:
            self.logger.error(f"【ODM】查询ODM任务状态失败: {str(e)}", exc_info=True)
            self.set_status(500)
            response = {
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": None
            }
            self.write(response)
            self.logger.info(f"【ODM】错误响应: {response}")


class ODMDownloadHandler(tornado.web.RequestHandler):
    """
    处理ODM结果下载请求的处理器
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, config, odm_processing_service):
        """初始化Handler，注入配置和服务"""
        self.config = config
        self.logger = logging.getLogger('ODMDownloadHandler')
        self.odm_processing_service = odm_processing_service
        self.logger.info("【ODM】ODMDownloadHandler初始化完成")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.debug("【ODM】处理OPTIONS预检请求")
    
    async def get(self, task_id):
        """处理GET请求，下载ODM处理结果"""
        try:
            self.logger.info("【ODM】=====================================")
            self.logger.info(f"【ODM】接收到ODM结果下载请求 - {self.request.remote_ip}")
            self.logger.info(f"【ODM】下载任务ID: {task_id}")
            
            # 获取下载类型参数
            download_type = self.get_query_argument("type", "default")
            self.logger.info(f"【ODM】下载类型: {download_type}")
            
            # 检查是否需要强制ZIP格式下载
            force_zip = download_type.lower() == "zip"
            if force_zip:
                self.logger.info("【ODM】用户请求ZIP格式下载")
            
            # 获取任务结果
            result = self.odm_processing_service.get_task_result(task_id)
            
            if not result['success']:
                self.logger.warning(f"【ODM】{result['message']}")
                self.set_status(404)
                self.write({
                    "code": 404,
                    "message": result['message'],
                    "data": None
                })
                return
            
            # 获取文件路径
            file_path = result['result_path']
            file_name = result['file_name']
            
            # 如果用户请求ZIP格式但结果非ZIP，尝试找到或生成ZIP文件
            if force_zip and not file_path.lower().endswith('.zip'):
                try:
                    # 尝试从任务记录中获取ZIP路径
                    task = self.odm_processing_service.tasks.get(task_id)
                    if task and 'zip_path' in task and os.path.exists(task['zip_path']):
                        self.logger.info(f"【ODM】找到ZIP文件: {task['zip_path']}，准备下载")
                        file_path = task['zip_path']
                        file_name = os.path.basename(file_path)
                    else:
                        # 如果没有现成ZIP文件，请求用户使用正常下载方式
                        self.logger.warning(f"【ODM】未找到ZIP文件，将使用原始格式下载")
                    
                except Exception as e:
                    self.logger.warning(f"【ODM】尝试获取ZIP文件路径失败: {str(e)}")
                    # 继续使用原始文件路径
            
            # 检查文件是否存在
            if not os.path.exists(file_path):
                self.logger.warning(f"【ODM】结果文件不存在: {file_path}")
                self.set_status(404)
                self.write({
                    "code": 404,
                    "message": "结果文件不存在",
                    "data": None
                })
                return
            
            # 尝试打开文件进行测试，确保可访问
            try:
                with open(file_path, 'rb') as test_f:
                    test_f.read(1)
            except Exception as e:
                self.logger.error(f"【ODM】文件无法访问: {file_path}, 错误: {str(e)}")
                self.set_status(500)
                self.write({
                    "code": 500,
                    "message": f"文件无法访问: {str(e)}",
                    "data": None
                })
                return
            
            # 设置响应头
            content_type = 'application/zip' if file_path.endswith('.zip') else 'application/octet-stream'
            self.set_header('Content-Type', content_type)
            self.set_header('Content-Disposition', f'attachment; filename="{file_name}"')
            
            # 读取文件并发送，使用块读取避免大文件内存占用
            try:
                chunk_size = 4096  # 4KB块
                with open(file_path, 'rb') as f:
                    while True:
                        chunk = f.read(chunk_size)
                        if not chunk:
                            break
                        self.write(chunk)
                        await self.flush()  # 确保数据立即发送到客户端
            
                self.logger.info(f"【ODM】成功下载文件: {file_path}")
            
            except Exception as e:
                self.logger.error(f"【ODM】文件传输过程中出错: {str(e)}")
                # 由于已经开始传输数据，无法设置新的状态码，但会记录错误
                # 客户端应该接收到不完整的文件并报错
            
            self.logger.info("【ODM】=====================================")
            
        except Exception as e:
            self.logger.error(f"【ODM】下载ODM结果失败: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": None
            })


class ODMRedirectHandler(tornado.web.RequestHandler):
    """
    处理ODM重定向请求的处理器
    """
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Credentials", "true")  # 已经是true了
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')

    def initialize(self, config):
        """初始化Handler，注入配置"""
        self.config = config
        self.logger = logging.getLogger('ODMRedirectHandler')
        self.odm_external_url = "http://localhost:3000"
        self.logger.info("【ODM】ODMRedirectHandler初始化完成")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
        self.logger.debug("【ODM】处理OPTIONS预检请求")
    
    async def get(self):
        """处理GET请求，重定向到ODM外部服务"""
        try:
            self.logger.info("【ODM】=====================================")
            self.logger.info(f"【ODM】接收到ODM页面请求 - {self.request.remote_ip}")
            self.logger.info(f"【ODM】重定向到外部ODM服务: {self.odm_external_url}")
            
            # 重定向到外部ODM服务
            self.redirect(self.odm_external_url)
            
            self.logger.info("【ODM】=====================================")
            
        except Exception as e:
            self.logger.error(f"【ODM】重定向到ODM服务失败: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"服务器内部错误: {str(e)}",
                "data": None
            }) 