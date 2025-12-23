import base64
import os
import smtplib
import subprocess
from email.mime.text import MIMEText
from email.utils import formataddr
from typing import Tuple, Optional
import uuid
import datetime
import json
import traceback
import time
import shutil

import tornado.web
import tornado.ioloop
import pandas as pd
from openai import OpenAI
from tornado.escape import json_decode
from tornado.httpclient import AsyncHTTPClient


# 添加CORS支持的基础处理器
class BaseHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with,content-type")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS, PUT, DELETE")
    
    def options(self, *args, **kwargs):
        # 处理OPTIONS请求
        self.set_status(204)
        self.finish()
    
    def write_error(self, status_code, **kwargs):
        """重写错误处理方法，确保统一的错误响应格式"""
        error_data = {
            "code": status_code,
            "message": self._reason,
            "data": None
        }
        
        # 如果是调试模式，添加异常信息
        if self.settings.get("serve_traceback") and "exc_info" in kwargs:
            error_data["traceback"] = traceback.format_exception(*kwargs["exc_info"])
        
        self.set_header('Content-Type', 'application/json')
        self.finish(json.dumps(error_data))

# 邮件发送功能
def send_email_to_admin(email_content, is_html=False):
    """
    通过163邮箱发送邮件到指定QQ邮箱（固定收件人和主题）

    参数:
        email_content (str): 邮件正文内容
        is_html (bool): 是否为HTML格式内容

    返回:
        dict: 包含发送状态和消息的字典，格式为:
              {'status': 'success'|'error', 'message': str}
    """
    # 固定配置信息
    config = {
        'mail_host': 'smtp.163.com',
        'mail_port': 465,  # SSL加密端口
        'mail_user': 'a2027621079',
        'mail_pass': 'CRU9wRjwJacRpLRc',  # 实际使用时建议加密存储
        'sender_email': 'a2027621079@163.com',
        'sender_name': '系统通知',
        'to_email': '2027621079@qq.com',  # 固定接收邮箱
        'subject': '用户目的地通知'  # 固定主题
    }

    try:
        # 创建邮件内容
        message = MIMEText(email_content, 'html' if is_html else 'plain', 'utf-8')
        message['Subject'] = config['subject']
        message['From'] = formataddr((config['sender_name'], config['sender_email']))
        message['To'] = config['to_email']

        # 发送邮件
        with smtplib.SMTP_SSL(config['mail_host'], config['mail_port']) as smtp:
            smtp.login(config['mail_user'], config['mail_pass'])
            smtp.sendmail(config['sender_email'], [config['to_email']], message.as_string())

        return {
            'status': 'success',
            'message': '邮件发送成功'
        }

    except smtplib.SMTPAuthenticationError:
        return {
            'status': 'error',
            'message': 'SMTP认证失败，请检查邮箱配置'
        }
    except smtplib.SMTPException as e:
        return {
            'status': 'error',
            'message': f'邮件发送失败: {str(e)}'
        }
    except Exception as e:
        return {
            'status': 'error',
            'message': f'系统错误: {str(e)}'
        }

# docker执行函数
def execute_docker_odm(
        grid_dir: str,
        image: str = "odm",
        max_concurrency: int = 8,
        timeout: Optional[int] = None
) -> Tuple[bool, str]:
    """
    执行 ODM Docker 容器命令

    Args:
        grid_dir: 本地数据目录路径
        image: Docker 镜像名称 (默认 "odm")
        max_concurrency: 最大并发数 (默认 8)
        timeout: 命令超时时间(秒)

    Returns:
        Tuple[成功状态, 输出或错误消息]
    """
    command = [
        "docker", "run", "--rm",
        "-v", f"{grid_dir}:/datasets",
        image,
        "--project-path", "/datasets", "project",
        "--max-concurrency", str(max_concurrency),
        "--fast-orthophoto",
        "--skip-3dmodel",
        "--force-gps"
    ]

    try:
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            universal_newlines=True
        )

        if result.returncode == 0:
            return (True, result.stdout)
        else:
            error_msg = f"命令执行失败 (返回码 {result.returncode}): {result.stderr}"
            return (False, error_msg)

    except subprocess.TimeoutExpired:
        return (False, "命令执行超时")
    except Exception as e:
        return (False, f"执行命令时发生错误: {str(e)}")


# 航线管理模块 - 生成航线
class GenerateRouteHandler(BaseHandler):
    def post(self):
        try:
            data = json.loads(self.request.body)
            
            # 验证必要参数
            if not all(key in data for key in ['startPoint', 'endPoint', 'routeName']):
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": "缺少必要参数: startPoint, endPoint, routeName"
                })
                return
                
            # 模拟生成航线文件
            route_filename = f"route_{uuid.uuid4().hex[:8]}.kmz"
            
            # 这里应该是实际的航线生成逻辑
            # 为了演示，我们只返回成功响应
            self.write({
                "status": "success",
                "route": {
                    "name": data['routeName'],
                    "file_url": f"http://localhost:8080/api/route/download/{route_filename}"
                }
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"生成航线失败: {str(e)}"
            })

# 航线管理模块 - 获取航线列表
class RouteListHandler(BaseHandler):
    def get(self):
        try:
            # 获取查询参数
            project_uuid = self.get_argument("projectUuid", "default_project")
            user_token = self.get_argument("userToken", "default_token")
            
            # 这里应该是实际的查询航线列表逻辑
            # 为了演示，我们返回模拟数据
            routes = [
                {
                    "id": "wayline_001",
                    "name": "测试航线1",
                    "created_at": "2024-01-01T00:00:00Z"
                },
                {
                    "id": "wayline_002",
                    "name": "测试航线2",
                    "created_at": "2024-01-02T00:00:00Z"
                }
            ]
            
            self.write({
                "code": 0,
                "message": "成功",
                "data": {
                    "list": routes
                }
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取航线列表失败: {str(e)}",
                "data": None
            })

# 航线管理模块 - 执行航线
class RouteExecuteHandler(BaseHandler):
    def post(self):
        try:
            data = json.loads(self.request.body)
            
            # 验证必要参数
            if 'routeId' not in data:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少必要参数: routeId",
                    "data": None
                })
                return
                
            # 这里应该是实际的航线执行逻辑
            # 为了演示，我们返回模拟数据
            task_uuid = f"task_{uuid.uuid4().hex[:8]}"
            
            self.write({
                "code": 0,
                "message": "成功",
                "data": {
                    "task_uuid": task_uuid
                }
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"执行航线失败: {str(e)}",
                "data": None
            })

# 航线管理模块 - 下载航线文件
class RouteDownloadHandler(BaseHandler):
    def get(self, filename):
        try:
            # 这里应该是实际的文件下载逻辑
            # 为了演示，我们返回一个简单的KMZ文件内容
            self.set_header("Content-Type", "application/vnd.google-earth.kmz")
            self.set_header("Content-Disposition", f"attachment; filename={filename}")
            
            # 模拟KMZ文件内容
            self.write(b"This is a simulated KMZ file content")
            
        except Exception as e:
            self.set_status(404)
            self.write({
                "code": 404,
                "message": f"文件不存在或下载失败: {str(e)}",
                "data": None
            })

# 飞行任务管理模块 - 获取飞行任务列表
class FlightTaskListHandler(BaseHandler):
    def get(self):
        try:
            # 这里应该是实际的查询飞行任务列表逻辑
            # 为了演示，我们返回模拟数据
            tasks = [
                {
                    "task_uuid": "task_001",
                    "wayline_name": "测试航线1",
                    "status": "completed",
                    "created_at": "2024-01-01T00:00:00Z"
                },
                {
                    "task_uuid": "task_002",
                    "wayline_name": "测试航线2",
                    "status": "processing",
                    "created_at": "2024-01-02T00:00:00Z"
                }
            ]
            
            self.write({
                "code": 0,
                "message": "成功",
                "data": {
                    "tasks": tasks
                }
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取飞行任务列表失败: {str(e)}",
                "data": None
            })

# 飞行任务管理模块 - 获取媒体资源
class MediaResourceHandler(BaseHandler):
    def get(self):
        try:
            # 获取查询参数
            wayline_uuid = self.get_argument("wayline_uuid", None)
            
            if not wayline_uuid:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少必要参数: wayline_uuid",
                    "data": None
                })
                return
                
            # 这里应该是实际的查询媒体资源逻辑
            # 为了演示，我们返回模拟数据
            media_list = [
                {
                    "media_uuid": "media_001",
                    "file_name": "image1.jpg",
                    "file_size": 1024000,
                    "created_at": "2024-01-01T00:00:00Z"
                },
                {
                    "media_uuid": "media_002",
                    "file_name": "image2.jpg",
                    "file_size": 2048000,
                    "created_at": "2024-01-01T00:05:00Z"
                }
            ]
            
            self.write({
                "code": 0,
                "message": "成功",
                "data": {
                    "media_list": media_list
                }
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取媒体资源失败: {str(e)}",
                "data": None
            })

class MainHandler(BaseHandler):
    def get(self):
        self.render('index.html')  # index.html 存在 templates 目录下


class TileHandler(BaseHandler):
    def get(self, z, x, y):
        tile_path = f'map/{z}/{x}/{y}.png'
        try:
            with open(tile_path, 'rb') as f:
                self.set_header('Content-Type', 'image/png')
                self.write(f.read())
        except FileNotFoundError:  # 在找不到对应文件时，采取不作为的方法，即控制台不报错
            pass


# 添加Cesium地形瓦片处理器
class CesiumTerrainHandler(BaseHandler):
    def get(self, layer, z, x, y):
        # 这里可以根据需要返回地形数据
        # 如果有本地地形数据，可以从文件系统返回
        # 如果没有，可以代理到其他地形服务
        
        # 示例：代理到Cesium官方地形服务
        # 实际应用中，您需要处理认证和缓存
        try:
            http_client = AsyncHTTPClient()
            response = yield http_client.fetch(
                f"https://assets.cesium.com/1/{layer}/{z}/{x}/{y}.terrain"
            )
            self.set_header("Content-Type", "application/octet-stream")
            self.write(response.body)
        except Exception as e:
            self.set_status(404)
            self.write({"error": str(e)})


class InverseEncodingHandler(BaseHandler):
    async def get(self):
        try:
            # 从URL查询字符串中获取参数
            lon = self.get_argument('lon', None)
            lat = self.get_argument('lat', None)

            # 如果经纬度参数缺失，返回错误信息
            if not lon or not lat:
                self.set_status(400)
                self.write({"error": "缺少经纬度信息"})
                return

            api_key = "879397468afbae0b76296fa9a17008ec"
            location = f"{lon},{lat}"

            # 发异步HTTP请求到高德地图逆地理编码API
            http_client = AsyncHTTPClient()
            response = await http_client.fetch(
                f"https://restapi.amap.com/v3/geocode/regeo?key={api_key}&location={location}"
            )

            # 将返回的字节数据解码为字符串
            response_str = response.body.decode('utf-8')

            # 解析 JSON 字符串
            data = json.loads(response_str)

            # 提取中文地址
            formatted_address = data.get('regeocode', {}).get('formatted_address', '地址未找到')
            print(formatted_address)

            message = f"""
            <html>
            <body>
                <p>您好！</p>
                <p>请尽快赶到目的地:<p>
                <p>请点击下方链接查看具体位置：</p>
                <p><a href="https://uri.amap.com/marker?position={lon},{lat}&name={formatted_address}">{formatted_address}。经度：{lon},纬度:{lat}</a></p>
            </body>
            </html>
            """
            # 发送邮件
            send_email_to_admin(message, is_html=True)

            # 返回中文地址给前端
            self.set_header('Content-Type', 'application/json')
            self.write({"address": formatted_address})

        except Exception as e:
            self.set_status(500)
            self.write({"error": str(e)})


# 文件上传处理器
class UploadHandler(BaseHandler):
    def post(self):
        upload_path = './uploads'  # 替换为你的目标保存路径
        os.makedirs(upload_path, exist_ok=True)

        fileinfo = self.request.files['file'][0]
        body = fileinfo['body']
        new_name = self.get_body_argument('new_name')  # 前端传来的重命名文件名（包含扩展名）

        file_path = os.path.join(upload_path, new_name)

        with open(file_path, 'wb') as f:
            f.write(body)

        self.write(f"文件保存为: {new_name}")


class UploadFolderHandler(BaseHandler):
    def post(self):
        # 获取前端传来的文件夹重命名名称
        folder_name = self.get_body_argument("folder_name", default="default_folder").strip()
        if not folder_name:
            folder_name = "default_folder"

        # 保存目录路径：uploaded_folders/{folder_name}
        base_dir = "./uploaded_folders"
        image_dir = os.path.join(base_dir, folder_name, "project", "images")
        os.makedirs(image_dir, exist_ok=True)

        files = self.request.files.get("files", [])
        if not files:
            self.write("未收到任何文件")
            return

        for file_info in files:
            # 只取文件名，不保留路径结构
            filename = os.path.basename(file_info['filename'])

            save_path = os.path.join(image_dir, filename)

            # 如果存在重名文件，可以考虑加后缀或跳过（此处直接覆盖）
            with open(save_path, 'wb') as f:
                f.write(file_info['body'])

        print(f"./uploaded_folders/{folder_name}")
        # success, output = execute_docker_odm(
        #     grid_dir=f"./uploaded_folders/{folder_name}"
        # )

        self.write(f"文件成功上传至：{os.path.join(folder_name, 'project', 'images')}")


class ODMHandler(BaseHandler):
    def post(self):
        try:
            # 使用配置或参数指定路径，而不是硬编码
            folder_name = self.get_body_argument("folder_name", default="default_folder")
            image_path = f"./uploaded_folders/{folder_name}"
            
            # 执行Docker命令
            success, message = execute_docker_odm(image_path)

            print(f"ODM处理结果: 成功={success}")
            print(message)

            # 返回元组形式的结果
            self.write({
                'status': 'success',  # 表示HTTP请求成功
                'result': [success, message]  # 你的业务逻辑结果
            })

        except Exception as e:
            self.set_status(500)
            self.write({
                'status': 'error',
                'message': str(e)
            })


# @功能     ：Qwen-VLM大模型调用
# @Time    : 25.5.17
# @Author  : xhran
def encode_image(image_path):
    """将图片编码为 base64"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")


# 基础图片目录（根据实际需求修改）
BASE_IMAGE_DIR = "./img"


class VLModelHandler(BaseHandler):
    def post(self):
        try:
            # # 获取请求参数
            # image_before = self.get_body_argument("image_before")   #前时相影像
            # print(image_before)
            # image_after = self.get_body_argument("image_after") #后时相影像

            # 解析JSON请求体
            data = json.loads(self.request.body)
            image_before = data.get("image_before")
            image_after = data.get("image_after")

            if not image_before or not image_after:
                raise ValueError("缺失必要参数: image_before 或 image_after")

            # 校验并获取完整路径
            def validate_path(filename):
                full_path = os.path.join(BASE_IMAGE_DIR, filename)
                if not os.path.realpath(full_path).startswith(os.path.realpath(BASE_IMAGE_DIR)):
                    raise ValueError("非法图片路径")
                if not os.path.exists(full_path):
                    raise FileNotFoundError(f"图片不存在: {filename}")
                return full_path

            # 处理前后时相图片
            before_path = validate_path(image_before)
            after_path = validate_path(image_after)

            # 编码图片
            base64_before = encode_image(before_path)
            base64_after = encode_image(after_path)

            # 创建 OpenAI 客户端
            client = OpenAI(
                api_key="sk-b3d40539cad0498a9a5280f69c4b4caa",
                base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
            )

            # 构建请求消息
            completion = client.chat.completions.create(
                model="qwen-vl-max-latest",
                messages=[
                    {
                        "role": "system",
                        "content": [{"type": "text", "text": "You are a helpful assistant."}]
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{base64_before}"}
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{base64_after}"}
                            },
                            {
                                "type": "text",
                                "text": "第一个图是前时相图像，第二个图是后时相图像，请说明，前后时相之间地物发生了什么变化?"
                            }
                        ]
                    }
                ]
            )

            # 返回处理结果
            self.write({
                "status": "success",
                "result": completion.choices[0].message.content
            })

        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": str(e)
            })


# AI分析模块 - 发起分析请求
class AIAnalyzeHandler(BaseHandler):
    def post(self):
        try:
            # 解析JSON请求体
            data = json.loads(self.request.body)
            
            # 验证必要参数
            task_id = data.get("task_id")
            analysis_type = data.get("analysis_type")
            
            if not task_id or not analysis_type:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少必要参数: task_id 或 analysis_type",
                    "data": None
                })
                return
            
            # 生成分析ID
            now = datetime.datetime.now()
            analysis_id = f"ai_{now.strftime('%Y%m%d%H%M%S')}"
            
            # 创建分析任务目录
            analysis_dir = os.path.join("static", "analysis", analysis_id)
            os.makedirs(analysis_dir, exist_ok=True)
            
            # 在实际应用中，这里应该启动一个后台任务来处理分析
            # 为了演示，我们只记录任务状态
            analysis_info = {
                "analysis_id": analysis_id,
                "task_id": task_id,
                "status": "pending",
                "progress": 0,
                "message": "分析请求已提交",
                "created_at": now.isoformat(),
                "analysis_type": analysis_type
            }
            
            # 保存任务信息到文件
            with open(os.path.join(analysis_dir, "info.json"), "w", encoding="utf-8") as f:
                json.dump(analysis_info, f, ensure_ascii=False, indent=2)
            
            # 返回成功响应
            self.write({
                "code": 0,
                "message": "分析请求已提交",
                "data": {
                    "analysis_id": analysis_id,
                    "task_id": task_id,
                    "status": "pending",
                    "analysis_type": analysis_type
                }
            })
            
            # 启动模拟的后台处理任务
            tornado.ioloop.IOLoop.current().add_callback(self._process_analysis, analysis_id, task_id, analysis_type)
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"创建分析任务失败: {str(e)}",
                "data": None
            })
    
    async def _process_analysis(self, analysis_id, task_id, analysis_type):
        """模拟后台处理分析任务"""
        analysis_dir = os.path.join("static", "analysis", analysis_id)
        
        try:
            # 更新状态为处理中
            self._update_analysis_status(analysis_id, "processing", 5, "正在准备分析...")
            await tornado.gen.sleep(2)  # 模拟处理延迟
            
            # 模拟分析过程
            progress_steps = [
                (15, "正在加载正射影像..."),
                (35, "正在进行图像分割..."),
                (60, "正在分析植被覆盖..."),
                (85, "正在生成统计数据...")
            ]
            
            for progress, message in progress_steps:
                self._update_analysis_status(analysis_id, "processing", progress, message)
                await tornado.gen.sleep(3)  # 模拟处理延迟
            
            # 随机决定是否成功完成
            success = True  # 在实际应用中，这取决于实际的处理结果
            
            if success:
                # 生成模拟的分析结果
                self._generate_mock_results(analysis_id, analysis_type)
                
                # 更新状态为已完成
                self._update_analysis_status(
                    analysis_id, 
                    "completed", 
                    100, 
                    "分析完成",
                    result_path=f"/api/ai/result/{analysis_id}",
                    result_preview_url=f"/static/analysis/{analysis_id}/preview.jpg",
                    result_overlay_url=f"/static/analysis/{analysis_id}/overlay.png",
                    statistics=self._generate_mock_statistics(analysis_type)
                )
            else:
                # 更新状态为失败
                self._update_analysis_status(analysis_id, "failed", 0, "分析失败: 无法加载正射影像")
                
        except Exception as e:
            print(f"处理分析任务时出错: {str(e)}")
            self._update_analysis_status(analysis_id, "failed", 0, f"分析失败: {str(e)}")
    
    def _update_analysis_status(self, analysis_id, status, progress, message, **kwargs):
        """更新分析任务状态"""
        analysis_dir = os.path.join("static", "analysis", analysis_id)
        info_path = os.path.join(analysis_dir, "info.json")
        
        try:
            # 读取当前信息
            with open(info_path, "r", encoding="utf-8") as f:
                info = json.load(f)
            
            # 更新信息
            info["status"] = status
            info["progress"] = progress
            info["message"] = message
            
            # 添加其他可选字段
            for key, value in kwargs.items():
                info[key] = value
            
            # 保存更新后的信息
            with open(info_path, "w", encoding="utf-8") as f:
                json.dump(info, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            print(f"更新分析状态时出错: {str(e)}")
    
    def _generate_mock_results(self, analysis_id, analysis_type):
        """生成模拟的分析结果文件"""
        analysis_dir = os.path.join("static", "analysis", analysis_id)
        
        # 创建示例预览图和叠加层图
        # 在实际应用中，这些应该是真实的分析结果
        # 这里我们只是复制示例图像
        sample_dir = os.path.join("static", "samples")
        os.makedirs(sample_dir, exist_ok=True)
        
        # 确保示例目录存在
        if not os.path.exists(sample_dir):
            os.makedirs(sample_dir)
            # 创建一个简单的示例图像
            with open(os.path.join(sample_dir, "sample.jpg"), "wb") as f:
                f.write(b"Sample image data")
        
        # 复制或创建示例文件
        preview_path = os.path.join(analysis_dir, "preview.jpg")
        overlay_path = os.path.join(analysis_dir, "overlay.png")
        geojson_path = os.path.join(analysis_dir, f"{analysis_type}.geojson")
        
        # 创建简单的示例文件
        with open(preview_path, "wb") as f:
            f.write(b"Sample preview image data")
        
        with open(overlay_path, "wb") as f:
            f.write(b"Sample overlay image data")
        
        # 创建示例GeoJSON文件
        geojson_data = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"type": "vegetation", "health": "healthy"},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[[114.6, 30.4], [114.65, 30.4], [114.65, 30.45], [114.6, 30.45], [114.6, 30.4]]]
                    }
                }
            ]
        }
        
        with open(geojson_path, "w", encoding="utf-8") as f:
            json.dump(geojson_data, f, ensure_ascii=False, indent=2)
    
    def _generate_mock_statistics(self, analysis_type):
        """生成模拟的统计数据"""
        if analysis_type == "vegetation":
            return {
                "vegetation_area": 12500.5,
                "total_area": 45000.2,
                "vegetation_percentage": 27.8,
                "vegetation_health": {
                    "healthy": 65.3,
                    "stressed": 25.7,
                    "damaged": 9.0
                }
            }
        else:
            return {
                "analyzed_area": 45000.2,
                "feature_count": 127
            }

# AI分析模块 - 获取分析状态
class AIAnalysisStatusHandler(BaseHandler):
    def get(self, analysis_id):
        try:
            # 验证分析ID
            if not analysis_id:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少必要参数: analysis_id",
                    "data": None
                })
                return
            
            # 获取分析任务信息
            analysis_dir = os.path.join("static", "analysis", analysis_id)
            info_path = os.path.join(analysis_dir, "info.json")
            
            if not os.path.exists(info_path):
                self.set_status(404)
                self.write({
                    "code": 404,
                    "message": f"分析任务不存在: {analysis_id}",
                    "data": None
                })
                return
            
            # 读取任务信息
            with open(info_path, "r", encoding="utf-8") as f:
                info = json.load(f)
            
            # 返回任务状态
            self.write({
                "code": 0,
                "message": "",
                "data": info
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取分析状态失败: {str(e)}",
                "data": None
            })

# AI分析模块 - 获取分析结果
class AIAnalysisResultHandler(BaseHandler):
    def get(self, analysis_id):
        try:
            # 验证分析ID
            if not analysis_id:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少必要参数: analysis_id",
                    "data": None
                })
                return
            
            # 获取分析任务信息
            analysis_dir = os.path.join("static", "analysis", analysis_id)
            info_path = os.path.join(analysis_dir, "info.json")
            
            if not os.path.exists(info_path):
                self.set_status(404)
                self.write({
                    "code": 404,
                    "message": f"分析任务不存在: {analysis_id}",
                    "data": None
                })
                return
            
            # 读取任务信息
            with open(info_path, "r", encoding="utf-8") as f:
                info = json.load(f)
            
            # 检查任务是否已完成
            if info["status"] != "completed":
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": f"分析任务尚未完成，当前状态: {info['status']}",
                    "data": None
                })
                return
            
            # 构建完整的结果数据
            result_data = {
                "analysis_id": info["analysis_id"],
                "task_id": info["task_id"],
                "analysis_type": info["analysis_type"],
                "created_at": info["created_at"],
                "completed_at": datetime.datetime.now().isoformat(),
                "result_preview_url": f"/static/analysis/{analysis_id}/preview.jpg",
                "result_overlay_url": f"/static/analysis/{analysis_id}/overlay.png",
                "result_geojson_url": f"/static/analysis/{analysis_id}/{info['analysis_type']}.geojson",
                "statistics": info.get("statistics", {}),
                "ai_insights": [
                    f"该区域植被覆盖率为{info.get('statistics', {}).get('vegetation_percentage', 0)}%，低于周边区域平均水平",
                    "东北部区域植被健康状况较差，可能需要额外灌溉",
                    "与上次分析相比，西南部植被覆盖率增加了5.2%",
                    "建议在东部区域增加灌溉设施以改善植被健康状况"
                ]
            }
            
            # 返回结果数据
            self.write({
                "code": 0,
                "message": "",
                "data": result_data
            })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"获取分析结果失败: {str(e)}",
                "data": None
            })

# AI分析模块 - 下载分析结果
class AIAnalysisDownloadHandler(BaseHandler):
    def get(self, analysis_id):
        try:
            # 获取格式参数
            format_type = self.get_argument("format", "zip")
            
            # 验证分析ID
            if not analysis_id:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": "缺少必要参数: analysis_id",
                    "data": None
                })
                return
            
            # 获取分析任务信息
            analysis_dir = os.path.join("static", "analysis", analysis_id)
            info_path = os.path.join(analysis_dir, "info.json")
            
            if not os.path.exists(info_path):
                self.set_status(404)
                self.write({
                    "code": 404,
                    "message": f"分析任务不存在: {analysis_id}",
                    "data": None
                })
                return
            
            # 读取任务信息
            with open(info_path, "r", encoding="utf-8") as f:
                info = json.load(f)
            
            # 检查任务是否已完成
            if info["status"] != "completed":
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": f"分析任务尚未完成，当前状态: {info['status']}",
                    "data": None
                })
                return
            
            # 准备下载文件
            if format_type == "zip":
                # 创建临时ZIP文件
                zip_filename = f"{info['analysis_type']}_analysis_{analysis_id}.zip"
                zip_path = os.path.join("static", "downloads", zip_filename)
                
                # 确保下载目录存在
                os.makedirs(os.path.dirname(zip_path), exist_ok=True)
                
                # 在实际应用中，这里应该创建一个真实的ZIP文件
                # 这里我们只是创建一个模拟的文件
                with open(zip_path, "wb") as f:
                    f.write(b"This is a simulated ZIP file content")
                
                # 设置响应头
                self.set_header("Content-Type", "application/zip")
                self.set_header("Content-Disposition", f"attachment; filename=\"{zip_filename}\"")
                
                # 返回文件内容
                with open(zip_path, "rb") as f:
                    self.write(f.read())
            else:
                self.set_status(400)
                self.write({
                    "code": 400,
                    "message": f"不支持的格式类型: {format_type}",
                    "data": None
                })
            
        except Exception as e:
            self.set_status(500)
            self.write({
                "code": 500,
                "message": f"下载分析结果失败: {str(e)}",
                "data": None
            })

def make_app():
    return tornado.web.Application([
        (r'/', MainHandler),
        (r'/map/(\d+)/(\d+)/(\d+).png', TileHandler),
        (r'/terrain/(\w+)/(\d+)/(\d+)/(\d+).terrain', CesiumTerrainHandler),
        (r'/confirm', InverseEncodingHandler),
        # 添加航线管理接口
        (r'/api/generate_route', GenerateRouteHandler),
        (r'/api/route/list', RouteListHandler),
        (r'/api/route/execute', RouteExecuteHandler),
        (r'/api/route/download/(.*)', RouteDownloadHandler),
        # 添加飞行任务管理接口
        (r'/api/route/flight_task_list', FlightTaskListHandler),
        (r'/api/route/get_media_resource', MediaResourceHandler),
        # 添加AI分析接口
        (r'/api/ai/analyze', AIAnalyzeHandler),
        (r'/api/ai/analysis/(.*)', AIAnalysisStatusHandler),
        (r'/api/ai/result/(.*)', AIAnalysisResultHandler),
        (r'/api/ai/download/(.*)', AIAnalysisDownloadHandler),
        # 将ExecuteHandler注释掉以避免冲突，前端已重定向到新的API端点
        # (r'/execute', ExecuteHandler),
        (r'/upload', UploadHandler),
        (r'/upload_folder', UploadFolderHandler),
        (r'/odm', ODMHandler),
        (r'/vlm', VLModelHandler),
        (r'/static/(.*)', tornado.web.StaticFileHandler, {'path': os.path.join(os.path.dirname(__file__), 'static')}),
    ])


if __name__ == "__main__":
    app = make_app()
    # 修改端口为8080
    app.listen(8080, address='0.0.0.0')
    print("服务器运行在 http://localhost:8080")
    print("前端可通过 http://localhost:8888 访问")
    print("警告：开发环境模式 - /execute 端点已禁用，请使用生产环境的 API 端点")
    tornado.ioloop.IOLoop.current().start()
