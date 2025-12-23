# /handlers/shp_handler.py
import tornado.web
import json
import logging
import os
import tempfile
import uuid
import zipfile
import shutil
import traceback
import base64
from datetime import datetime
from pathlib import Path
import tornado.gen
import qrcode
from io import BytesIO
import matplotlib.pyplot as plt
import geopandas as gpd
import numpy as np
import tornado.concurrent
import tornado.ioloop
import copy
import re
import time

from services.shp_service import ShpService
from services.shp_processor.calculate_ground_coverage import calculate_ground_coverage
from services.shp_processor.kmz_generator import KMZGeneratorService
from services.shp_processor.process_shp_enhanced import process_shp
from services.dji_workflow_service import DJIWorkflowService

logger = logging.getLogger(__name__)

class ShpUploadHandler(tornado.web.RequestHandler):
    """
    处理 SHP 文件上传、调用服务进行航线规划，并返回结果。
    """

    def set_default_headers(self):
        """设置CORS头，允许跨域请求"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
    
    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    def initialize(self, config, shp_service: ShpService):
        """初始化处理器，传入配置和服务实例"""
        self.config = config
        self.shp_service = shp_service
        self.app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        # 确保临时目录存在
        self.temp_dir = os.path.join(self.app_root, "temp", "shp_runs")
        os.makedirs(self.temp_dir, exist_ok=True)
        # 创建KMZ输出目录
        self.kmz_output_dir = os.path.join(self.app_root, "static", "results", "kmz")
        os.makedirs(self.kmz_output_dir, exist_ok=True)
        # 创建QR码输出目录
        self.qr_output_dir = os.path.join(self.app_root, "static", "results", "qr_codes")
        os.makedirs(self.qr_output_dir, exist_ok=True)
        
        # 获取大疆工作流服务
        # 从应用实例中获取
        app = self.application
        if hasattr(app, 'workflow_service'):
            self.workflow_service = app.workflow_service
        else:
            # 如果应用实例中没有，创建一个新的
            self.workflow_service = DJIWorkflowService(config)

        self.route_map_file = os.path.join(self.app_root, "temp", "route_map.json")
        
        # 确保必要的目录存在
        for directory in [self.qr_output_dir, self.kmz_output_dir, self.temp_dir]:
            os.makedirs(directory, exist_ok=True)

    def update_route_mapping(self, uploaded_kmz_files, run_id):
        """更新航线映射表，添加SHP生成的KMZ文件映射"""
        try:
            # 初始化映射数据结构
            route_map = {"routeMappings": []}
            
            # 如果映射文件已存在，先读取现有内容
            if os.path.exists(self.route_map_file):
                try:
                    with open(self.route_map_file, 'r', encoding='utf-8') as f:
                        route_map = json.load(f)
                except Exception as e:
                    logger.error(f"读取现有航线映射文件失败: {str(e)}")
                    # 如果读取失败，使用空映射表
                    route_map = {"routeMappings": []}
            
            # 获取现有的映射列表
            mappings = route_map.get("routeMappings", [])
            
            # 遍历上传的KMZ文件，添加或更新映射
            for kmz_file in uploaded_kmz_files:
                route_id = kmz_file.get("id") or kmz_file.get("wayline_id")
                if not route_id:
                    continue
                
                # 获取本地文件名
                local_file = kmz_file.get("local_file")
                if not local_file:
                    continue
                
                # 构建映射名称
                grid_id = kmz_file.get("grid_id", "")
                name = f"SHP航线-{run_id}-网格{grid_id}" if grid_id else f"SHP航线-{run_id}"
                
                # 查找是否已存在该ID的映射
                found = False
                for i, mapping in enumerate(mappings):
                    if mapping.get("id") == route_id:
                        # 更新现有映射
                        mappings[i] = {
                            "id": route_id,
                            "name": name,
                            "filename": local_file
                        }
                        found = True
                        break
                
                # 如果不存在，添加新映射
                if not found:
                    mappings.append({
                        "id": route_id,
                        "name": name,
                        "filename": local_file
                    })
            
            # 更新映射表
            route_map["routeMappings"] = mappings
            
            # 保存到文件
            with open(self.route_map_file, 'w', encoding='utf-8') as f:
                json.dump(route_map, f, ensure_ascii=False, indent=2)
            
            logger.info(f"成功更新SHP航线映射表，共{len(mappings)}条记录")
            return True
        except Exception as e:
            logger.error(f"更新SHP航线映射表失败: {str(e)}", exc_info=True)
            return False

    @tornado.gen.coroutine
    def post(self):
        """处理SHP文件上传POST请求"""
        try:
            # 1. 接收并保存上传的ZIP文件
            shp_zip_file = self.request.files.get('shp_zip')
            if not shp_zip_file:
                self.set_status(400)
                self.write(json.dumps({
                    "success": False,
                    "error": "未上传ZIP文件或上传字段名不正确，应使用'shp_zip'"
                }))
                return
            
            # 创建新的运行ID
            run_id = f"shp{datetime.now().strftime('%Y%m%d%H%M%S')}"
            run_dir = os.path.join(self.temp_dir, run_id)
            os.makedirs(run_dir, exist_ok=True)
            
            # 保存ZIP文件
            zip_file_path = os.path.join(run_dir, "input.zip")
            with open(zip_file_path, 'wb') as f:
                f.write(shp_zip_file[0]['body'])
            
            # 2. 解压ZIP文件
            extract_dir = os.path.join(run_dir, "extracted")
            os.makedirs(extract_dir, exist_ok=True)
            
            with zipfile.ZipFile(zip_file_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            # 3. 查找解压后的SHP文件
            shp_files = []
            for root, dirs, files in os.walk(extract_dir):
                for file in files:
                    if file.endswith('.shp'):
                        shp_files.append(os.path.join(root, file))
            
            if not shp_files:
                self.set_status(400)
                self.write(json.dumps({
                    "success": False,
                    "error": "ZIP文件中没有找到SHP文件"
                }))
                return
            
            # 使用第一个找到的SHP文件
            shp_file_path = shp_files[0]
            
            # 4. 处理SHP文件，生成航线
            # 使用现代tornado异步方式，去掉tornado.gen.Task
            processing_result = yield self.process_shp_file_async(shp_file_path, run_id, run_dir)
            
            # 5. 更新航线映射表
            if processing_result.get("success") and processing_result.get("uploaded_kmz_files"):
                self.update_route_mapping(processing_result["uploaded_kmz_files"], run_id)
            
            # 6. 返回处理结果
            self.write(json.dumps(processing_result))
        
        except Exception as e:
            traceback.print_exc()
            self.set_status(500)
            self.write(json.dumps({
                "success": False,
                "error": str(e)
            }))
    
    @tornado.gen.coroutine
    def process_shp_file_async(self, shp_file_path, run_id, run_dir):
        """异步处理SHP文件"""
        # 在这里创建一个Future对象
        future = tornado.concurrent.Future()
        
        # 启动一个线程池任务来处理耗时操作
        tornado.ioloop.IOLoop.current().run_in_executor(
            None,  # 使用默认的线程池
            lambda: future.set_result(self.process_shp_file(shp_file_path, run_id, run_dir))
        )
        
        # 等待结果
        result = yield future
        return result

    def process_shp_file(self, shp_file_path, run_id, run_dir):
        """处理SHP文件，生成航线和导航二维码"""
        try:
            # 创建结果目录
            results_dir = os.path.join(run_dir, "results")
            os.makedirs(results_dir, exist_ok=True)
            
            logger.info(f"开始处理SHP文件: {shp_file_path}, 运行ID: {run_id}")
            
            # 处理SHP文件，生成图斑外包矩形、网格和航线
            gdf, grid_gdf, paths_gdf = process_shp(
                shp_file_path,
                kmz_output_dir=self.kmz_output_dir,
                grid_size_km=5,
                max_path_length=5000,
                run_id=run_id
            )
            
            logger.info(f"SHP处理成功，生成了 {len(grid_gdf)} 个网格")
            
            # 规划图路径
            planning_map_path = os.path.join(self.app_root, "static", "results", "maps", f"{run_id}route_planning.png")
            planning_map_url = f"/static/results/maps/{run_id}route_planning.png"
            
            # 检查规划图是否存在
            if not os.path.exists(planning_map_path):
                logger.warning(f"规划图未生成: {planning_map_path}")
            
            # 创建一个网格ID到导航链接的映射
            nav_links = {}
            
            # 读取导航链接文件，提取各网格对应的导航链接
            nav_links_file = os.path.join(self.app_root, "services", "shp_processor", f"{run_id}navigation_links.txt")
            if os.path.exists(nav_links_file):
                try:
                    with open(nav_links_file, 'r', encoding='utf-8') as f:
                        lines = f.readlines()
                        # 跳过标题行
                        for line in lines[1:]:
                            parts = line.strip().split(',')
                            if len(parts) >= 8:  # 确保有足够的字段
                                grid_id = parts[0]
                                web_link = parts[7]  # 第8个字段是网页/二维码链接
                                nav_links[grid_id] = web_link
                except Exception as e:
                    logger.error(f"读取导航链接文件失败: {e}")
            
            # 生成二维码
            qr_codes = []
            for idx, row in grid_gdf.iterrows():
                if row['mbr_count'] > 0:  # 只为包含图斑的网格生成二维码
                    cell_id = row.id
                    
                    # 检查二维码文件是否存在
                    qr_path = os.path.join(self.qr_output_dir, f"{run_id}grid{cell_id}nav_qr.png")
                    if os.path.exists(qr_path):
                        # 获取二维码的相对URL路径
                        qr_url = f"/static/results/qr_codes/{run_id}grid{cell_id}nav_qr.png"
                        
                        # 获取此网格的导航链接
                        nav_link = nav_links.get(str(cell_id), "")
                        
                        qr_codes.append({
                            "id": str(cell_id),
                            "image": qr_url,
                            "navLink": nav_link
                        })
            
            logger.info(f"为 {len(qr_codes)} 个网格生成了导航二维码")
            
            # 获取生成的KMZ文件列表
            kmz_files = []
            uploaded_kmz_files = []  # 记录上传到司空2的KMZ文件信息
            
            for file in os.listdir(self.kmz_output_dir):
                if file.startswith(f"{run_id}") and file.endswith(".kmz"):
                    kmz_url = f"/static/results/kmz/{file}"
                    # 解析文件名获取网格ID，新格式: {run_id}grid{cell_id}wayline.kmz
                    try:
                        # 从文件名中提取网格ID
                        grid_id = file.replace(run_id, "").replace("grid", "").split("wayline")[0]
                    except:
                        grid_id = "未知"
                    
                    # 获取KMZ文件的完整路径
                    kmz_file_path = os.path.join(self.kmz_output_dir, file)
                    
                    # 构建在临时目录中的副本路径，用于上传
                    temp_kmz_path = os.path.join(self.app_root, "temp", file)
                    
                    # 复制KMZ文件到临时目录
                    try:
                        shutil.copy2(kmz_file_path, temp_kmz_path)
                        logger.info(f"已复制KMZ文件到临时目录: {temp_kmz_path}")
                    except Exception as e:
                        logger.error(f"复制KMZ文件到临时目录时出错: {str(e)}")
                        logger.error("复制KMZ文件到项目temp目录时出错: " + str(e))
                    
                    # 上传KMZ文件到司空2平台
                    if os.path.exists(temp_kmz_path):
                        try:
                            # 从文件名中提取基本名称，不包括扩展名
                            wayline_name = os.path.splitext(os.path.basename(file))[0]
                            
                            logger.info(f"为网格{grid_id}使用原始文件名作为航线名称: {wayline_name}")
                            
                            # 调用工作流服务上传KMZ文件
                            logger.info(f"开始将网格{grid_id}的KMZ文件上传到司空2平台: {file}")
                            upload_result = self.workflow_service.upload_kmz_workflow(temp_kmz_path, wayline_name)
                            
                            if upload_result.get('success'):
                                logger.info(f"网格{grid_id}的KMZ文件成功上传到司空2平台")
                                # 记录上传信息
                                uploaded_info = copy.deepcopy(upload_result)
                                uploaded_info['grid_id'] = grid_id
                                uploaded_info['local_file'] = file
                                uploaded_kmz_files.append(uploaded_info)
                            else:
                                logger.error(f"网格{grid_id}的KMZ文件上传到司空2平台失败: {upload_result.get('error', '未知错误')}")
                        except Exception as e:
                            logger.error(f"上传KMZ文件到司空2平台时出错: {str(e)}")
                    
                    kmz_files.append({
                        "name": file,
                        "url": kmz_url,
                        "grid_id": grid_id
                    })
            
            logger.info(f"生成了 {len(kmz_files)} 个KMZ航线文件")
            logger.info(f"成功上传 {len(uploaded_kmz_files)} 个KMZ航线文件到司空2平台")
            
            # 构建并返回结果
            result = {
                "success": True,
                "run_id": run_id,
                "planning_map": planning_map_url,
                "qr_codes": qr_codes,
                "kmz_files": kmz_files,
                "uploaded_kmz_files": uploaded_kmz_files  # 添加上传到司空2平台的文件信息
            }
            
            return result
            
        except Exception as e:
            logger.error(f"处理SHP文件时出错: {str(e)}")
            traceback.print_exc()
            error_result = {
                "success": False,
                "error": str(e),
                "details": traceback.format_exc()
            }
            return error_result 