import os
import json
import logging
import tornado.web
import tornado.gen
from tornado.web import HTTPError
from datetime import datetime

logger = logging.getLogger('AIHandler')

class AIAnalyzeHandler(tornado.web.RequestHandler):
    """处理AI分析请求的处理器"""
    
    def initialize(self, config, ai_analysis_service):
        self.config = config
        self.ai_analysis_service = ai_analysis_service
        
    def set_default_headers(self):
        # 设置CORS头
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        
    def options(self):
        # 处理CORS预检请求
        self.set_status(204)
        self.finish()
    
    async def post(self):
        """
        上传图像进行AI分析
        
        请求参数:
        - task_name: 任务名称
        - before_image: 前时相TIFF图像文件
        - after_image: 后时相TIFF图像文件
        
        响应:
        - analysis_id: 分析任务ID
        - task_name: 任务名称
        - status: 任务状态
        """
        try:
            logger.info("【AI分析】接收到AI分析请求")
            
            # 验证请求参数
            if not self.request.files:
                logger.warning("【AI分析】请求中没有文件")
                raise HTTPError(400, "请求中没有文件")
                
            # 检查必要的文件是否存在
            if "before_image" not in self.request.files:
                logger.warning("【AI分析】缺少前时相图像文件")
                raise HTTPError(400, "缺少前时相图像文件")
                
            if "after_image" not in self.request.files:
                logger.warning("【AI分析】缺少后时相图像文件")
                raise HTTPError(400, "缺少后时相图像文件")
                
            # 获取任务名称
            task_name = self.get_argument("task_name", f"变化检测_{datetime.now().strftime('%Y%m%d%H%M%S')}")
            logger.info(f"【AI分析】任务名称: {task_name}")
            
            # 获取上传的图像文件
            before_image_file = self.request.files["before_image"][0]
            after_image_file = self.request.files["after_image"][0]
            
            # 检查文件类型
            before_filename = before_image_file.filename
            after_filename = after_image_file.filename
            
            # 检查文件扩展名
            valid_extensions = ['.tif', '.tiff', '.TIF', '.TIFF']
            before_ext = os.path.splitext(before_filename)[1]
            after_ext = os.path.splitext(after_filename)[1]
            
            if before_ext not in valid_extensions:
                logger.warning(f"【AI分析】前时相图像文件格式不支持: {before_ext}")
                raise HTTPError(400, f"前时相图像文件格式不支持，仅支持TIFF格式: {before_ext}")
                
            if after_ext not in valid_extensions:
                logger.warning(f"【AI分析】后时相图像文件格式不支持: {after_ext}")
                raise HTTPError(400, f"后时相图像文件格式不支持，仅支持TIFF格式: {after_ext}")
            
            logger.info(f"【AI分析】接收到前时相图像: {before_filename}, 大小: {len(before_image_file.body)/1024:.2f} KB")
            logger.info(f"【AI分析】接收到后时相图像: {after_filename}, 大小: {len(after_image_file.body)/1024:.2f} KB")
            
            # 创建临时文件目录
            temp_dir = os.path.join(self.config.TEMP_DIR, "ai_uploads")
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir)
            
            # 保存上传的图像到临时文件
            before_image_path = os.path.join(temp_dir, f"before_{before_filename}")
            after_image_path = os.path.join(temp_dir, f"after_{after_filename}")
            
            try:
                # 写入前时相图像文件
                with open(before_image_path, "wb") as f:
                    f.write(before_image_file.body)
                logger.info(f"【AI分析】成功保存前时相图像到临时文件: {before_image_path}")
                
                # 写入后时相图像文件
                with open(after_image_path, "wb") as f:
                    f.write(after_image_file.body)
                logger.info(f"【AI分析】成功保存后时相图像到临时文件: {after_image_path}")
            
                # 创建分析任务
                try:
                    analysis_id = self.ai_analysis_service.create_task(task_name, before_image_path, after_image_path)
                    
                    # 获取任务信息
                    task = self.ai_analysis_service.get_task(analysis_id)
                    
                    # 返回响应
                    self.set_header("Content-Type", "application/json")
                    self.write({
                        "code": 0,
                        "message": "图片上传成功，分析请求已提交",
                        "data": {
                            "analysis_id": analysis_id,
                            "task_name": task_name,
                            "status": "pending"
                        }
                    })
                    
                    logger.info(f"【AI分析】成功创建分析任务: {analysis_id}")
                except FileNotFoundError as e:
                    logger.error(f"【AI分析】文件不存在: {str(e)}")
                    raise HTTPError(400, f"文件不存在: {str(e)}")
                except ValueError as e:
                    logger.error(f"【AI分析】文件无效: {str(e)}")
                    raise HTTPError(400, f"文件无效: {str(e)}")
                except IOError as e:
                    logger.error(f"【AI分析】文件操作失败: {str(e)}")
                    raise HTTPError(500, f"文件操作失败: {str(e)}")
            finally:
                # 清理临时文件
                try:
                    if os.path.exists(before_image_path):
                        os.remove(before_image_path)
                        logger.info(f"【AI分析】已清理临时文件: {before_image_path}")
                except:
                    pass
                    
                try:
                    if os.path.exists(after_image_path):
                        os.remove(after_image_path)
                        logger.info(f"【AI分析】已清理临时文件: {after_image_path}")
                except:
                    pass
            
        except HTTPError as e:
            logger.error(f"【AI分析】请求参数错误: {str(e)}")
            self.set_status(e.status_code)
            self.write({
                "code": e.status_code,
                "message": e.log_message,
                "data": None
            })
        except Exception as e:
            logger.error(f"【AI分析】处理分析请求失败: {str(e)}")
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"处理分析请求失败: {str(e)}",
                "data": None
            })


class AITaskStatusHandler(tornado.web.RequestHandler):
    """处理AI分析任务状态请求的处理器"""
    
    def initialize(self, config, ai_analysis_service):
        self.config = config
        self.ai_analysis_service = ai_analysis_service
        
    def set_default_headers(self):
        # 设置CORS头
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        
    def options(self, analysis_id=None):
        # 处理CORS预检请求
        self.set_status(204)
        self.finish()
    
    async def get(self, analysis_id=None):
        """
        获取AI分析任务状态
        
        路径参数:
        - analysis_id: 分析任务ID (可选，如果不提供则返回所有任务)
        
        响应:
        - 如果提供了analysis_id，返回单个任务信息
        - 如果没有提供analysis_id，返回所有任务列表
        """
        try:
            logger.info(f"【AI分析】接收到任务状态查询请求: {analysis_id if analysis_id else '所有任务'}")
            
            if analysis_id:
                # 获取单个任务信息
                task = self.ai_analysis_service.get_task(analysis_id)
                if not task:
                    logger.warning(f"【AI分析】未找到任务: {analysis_id}")
                    raise HTTPError(404, f"未找到任务ID: {analysis_id}")
                
                # 构建响应数据
                response_data = {
                    "analysis_id": task.get("analysis_id", task.get("task_id", "")),
                    "task_name": task.get("task_name", task.get("name", "")),
                    "status": task["status"],
                    "progress": task.get("progress", 0),
                    "message": task.get("message", "")
                }
                
                # 如果任务已完成，添加结果URL
                if task["status"] == "completed":
                    response_data["result_path"] = f"/api/ai/result/{analysis_id}"
                
                # 返回任务信息
                self.set_header("Content-Type", "application/json")
                self.write({
                    "code": 0,
                    "message": "",
                    "data": response_data
                })
                
                logger.info(f"【AI分析】返回任务状态: {task['status']}, 进度: {task.get('progress', 0)}%")
                
            else:
                # 获取所有任务列表
                tasks = self.ai_analysis_service.get_all_tasks()
                
                # 仅返回任务列表所需的字段
                task_list = []
                for task in tasks:
                    task_list.append({
                        "analysis_id": task.get("analysis_id", task.get("task_id", "")),
                        "task_name": task.get("task_name", task.get("name", "")),
                        "status": task["status"],
                        "created_at": task["created_at"],
                        "progress": task.get("progress", 0),
                        "message": task.get("message", "")
                    })
                
                # 返回任务列表
                self.set_header("Content-Type", "application/json")
                self.write({
                    "code": 0,
                    "message": "",
                    "data": {
                        "tasks": task_list
                    }
                })
                
                logger.info(f"【AI分析】返回任务列表，共 {len(task_list)} 个任务")
                
        except HTTPError as e:
            self.set_status(e.status_code)
            self.write({
                "code": e.status_code,
                "message": e.log_message,
                "data": None
            })
        except Exception as e:
            logger.error(f"【AI分析】获取任务状态失败: {str(e)}")
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取任务状态失败: {str(e)}",
                "data": None
            })


class AIResultHandler(tornado.web.RequestHandler):
    """处理AI分析结果请求的处理器"""
    
    def initialize(self, config, ai_analysis_service):
        self.config = config
        self.ai_analysis_service = ai_analysis_service
        
    def set_default_headers(self):
        # 设置CORS头
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        
    def options(self, analysis_id):
        # 处理CORS预检请求
        self.set_status(204)
        self.finish()
    
    async def get(self, analysis_id):
        """
        获取AI分析结果
        
        路径参数:
        - analysis_id: 分析任务ID
        
        响应:
        - 分析结果详情
        """
        try:
            logger.info(f"【AI分析】接收到分析结果查询请求: {analysis_id}")
            
            # 获取任务信息
            task = self.ai_analysis_service.get_task(analysis_id)
            if not task:
                logger.warning(f"【AI分析】未找到任务: {analysis_id}")
                raise HTTPError(404, f"未找到任务ID: {analysis_id}")
            
            # 检查任务是否已完成
            if task["status"] != "completed":
                logger.warning(f"【AI分析】任务尚未完成: {analysis_id}, 当前状态: {task['status']}")
                raise HTTPError(400, f"任务尚未完成，当前状态: {task['status']}")
            
            # 构建详细的结果响应
            result_data = {
                "analysis_id": task.get("analysis_id", task.get("task_id", "")),
                "task_name": task.get("task_name", task.get("name", "")),
                "status": task["status"],
                "progress": task.get("progress", 100),
                "message": task.get("message", "分析完成"),
                "result_preview_url": task.get("result_preview_url", ""),
                "result_overlay_url": task.get("result_overlay_url", ""),
                "statistics": task.get("statistics", {
                    "change_detection": {
                        "increased": 0,
                        "decreased": 0,
                        "unchanged": 0
                    },
                    "area_statistics": {
                        "total_area": 0,
                        "changed_area": 0,
                        "change_percentage": 0
                    }
                }),
                "ai_insights": task.get("ai_insights", []),
                "download_url": f"/api/ai/download/{analysis_id}?format=zip"
            }
            
            # 返回分析结果
            self.set_header("Content-Type", "application/json")
            self.write({
                "code": 0,
                "message": "",
                "data": result_data
            })
            
            logger.info(f"【AI分析】返回任务结果: {analysis_id}")
            
        except HTTPError as e:
            self.set_status(e.status_code)
            self.write({
                "code": e.status_code,
                "message": e.log_message,
                "data": None
            })
        except Exception as e:
            logger.error(f"【AI分析】获取分析结果失败: {str(e)}")
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取分析结果失败: {str(e)}",
                "data": None
            })


class AIDownloadHandler(tornado.web.RequestHandler):
    """处理AI分析结果下载请求的处理器"""
    
    def initialize(self, config, ai_analysis_service):
        self.config = config
        self.ai_analysis_service = ai_analysis_service
        
    def set_default_headers(self):
        # 设置CORS头
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")  # 明确允许前端来源
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Credentials", "true")  # 启用凭证
        
    def options(self, analysis_id):
        # 处理CORS预检请求
        self.set_status(204)
        self.finish()
    
    async def get(self, analysis_id):
        """
        下载AI分析结果
        
        路径参数:
        - analysis_id: 分析任务ID
        
        查询参数:
        - format: 结果格式，可选值: zip, json
        
        响应:
        - 文件下载流
        """
        try:
            logger.info(f"【AI分析】接收到分析结果下载请求: {analysis_id}")
            
            # 获取结果格式
            format_type = self.get_argument("format", "zip")
            logger.info(f"【AI分析】下载格式: {format_type}")
            
            # 检查任务是否存在
            task = self.ai_analysis_service.get_task(analysis_id)
            if not task:
                logger.warning(f"【AI分析】未找到任务: {analysis_id}")
                raise HTTPError(404, f"未找到任务ID: {analysis_id}")
            
            # 检查任务是否已完成
            if task["status"] != "completed":
                logger.warning(f"【AI分析】任务尚未完成: {analysis_id}, 当前状态: {task['status']}")
                raise HTTPError(400, f"任务尚未完成，当前状态: {task['status']}")
            
            # 准备下载文件
            if format_type.lower() == "zip":
                # 创建ZIP文件
                try:
                    zip_path = self.ai_analysis_service.create_result_zip(analysis_id)
                    if not zip_path or not os.path.exists(zip_path):
                        logger.warning(f"【AI分析】创建ZIP文件失败: {analysis_id}")
                        raise HTTPError(500, "创建ZIP文件失败")
                        
                    # 设置响应头
                    filename = f"ai_analysis_{analysis_id}.zip"
                    self.set_header("Content-Type", "application/zip")
                    self.set_header("Content-Disposition", f'attachment; filename="{filename}"')
                    
                    # 返回文件内容
                    with open(zip_path, "rb") as f:
                        self.write(f.read())
                        
                    logger.info(f"【AI分析】成功下载ZIP结果文件: {analysis_id}")
                except Exception as e:
                    logger.error(f"【AI分析】创建ZIP文件失败: {str(e)}")
                    raise HTTPError(500, f"创建ZIP文件失败: {str(e)}")
            else:
                # 获取JSON结果文件路径
                result_path = self.ai_analysis_service.get_task_result_path(analysis_id, "result")
                
                if not result_path or not os.path.exists(result_path):
                    logger.warning(f"【AI分析】未找到结果文件: {analysis_id}")
                    raise HTTPError(404, "未找到结果文件")
                
                # 设置响应头
                filename = f"ai_analysis_{analysis_id}.json"
                self.set_header("Content-Type", "application/json")
                self.set_header("Content-Disposition", f'attachment; filename="{filename}"')
                
                # 返回文件内容
                with open(result_path, "rb") as f:
                    self.write(f.read())
                    
                logger.info(f"【AI分析】成功下载JSON结果文件: {analysis_id}")
                
        except HTTPError as e:
            self.set_status(e.status_code)
            self.write({
                "code": e.status_code,
                "message": e.log_message,
                "data": None
            })
        except Exception as e:
            logger.error(f"【AI分析】下载分析结果失败: {str(e)}")
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"下载分析结果失败: {str(e)}",
                "data": None
            }) 