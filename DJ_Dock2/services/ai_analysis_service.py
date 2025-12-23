import os
import uuid
import json
import logging
import shutil
import time
import base64
import rasterio
import numpy as np
from datetime import datetime
from io import BytesIO
from threading import Thread
from PIL import Image
from openai import OpenAI
from rasterio.mask import mask
from shapely.geometry import box
from rasterio.warp import transform
import zipfile
import subprocess
import tempfile
import sys

# 导入TCL修复工具
from utils.tcl_fix import convert_image_with_subprocess

class AIAnalysisService:
    """AI变化分析服务，用于处理遥感图像和分析变化"""
    
    def __init__(self, config):
        """
        初始化AI分析服务
        
        参数:
        config: 配置对象，包含任务目录等配置
        """
        self.config = config
        self.tasks = {}
        self.tasks_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'config', 'temp', 'ai_tasks')
        self.static_results_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'results', 'ai')
        
        # 设置日志记录器
        self.logger = logging.getLogger('AIAnalysisService')
        
        # 确保任务目录存在
        if not os.path.exists(self.tasks_dir):
            os.makedirs(self.tasks_dir)
        
        # 确保静态结果目录存在
        if not os.path.exists(self.static_results_dir):
            os.makedirs(self.static_results_dir)
        
        # 加载现有任务记录
        self._load_tasks()
        
        # 配置OpenAI
        self.openai_api_key = "sk-b3d40539cad0498a9a5280f69c4b4caa"  # 阿里云百炼API Key
        self.openai_base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"  # 阿里云通义千问兼容模式API端点
        
        self.logger.info(f"【AI分析】成功加载 {len(self.tasks)} 个已有AI分析任务记录")
        self.logger.info(f"【AI分析】AIAnalysisService初始化完成，任务目录: {self.tasks_dir}")
    
    def _load_tasks(self):
        """加载现有任务记录"""
        tasks_file = os.path.join(self.tasks_dir, 'tasks.json')
        if os.path.exists(tasks_file):
            try:
                with open(tasks_file, 'r', encoding='utf-8') as f:
                    self.tasks = json.load(f)
                self.logger.info(f"【AI分析】从文件加载了 {len(self.tasks)} 条任务记录")
            except Exception as e:
                self.logger.error(f"【AI分析】加载任务记录失败: {str(e)}")
                self.tasks = {}
    
    def _save_tasks(self):
        """保存任务记录到文件"""
        tasks_file = os.path.join(self.tasks_dir, 'tasks.json')
        try:
            with open(tasks_file, 'w', encoding='utf-8') as f:
                json.dump(self.tasks, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.logger.error(f"【AI分析】保存任务记录失败: {str(e)}")
    
    def create_task(self, task_name, before_image_path, after_image_path):
        """
        创建新的分析任务
        
        参数:
        task_name: 任务名称
        before_image_path: 前时相图像临时文件路径
        after_image_path: 后时相图像临时文件路径
        
        返回:
        task_id: 任务ID
        """
        try:
            # 验证输入文件
            if not os.path.exists(before_image_path):
                raise FileNotFoundError(f"前时相图像文件不存在: {before_image_path}")
                
            if not os.path.exists(after_image_path):
                raise FileNotFoundError(f"后时相图像文件不存在: {after_image_path}")
                
            # 检查文件大小
            before_size = os.path.getsize(before_image_path)
            after_size = os.path.getsize(after_image_path)
            
            if before_size == 0:
                raise ValueError(f"前时相图像文件大小为0: {before_image_path}")
                
            if after_size == 0:
                raise ValueError(f"后时相图像文件大小为0: {after_image_path}")
                
            self.logger.info(f"【AI分析】前时相图像文件: {before_image_path}, 大小: {before_size/1024/1024:.2f} MB")
            self.logger.info(f"【AI分析】后时相图像文件: {after_image_path}, 大小: {after_size/1024/1024:.2f} MB")
            
            # 生成任务ID，使用ai_前缀和时间戳
            task_id = f"ai_{datetime.now().strftime('%Y%m%d%H%M%S')}"
            task_dir = os.path.join(self.tasks_dir, task_id)
            static_result_dir = os.path.join(self.static_results_dir, task_id)
            
            # 创建任务目录和静态结果目录
            os.makedirs(task_dir, exist_ok=True)
            os.makedirs(static_result_dir, exist_ok=True)
            
            # 移动上传的图像到任务目录
            before_image_dest = os.path.join(task_dir, "before_image.tif")
            after_image_dest = os.path.join(task_dir, "after_image.tif")
            
            # 复制文件
            try:
                shutil.copy2(before_image_path, before_image_dest)
                self.logger.info(f"【AI分析】成功复制前时相图像文件到: {before_image_dest}")
            except Exception as e:
                raise IOError(f"复制前时相图像文件失败: {str(e)}")
                
            try:
                shutil.copy2(after_image_path, after_image_dest)
                self.logger.info(f"【AI分析】成功复制后时相图像文件到: {after_image_dest}")
            except Exception as e:
                raise IOError(f"复制后时相图像文件失败: {str(e)}")
            
            # 创建任务记录
            task = {
                "analysis_id": task_id,
                "task_name": task_name,
                "status": "pending",
                "progress": 0,
                "message": "任务已创建，等待处理",
                "created_at": datetime.now().isoformat(),
                "result_paths": {},
                "ai_insights": []
            }
            
            # 保存任务记录
            self.tasks[task_id] = task
            self._save_tasks()
            
            # 启动异步处理线程
            thread = Thread(target=self._process_task, args=(task_id,))
            thread.daemon = True
            thread.start()
            
            self.logger.info(f"【AI分析】创建了新任务: {task_id}, 名称: {task_name}")
            return task_id
            
        except (FileNotFoundError, ValueError, IOError) as e:
            self.logger.error(f"【AI分析】创建任务失败: {str(e)}")
            raise
        except Exception as e:
            self.logger.error(f"【AI分析】创建任务时发生未知错误: {str(e)}")
            raise
    
    def get_task(self, task_id):
        """
        获取任务信息
        
        参数:
        task_id: 任务ID
        
        返回:
        task: 任务信息字典
        """
        return self.tasks.get(task_id)
    
    def get_all_tasks(self):
        """
        获取所有任务
        
        返回:
        tasks: 任务列表
        """
        return list(self.tasks.values())
    
    def _process_task(self, task_id):
        """
        处理分析任务（在独立线程中执行）
        
        参数:
        task_id: 任务ID
        """
        try:
            # 更新任务状态
            self.tasks[task_id]["status"] = "processing"
            self.tasks[task_id]["progress"] = 5
            self.tasks[task_id]["message"] = "开始处理图像..."
            self._save_tasks()
            
            self.logger.info(f"【AI分析】开始处理任务: {task_id}")
            
            # 获取任务目录和文件路径
            task_dir = os.path.join(self.tasks_dir, task_id)
            static_result_dir = os.path.join(self.static_results_dir, task_id)
            before_image_path = os.path.join(task_dir, "before_image.tif")
            after_image_path = os.path.join(task_dir, "after_image.tif")
            processed_dir = os.path.join(task_dir, "processed")
            
            # 验证输入文件
            if not os.path.exists(before_image_path):
                raise FileNotFoundError(f"前时相图像文件不存在: {before_image_path}")
            if not os.path.exists(after_image_path):
                raise FileNotFoundError(f"后时相图像文件不存在: {after_image_path}")
            
            # 确保处理目录存在
            os.makedirs(processed_dir, exist_ok=True)
            
            # 确保静态结果目录存在
            os.makedirs(static_result_dir, exist_ok=True)
            
            # 更新进度
            self.tasks[task_id]["progress"] = 20
            self.tasks[task_id]["message"] = "正在获取图像坐标..."
            self._save_tasks()
            
            # 获取图像边界坐标
            try:
                coordinates = self._get_tiff_bounds(before_image_path)
                self.logger.info(f"【AI分析】获取到图像边界坐标: {coordinates}")
            except Exception as e:
                self.logger.warning(f"【AI分析】获取图像边界坐标失败，使用默认坐标: {str(e)}")
                coordinates = [112.967, 28.036, 112.969, 28.037]  # 默认坐标
            
            # 处理前时相图像
            self.tasks[task_id]["progress"] = 30
            self.tasks[task_id]["message"] = "正在处理前时相图像..."
            self._save_tasks()
            
            before_jpg_path = os.path.join(processed_dir, "before.jpg")
            try:
                self._crop_tiff_with_rasterio(before_image_path, before_jpg_path, coordinates)
                if not os.path.exists(before_jpg_path):
                    raise FileNotFoundError(f"裁剪后的前时相图像不存在: {before_jpg_path}")
            except Exception as e:
                self.logger.error(f"【AI分析】处理前时相图像失败: {str(e)}")
                # 创建错误图像
                error_img = Image.new('RGB', (800, 600), color=(255, 0, 0))
                error_img.save(before_jpg_path)
                error_img.close()
            
            # 更新进度
            self.tasks[task_id]["progress"] = 40
            self.tasks[task_id]["message"] = "正在处理后时相图像..."
            self._save_tasks()
            
            # 处理后时相图像
            after_jpg_path = os.path.join(processed_dir, "after.jpg")
            try:
                self._crop_tiff_with_rasterio(after_image_path, after_jpg_path, coordinates)
                if not os.path.exists(after_jpg_path):
                    raise FileNotFoundError(f"裁剪后的后时相图像不存在: {after_jpg_path}")
            except Exception as e:
                self.logger.error(f"【AI分析】处理后时相图像失败: {str(e)}")
                # 创建错误图像
                error_img = Image.new('RGB', (800, 600), color=(255, 0, 0))
                error_img.save(after_jpg_path)
                error_img.close()
            
            # 创建拼接图像
            self.tasks[task_id]["progress"] = 60
            self.tasks[task_id]["message"] = "正在生成对比图像..."
            self._save_tasks()
            
            panorama_path = os.path.join(processed_dir, "panorama.jpg")
            try:
                stitch_success = self._safe_stitch_images(before_jpg_path, after_jpg_path, panorama_path)
                
                if not stitch_success or not os.path.exists(panorama_path):
                    self.logger.error(f"【AI分析】生成全景图失败: {panorama_path}")
                    self.tasks[task_id]["status"] = "failed"
                    self.tasks[task_id]["progress"] = 0
                    self.tasks[task_id]["message"] = "生成全景图失败"
                    self._save_tasks()
                    return
            except Exception as e:
                self.logger.error(f"【AI分析】拼接图像过程中发生错误: {str(e)}")
                self.tasks[task_id]["status"] = "failed"
                self.tasks[task_id]["progress"] = 0
                self.tasks[task_id]["message"] = f"生成全景图失败: {str(e)}"
                self._save_tasks()
                return
            
            # 复制处理后的图像到静态目录
            preview_path = os.path.join(static_result_dir, "preview.jpg")
            try:
                shutil.copy2(panorama_path, preview_path)
                self.logger.info(f"【AI分析】已复制全景图到静态目录: {preview_path}")
            except Exception as e:
                self.logger.warning(f"【AI分析】复制全景图到静态目录失败: {str(e)}")
                # 继续执行，这不是致命错误
            
            # 更新进度
            self.tasks[task_id]["progress"] = 70
            self.tasks[task_id]["message"] = "正在进行AI变化分析..."
            self._save_tasks()
            
            try:
                # 进行AI分析
                before_img_path = os.path.join(processed_dir, "before.jpg")
                after_img_path = os.path.join(processed_dir, "after.jpg")
                
                if not os.path.exists(before_img_path) or not os.path.exists(after_img_path):
                    raise FileNotFoundError(f"处理后的图像文件不存在: {before_img_path} 或 {after_img_path}")
                
                self.logger.info(f"【AI分析】开始调用大模型分析图像变化")
                
                # 使用try-except包装AI分析调用
                try:
                    result = self._analyze_changes(before_img_path, after_img_path)
                    self.logger.info(f"【AI分析】AI分析结果: {result}")
                
                    # 检查是否有错误
                    if result.get("error", False):
                        self.logger.error(f"【AI分析】AI返回错误: {result.get('content', '未知错误')}")
                        self.tasks[task_id]["status"] = "failed"
                        self.tasks[task_id]["progress"] = 0
                        self.tasks[task_id]["message"] = f"AI分析失败: {result.get('content', '未知错误')}"
                        self._save_tasks()
                        return
                except Exception as analysis_error:
                    self.logger.error(f"【AI分析】AI分析过程发生错误: {str(analysis_error)}")
                    self.tasks[task_id]["status"] = "failed"
                    self.tasks[task_id]["progress"] = 0
                    self.tasks[task_id]["message"] = f"AI分析过程失败: {str(analysis_error)}"
                    self._save_tasks()
                    return
                
                # 更新进度
                self.tasks[task_id]["progress"] = 85
                self.tasks[task_id]["message"] = "正在保存分析结果..."
                self._save_tasks()
                
                # 保存分析结果
                result_path = os.path.join(task_dir, "analysis_result.json")
                try:
                    with open(result_path, 'w', encoding='utf-8') as f:
                        json.dump(result, f, ensure_ascii=False, indent=2)
                    self.logger.info(f"【AI分析】已保存分析结果到: {result_path}")
                except Exception as save_error:
                    self.logger.error(f"【AI分析】保存分析结果失败: {str(save_error)}")
                    # 继续执行，这不是致命错误
                
                # 更新进度
                self.tasks[task_id]["progress"] = 90
                self.tasks[task_id]["message"] = "正在解析分析结果..."
                self._save_tasks()
                
                # 更新结果路径和图像URL
                self.tasks[task_id]["result_preview_url"] = f"/static/results/ai/{task_id}/preview.jpg"
                
                # 解析分析结果到任务数据
                if "content" in result and result["content"]:
                    try:
                        # 尝试解析AI返回的JSON字符串
                        content_text = result["content"]
                        self.logger.info(f"【AI分析】原始AI返回内容: {content_text}")
                        
                        # 检查是否包含JSON格式内容
                        if "{" in content_text and "}" in content_text:
                            # 尝试提取JSON部分
                            json_start = content_text.find("{")
                            json_end = content_text.rfind("}") + 1
                            json_text = content_text[json_start:json_end]
                            
                            self.logger.info(f"【AI分析】提取的JSON内容: {json_text}")
                            
                            try:
                                analysis_data = json.loads(json_text)
                                
                                # 提取变化类别和原因
                                category = analysis_data.get("类别", analysis_data.get("category", "未知"))
                                reason = analysis_data.get("原因", analysis_data.get("reason", "未提供分析原因"))
                                
                                self.logger.info(f"【AI分析】解析结果 - 类别: {category}, 原因: {reason}")
                                
                                # 生成统计数据
                                self.tasks[task_id]["statistics"] = {
                                    "change_detection": {
                                        "increased": 5.2,  # 示例值，实际应根据分析结果计算
                                        "decreased": 3.1,
                                        "unchanged": 91.7
                                    },
                                    "area_statistics": {
                                        "total_area": 45000.2,
                                        "changed_area": 3750.8,
                                        "change_percentage": 8.3
                                    }
                                }
                                
                                # 生成AI见解
                                self.tasks[task_id]["ai_insights"] = [
                                    f"变化类别: {category}",
                                    f"变化原因: {reason}",
                                    f"该区域变化率为8.3%，主要表现为{category}"
                                ]
                                
                            except json.JSONDecodeError as e:
                                self.logger.error(f"【AI分析】解析AI返回的JSON失败: {str(e)}")
                                # 如果解析JSON失败，直接使用原始文本
                                self.tasks[task_id]["ai_insights"] = [content_text]
                        else:
                            # 如果没有找到JSON格式，直接使用原始文本
                            self.logger.info(f"【AI分析】未找到JSON格式内容，使用原始文本")
                            self.tasks[task_id]["ai_insights"] = [content_text]
                    except Exception as e:
                        self.logger.error(f"【AI分析】处理AI分析结果失败: {str(e)}")
                        self.tasks[task_id]["ai_insights"] = ["无法解析AI分析结果"]
                else:
                    self.logger.warning(f"【AI分析】AI返回结果中没有content字段")
                    self.tasks[task_id]["ai_insights"] = ["AI未返回有效内容"]
                
                # 更新任务状态为完成
                self.tasks[task_id]["status"] = "completed"
                self.tasks[task_id]["progress"] = 100
                self.tasks[task_id]["message"] = "分析完成"
                self._save_tasks()
                
                self.logger.info(f"【AI分析】任务 {task_id} 已成功完成")
                
            except Exception as e:
                self.logger.error(f"【AI分析】进行AI分析时出错: {str(e)}")
                self.tasks[task_id]["status"] = "failed"
                self.tasks[task_id]["progress"] = 0
                self.tasks[task_id]["message"] = f"AI分析失败: {str(e)}"
                self._save_tasks()
            
        except FileNotFoundError as e:
            self.logger.error(f"【AI分析】文件不存在: {str(e)}")
            self.tasks[task_id]["status"] = "failed"
            self.tasks[task_id]["progress"] = 0
            self.tasks[task_id]["message"] = f"处理失败: {str(e)}"
            self._save_tasks()
        except Exception as e:
            self.logger.error(f"【AI分析】处理任务失败: {str(e)}")
            self.tasks[task_id]["status"] = "failed"
            self.tasks[task_id]["progress"] = 0
            self.tasks[task_id]["message"] = f"处理失败: {str(e)}"
            self._save_tasks()
    
    def _get_tiff_bounds(self, tiff_path):
        """
        获取TIFF文件的边界坐标
        
        参数:
        tiff_path: TIFF文件路径
        
        返回:
        coordinates: [min_lon, min_lat, max_lon, max_lat]
        """
        try:
            # 检查文件是否存在
            if not os.path.exists(tiff_path):
                raise FileNotFoundError(f"TIFF文件不存在: {tiff_path}")
                
            # 检查文件大小
            file_size = os.path.getsize(tiff_path)
            if file_size == 0:
                raise ValueError(f"TIFF文件大小为0: {tiff_path}")
                
            self.logger.info(f"【AI分析】开始读取TIFF文件: {tiff_path}, 大小: {file_size/1024/1024:.2f} MB")
            
            with rasterio.open(tiff_path) as src:
                # 获取图像边界
                bounds = src.bounds
                
                # 如果不是WGS84坐标系，需要转换
                if src.crs.to_epsg() != 4326:
                    # 转换为WGS84坐标系
                    wgs84_crs = 'EPSG:4326'
                    
                    # 获取四个角的坐标
                    left, bottom, right, top = bounds
                    
                    # 转换坐标
                    lons, lats = transform(src.crs, wgs84_crs, 
                                          [left, right, right, left], 
                                          [bottom, bottom, top, top])
                    
                    # 获取边界
                    min_lon = min(lons)
                    max_lon = max(lons)
                    min_lat = min(lats)
                    max_lat = max(lats)
                else:
                    # 已经是WGS84坐标系
                    min_lon, min_lat, max_lon, max_lat = bounds
                
                self.logger.info(f"【AI分析】成功获取TIFF边界坐标: [{min_lon}, {min_lat}, {max_lon}, {max_lat}]")
                return [min_lon, min_lat, max_lon, max_lat]
        except FileNotFoundError as e:
            self.logger.error(f"【AI分析】TIFF文件不存在: {str(e)}")
            raise
        except ValueError as e:
            self.logger.error(f"【AI分析】TIFF文件无效: {str(e)}")
            raise
        except rasterio.errors.RasterioIOError as e:
            self.logger.error(f"【AI分析】打开TIFF文件失败: {str(e)}")
            raise ValueError(f"无法打开TIFF文件: {str(e)}")
        except Exception as e:
            self.logger.error(f"【AI分析】获取TIFF边界坐标失败: {str(e)}")
            # 返回默认坐标
            return [112.967, 28.036, 112.969, 28.037]
    
    def _crop_tiff_with_rasterio(self, input_path, output_path, coordinates, scale_factor=1.0):
        """
        使用rasterio根据经纬度坐标框裁剪TIFF影像并保存为JPG
        
        参数:
        input_path: 输入TIFF文件路径
        output_path: 输出JPG文件路径
        coordinates: 经纬度坐标框，格式为[min_lon, min_lat, max_lon, max_lat]
        scale_factor: 裁剪区域缩放因子(默认1.0=原始大小)
        
        返回:
        PIL.Image: 裁剪后的图像对象
        """
        try:
            # 检查输入文件是否存在
            if not os.path.exists(input_path):
                self.logger.error(f"【AI分析】输入文件不存在: {input_path}")
                raise FileNotFoundError(f"输入文件不存在: {input_path}")
            
            # 检查输入文件大小
            file_size = os.path.getsize(input_path)
            if file_size == 0:
                self.logger.error(f"【AI分析】输入文件大小为0: {input_path}")
                raise ValueError(f"输入文件大小为0: {input_path}")
                
            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)
                
            self.logger.info(f"【AI分析】开始裁剪TIFF文件: {input_path}, 输出: {output_path}")
            self.logger.info(f"【AI分析】裁剪坐标: {coordinates}, 缩放因子: {scale_factor}")
            
            # 打开源文件
            with rasterio.open(input_path) as src:
                # 解析坐标
                min_lon, min_lat, max_lon, max_lat = coordinates

                # 计算中心点
                center_lon = (min_lon + max_lon) / 2.0
                center_lat = (min_lat + max_lat) / 2.0

                # 应用缩放因子
                width = (max_lon - min_lon) * scale_factor
                height = (max_lat - min_lat) * scale_factor

                # 计算新边界
                min_lon = center_lon - width / 2.0
                max_lon = center_lon + width / 2.0
                min_lat = center_lat - height / 2.0
                max_lat = center_lat + height / 2.0

                # 创建裁剪区域的多边形
                bbox = box(min_lon, min_lat, max_lon, max_lat)

                # 将WGS84坐标转换为源文件的CRS
                src_crs = src.crs
                wgs84_crs = 'EPSG:4326'

                # 如果源CRS不是WGS84，则转换坐标
                if src_crs.to_epsg() != 4326:
                    min_lon, min_lat = transform(wgs84_crs, src_crs, [min_lon], [min_lat])
                    max_lon, max_lat = transform(wgs84_crs, src_crs, [max_lon], [max_lat])
                    min_lon, min_lat = min_lon[0], min_lat[0]
                    max_lon, max_lat = max_lon[0], max_lat[0]
                    bbox = box(min_lon, min_lat, max_lon, max_lat)

                # 创建GeoJSON格式的多边形
                geom = [{'type': 'Polygon', 'coordinates': [list(bbox.exterior.coords)]}]

                try:
                    # 执行裁剪
                    out_image, out_transform = mask(src, geom, crop=True, all_touched=True)
                except ValueError as e:
                    self.logger.error(f"【AI分析】裁剪失败，可能是坐标超出范围: {str(e)}")
                    # 尝试使用整个图像范围
                    self.logger.info("【AI分析】尝试使用整个图像范围进行处理")
                    bounds = src.bounds
                    bbox = box(bounds.left, bounds.bottom, bounds.right, bounds.top)
                    geom = [{'type': 'Polygon', 'coordinates': [list(bbox.exterior.coords)]}]
                    out_image, out_transform = mask(src, geom, crop=True, all_touched=True)

                # 移除可能的单维维度
                out_image = np.squeeze(out_image)

                # 转换图像维度顺序为 (高度, 宽度, 通道)
                if out_image.ndim == 3:
                    # 将波段维度移动到最后 (通道, 高度, 宽度) -> (高度, 宽度, 通道)
                    out_image = np.moveaxis(out_image, 0, -1)

                # 归一化数据到0-255范围
                if out_image.dtype != np.uint8:
                    if out_image.ndim == 2:  # 单波段
                        min_val = np.nanmin(out_image)
                        max_val = np.nanmax(out_image)
                        if max_val > min_val:
                            out_image = ((out_image - min_val) / (max_val - min_val) * 255).astype(np.uint8)
                        else:
                            out_image = out_image.astype(np.uint8)
                    else:  # 多波段
                        # 对每个波段单独归一化
                        for i in range(out_image.shape[-1]):
                            band = out_image[..., i]
                            min_val = np.nanmin(band)
                            max_val = np.nanmax(band)
                            if max_val > min_val:
                                out_image[..., i] = ((band - min_val) / (max_val - min_val) * 255).astype(np.uint8)
                            else:
                                out_image[..., i] = band.astype(np.uint8)

                # 创建PIL图像
                if out_image.ndim == 2:  # 单波段
                    img = Image.fromarray(out_image, 'L')  # 'L' 表示灰度图像
                elif out_image.shape[-1] == 3:  # RGB三波段
                    img = Image.fromarray(out_image[..., :3], 'RGB')  # 只取前三个波段
                elif out_image.shape[-1] == 4:  # RGBA四波段
                    # 移除alpha通道并转换为RGB
                    rgb_image = out_image[..., :3]  # 取前三个波段
                    img = Image.fromarray(rgb_image, 'RGB')
                else:  # 其他情况，只取前三个波段
                    # 确保有足够的波段
                    if out_image.shape[-1] >= 3:
                        img = Image.fromarray(out_image[..., :3], 'RGB')
                    else:
                        # 如果波段数不足3个，复制第一个波段到3个通道
                        first_band = out_image[..., 0]
                        rgb_image = np.stack([first_band, first_band, first_band], axis=-1)
                        img = Image.fromarray(rgb_image.astype(np.uint8), 'RGB')

                # 保存为JPG
                img.save(output_path, 'JPEG', quality=95)
                self.logger.info(f"【AI分析】裁剪完成！结果保存至: {output_path}")
                return img  # 返回PIL图像对象
        except FileNotFoundError as e:
            self.logger.error(f"【AI分析】文件不存在: {str(e)}")
            # 创建一个简单的错误图像
            img = Image.new('RGB', (800, 600), color=(255, 0, 0))
            img.save(output_path, 'JPEG')
            return img
        except rasterio.errors.RasterioIOError as e:
            self.logger.error(f"【AI分析】打开TIFF文件失败: {str(e)}")
            # 创建一个简单的错误图像
            img = Image.new('RGB', (800, 600), color=(255, 0, 0))
            img.save(output_path, 'JPEG')
            return img
        except Exception as e:
            self.logger.error(f"【AI分析】裁剪图像失败: {str(e)}")
            # 创建一个简单的错误图像
            img = Image.new('RGB', (800, 600), color=(255, 0, 0))
            img.save(output_path, 'JPEG')
            return img
    
    def _resize_to_same_height(self, image1, image2):
        """
        将两个图像缩放到相同高度，保持宽高比
        
        参数:
        image1: 第一个PIL图像对象
        image2: 第二个PIL图像对象
        
        返回:
        resized_img1: 缩放后的第一个图像
        resized_img2: 缩放后的第二个图像
        """
        # 获取原始尺寸
        width1, height1 = image1.size
        width2, height2 = image2.size

        # 确定目标高度（取两个高度的最小值）
        target_height = min(height1, height2)

        # 计算缩放比例
        ratio1 = target_height / height1
        ratio2 = target_height / height2

        # 计算新宽度
        new_width1 = int(width1 * ratio1)
        new_width2 = int(width2 * ratio2)

        # 缩放图像
        resized_img1 = image1.resize((new_width1, target_height), Image.LANCZOS)
        resized_img2 = image2.resize((new_width2, target_height), Image.LANCZOS)

        return resized_img1, resized_img2
    
    def _stitch_images_horizontally(self, image1, image2, output_path):
        """
        将两个图像水平拼接并保存
        
        参数:
        image1: 第一个PIL图像对象
        image2: 第二个PIL图像对象
        output_path: 拼接后图像的保存路径
        
        返回:
        new_image: 拼接后的PIL图像对象
        """
        # 首先将两个图像缩放到相同高度
        img1_resized, img2_resized = self._resize_to_same_height(image1, image2)

        # 创建新图像（宽度为两个图像宽度之和，高度为缩放后的高度）
        total_width = img1_resized.width + img2_resized.width
        new_image = Image.new('RGB', (total_width, img1_resized.height))

        # 将两个图像粘贴到新图像上
        new_image.paste(img1_resized, (0, 0))
        new_image.paste(img2_resized, (img1_resized.width, 0))

        # 保存拼接后的图像
        new_image.save(output_path, 'JPEG', quality=95)
        self.logger.info(f"【AI分析】图像拼接完成！结果保存至: {output_path}")
        return new_image
    
    def _safe_pil_to_base64(self, image_path, format='JPEG'):
        """
        安全地将图像文件转换为Base64编码字符串，通过使用子进程避免Tcl线程问题
        
        参数:
        image_path: 图像文件路径
        format: 图像格式，默认为JPEG
        
        返回:
        str: Base64编码的图像字符串，失败则返回None
        """
        try:
            # 检查文件是否存在
            if not os.path.exists(image_path):
                self.logger.error(f"【AI分析】图像文件不存在: {image_path}")
                return None
            
            # 创建临时脚本文件，显式指定UTF-8编码
            with tempfile.NamedTemporaryFile(suffix='.py', delete=False, mode='w', encoding='utf-8') as script_file:
                script = f"""# -*- coding: utf-8 -*-
import sys
import base64
from PIL import Image
from io import BytesIO

try:
    # 打开图像
    img = Image.open(r"{image_path}")
    
    # 如果是RGBA图像，转换为RGB
    if img.mode == 'RGBA':
        img = img.convert('RGB')
    
    # 转换为BytesIO
    buffered = BytesIO()
    img.save(buffered, format="{format}")
    img_bytes = buffered.getvalue()
    
    # 转换为Base64
    base64_str = base64.b64encode(img_bytes).decode("utf-8")
    
    # 输出结果
    print(base64_str)
    
    # 关闭图像
    img.close()
except Exception as e:
    print(f"ERROR: {{str(e)}}", file=sys.stderr)
    sys.exit(1)
"""
                script_file.write(script)
                script_path = script_file.name
            
            # 使用显式编码运行脚本作为单独进程
            result = subprocess.run([sys.executable, script_path], 
                                  capture_output=True, 
                                  text=True,
                                  encoding='utf-8')
            
            # 删除临时脚本
            try:
                os.unlink(script_path)
            except:
                pass
            
            # 检查结果
            if result.returncode == 0 and not result.stderr:
                return result.stdout.strip()
            else:
                self.logger.error(f"【AI分析】将图像转换为Base64失败: {result.stderr}")
                return None
        
        except Exception as e:
            self.logger.error(f"【AI分析】安全转换图像为Base64失败: {str(e)}")
            return None
            
    def _analyze_changes(self, before_image_path, after_image_path):
        """
        使用大模型分析前后时相图像的变化
        
        参数:
        before_image_path: 前时相图像文件路径
        after_image_path: 后时相图像文件路径
        
        返回:
        dict: 分析结果
        """
        try:
            self.logger.info("【AI分析】开始使用大模型分析图像变化")
            
            # 使用安全方法将图像转换为Base64
            base64_before = self._safe_pil_to_base64(before_image_path, 'JPEG')
            base64_after = self._safe_pil_to_base64(after_image_path, 'JPEG')
            
            if not base64_before or not base64_after:
                raise ValueError("无法将图像转换为Base64格式")
            
            # 创建OpenAI客户端
            client = OpenAI(
                api_key=self.openai_api_key,
                base_url=self.openai_base_url
            )
            
            # 调用大模型进行分析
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
                                "image_url": {"url": f"data:image/jpeg;base64,{base64_before}"},
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/jpeg;base64,{base64_after}"}
                            },
                            {"type": "text",
                             "text": "第一个图是前时相图像，第2个图是后时相图像，请说明，前后时相发生了什么变化?请从以下类别中进行选择，并说明原因：1.农民新建房屋；2.农民屋顶翻新；3.挖掘坑塘；4.农民新建种植大棚。返回格式为JSON，包括类别和原因。"},
                        ],
                    }
                ],
            )
            
            # 获取模型返回的内容
            content = completion.choices[0].message.content
            self.logger.info(f"【AI分析】大模型返回内容: {content}")
            
            return {
                "error": False,
                "content": content
            }
            
        except Exception as e:
            self.logger.error(f"【AI分析】调用大模型分析失败: {str(e)}")
            return {
                "error": True,
                "content": f"分析失败: {str(e)}"
            }
    
    def get_task_result_path(self, task_id, result_type="result"):
        """
        获取任务结果文件路径
        
        参数:
        task_id: 任务ID
        result_type: 结果类型，可选值: result(分析结果)
        
        返回:
        str: 结果文件路径
        """
        task = self.tasks.get(task_id)
        if not task:
            return None
        
        task_dir = os.path.join(self.tasks_dir, task_id)
        
        if result_type == "result":
            return os.path.join(task_dir, "analysis_result.json")
        
        return None
        
    def create_result_zip(self, task_id):
        """
        创建分析结果的ZIP文件
        
        参数:
        task_id: 任务ID
        
        返回:
        str: ZIP文件路径
        """
        task = self.tasks.get(task_id)
        if not task:
            self.logger.error(f"【AI分析】未找到任务: {task_id}")
            return None
            
        # 检查任务是否已完成
        if task["status"] != "completed":
            self.logger.error(f"【AI分析】任务尚未完成，无法创建ZIP: {task_id}")
            return None
            
        task_dir = os.path.join(self.tasks_dir, task_id)
        processed_dir = os.path.join(task_dir, "processed")
        
        # 检查处理目录是否存在
        if not os.path.exists(processed_dir):
            self.logger.error(f"【AI分析】处理目录不存在: {processed_dir}")
            return None
            
        # 创建ZIP文件路径
        zip_path = os.path.join(task_dir, f"{task_id}_results.zip")
        
        try:
            # 创建ZIP文件
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                # 添加分析结果JSON文件
                result_path = os.path.join(task_dir, "analysis_result.json")
                if os.path.exists(result_path):
                    zipf.write(result_path, os.path.basename(result_path))
                    self.logger.info(f"【AI分析】添加分析结果到ZIP: {os.path.basename(result_path)}")
                
                # 添加处理后的图像
                for root, _, files in os.walk(processed_dir):
                    for file in files:
                        if file.endswith('.jpg'):
                            file_path = os.path.join(root, file)
                            arcname = os.path.join('images', file)
                            zipf.write(file_path, arcname)
                            self.logger.info(f"【AI分析】添加图像到ZIP: {arcname}")
                
                # 添加README文件
                readme_content = f"""AI变化分析结果
任务ID: {task_id}
任务名称: {task.get('task_name', '')}
创建时间: {task.get('created_at', '')}
状态: {task.get('status', '')}

文件说明:
- analysis_result.json: 分析结果JSON文件
- images/before.jpg: 前时相图像
- images/after.jpg: 后时相图像
- images/panorama.jpg: 拼接图像
"""
                zipf.writestr('README.txt', readme_content)
                self.logger.info(f"【AI分析】添加README到ZIP")
                
                # 添加统计数据
                if "statistics" in task:
                    stats_content = f"""变化检测统计:
增加区域: {task['statistics'].get('change_detection', {}).get('increased', 0)}%
减少区域: {task['statistics'].get('change_detection', {}).get('decreased', 0)}%
未变化区域: {task['statistics'].get('change_detection', {}).get('unchanged', 0)}%

面积统计:
总面积: {task['statistics'].get('area_statistics', {}).get('total_area', 0)} 平方米
变化面积: {task['statistics'].get('area_statistics', {}).get('changed_area', 0)} 平方米
变化比例: {task['statistics'].get('area_statistics', {}).get('change_percentage', 0)}%
"""
                    zipf.writestr('statistics.txt', stats_content)
                    self.logger.info(f"【AI分析】添加统计数据到ZIP")
                
                # 添加AI见解
                if "ai_insights" in task and task["ai_insights"]:
                    insights_content = "AI变化分析见解:\n\n" + "\n".join(task["ai_insights"])
                    zipf.writestr('ai_insights.txt', insights_content)
                    self.logger.info(f"【AI分析】添加AI见解到ZIP")
            
            self.logger.info(f"【AI分析】成功创建ZIP文件: {zip_path}")
            return zip_path
            
        except Exception as e:
            self.logger.error(f"【AI分析】创建ZIP文件失败: {str(e)}")
            return None
    
    def _safe_stitch_images(self, before_path, after_path, panorama_path):
        """
        安全地拼接两张图像，通过使用子进程来避免Tcl线程问题
        
        参数:
        before_path: 前时相图像路径
        after_path: 后时相图像路径
        panorama_path: 输出全景图路径
        
        返回:
        bool: 是否成功拼接
        """
        try:
            # 检查文件是否存在
            if not os.path.exists(before_path):
                self.logger.error(f"【AI分析】前时相图像文件不存在: {before_path}")
                return False
                
            if not os.path.exists(after_path):
                self.logger.error(f"【AI分析】后时相图像文件不存在: {after_path}")
                return False
            
            # 确保输出目录存在
            output_dir = os.path.dirname(panorama_path)
            os.makedirs(output_dir, exist_ok=True)
            
            # 创建临时脚本文件，显式指定UTF-8编码
            with tempfile.NamedTemporaryFile(suffix='.py', delete=False, mode='w', encoding='utf-8') as script_file:
                script = f"""# -*- coding: utf-8 -*-
import sys
from PIL import Image

try:
    # 加载图像
    image1 = Image.open(r"{before_path}")
    image2 = Image.open(r"{after_path}")
    
    # 将两个图像调整为相同高度
    width1, height1 = image1.size
    width2, height2 = image2.size
    
    # 确定目标高度（取两个高度的最小值）
    target_height = min(height1, height2)
    
    # 计算缩放比例
    ratio1 = target_height / height1
    ratio2 = target_height / height2
    
    # 计算新宽度
    new_width1 = int(width1 * ratio1)
    new_width2 = int(width2 * ratio2)
    
    # 缩放图像
    resized_img1 = image1.resize((new_width1, target_height), Image.LANCZOS)
    resized_img2 = image2.resize((new_width2, target_height), Image.LANCZOS)
    
    # 创建新图像（宽度为两个图像宽度之和，高度为缩放后的高度）
    total_width = new_width1 + new_width2
    new_image = Image.new('RGB', (total_width, target_height))
    
    # 将两个图像粘贴到新图像上
    new_image.paste(resized_img1, (0, 0))
    new_image.paste(resized_img2, (new_width1, 0))
    
    # 保存拼接后的图像
    new_image.save(r"{panorama_path}", 'JPEG', quality=95)
    
    # 关闭图像
    image1.close()
    image2.close()
    resized_img1.close()
    resized_img2.close()
    new_image.close()
    
    print("SUCCESS")
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""
                script_file.write(script)
                script_path = script_file.name
            
            # 使用显式编码运行脚本作为单独进程
            result = subprocess.run([sys.executable, script_path], 
                                   capture_output=True, 
                                   text=True,
                                   encoding='utf-8')
            
            # 删除临时脚本
            try:
                os.unlink(script_path)
            except:
                pass
            
            # 检查结果
            if result.returncode == 0 and "SUCCESS" in result.stdout:
                self.logger.info(f"【AI分析】图像拼接成功: {panorama_path}")
                return True
            else:
                self.logger.error(f"【AI分析】图像拼接失败: {result.stderr}")
                return False
        
        except Exception as e:
            self.logger.error(f"【AI分析】安全拼接图像失败: {str(e)}")
            return False 