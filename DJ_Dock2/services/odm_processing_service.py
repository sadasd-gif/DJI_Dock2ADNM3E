import os
import logging
import threading
import json
import requests
import time
from datetime import datetime
import tempfile
from pyodm import Node, exceptions

# 导入自定义的TCL修复工具
from utils.tcl_fix import convert_image_with_subprocess, gdal_convert_image

class ODMProcessingService:
    """
    OpenDroneMap处理服务，用于处理上传的图片并与NodeODM服务交互
    """
    
    def __init__(self, config):
        """
        初始化ODM处理服务
        
        Args:
            config: 应用配置对象
        """
        self.config = config
        self.logger = logging.getLogger('ODMProcessingService')
        
        # 创建ODM任务目录
        self.odm_tasks_dir = os.path.join(self.config.TEMP_DIR, "odm_tasks")
        os.makedirs(self.odm_tasks_dir, exist_ok=True)
        
        # 任务状态跟踪
        self.tasks = {}  # {task_id: {status, progress, result_path, ...}}
        
        # NodeODM服务配置
        self.nodeodm_host = "localhost"
        self.nodeodm_port = 3000
        self.nodeodm_url = f"http://{self.nodeodm_host}:{self.nodeodm_port}"
        
        # 尝试连接到NodeODM
        try:
            self.node = Node(self.nodeodm_host, self.nodeodm_port)
            self.logger.info("【ODM】成功连接到NodeODM服务")
        except Exception as e:
            self.logger.error(f"【ODM】连接NodeODM服务失败: {str(e)}", exc_info=True)
            self.node = None
        
        # 尝试加载已有任务记录
        self._load_tasks()
        
        # 检查NodeODM服务是否可用
        self._check_nodeodm_service()
        
        self.logger.info("【ODM】ODMProcessingService初始化完成，任务目录: %s", self.odm_tasks_dir)
    
    def _check_nodeodm_service(self):
        """检查NodeODM服务是否可用"""
        try:
            if self.node:
                info = self.node.info()
                self.logger.info(f"【ODM】NodeODM服务可用: 版本 {info.engine_version}")
                self.logger.info(f"【ODM】引擎: {info.engine}")
                self.logger.info(f"【ODM】最大并行任务数: {info.max_parallel_tasks}")
                return True
            else:
                self.logger.error(f"【ODM】NodeODM服务不可用")
                return False
        except Exception as e:
            self.logger.error(f"【ODM】检查NodeODM服务时出错: {str(e)}", exc_info=True)
            return False
    
    def _load_tasks(self):
        """加载已有任务记录"""
        tasks_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "odm_tasks.json")
        try:
            if os.path.exists(tasks_file):
                with open(tasks_file, 'r', encoding='utf-8') as f:
                    self.tasks = json.load(f)
                self.logger.info(f"【ODM】成功加载 {len(self.tasks)} 个已有ODM任务记录")
            else:
                self.logger.info("【ODM】任务记录文件不存在，将创建新文件")
        except Exception as e:
            self.logger.error(f"【ODM】加载任务记录失败: {str(e)}", exc_info=True)
    
    def _save_tasks(self):
        """保存任务记录"""
        tasks_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "odm_tasks.json")
        try:
            data_dir = os.path.dirname(tasks_file)
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)
                
            with open(tasks_file, 'w', encoding='utf-8') as f:
                json.dump(self.tasks, f, ensure_ascii=False, indent=2)
            self.logger.info(f"【ODM】成功保存 {len(self.tasks)} 个ODM任务记录")
        except Exception as e:
            self.logger.error(f"【ODM】保存任务记录失败: {str(e)}", exc_info=True)
    
    def create_task(self, task_name, files):
        """
        创建ODM处理任务
        
        Args:
            task_name: 任务名称
            files: 上传的文件列表 (tornado.httputil.HTTPFile 对象列表)
            
        Returns:
            dict: 任务信息
        """
        try:
            # 创建任务ID (使用时间戳)
            task_id = f"odm_{datetime.now().strftime('%Y%m%d%H%M%S')}"
            self.logger.info(f"【ODM】创建ODM任务: {task_id}, 名称: {task_name}, 文件数量: {len(files)}")
            
            # 检查图像数量
            if len(files) < 3:
                self.logger.warning(f"【ODM】图像数量不足，ODM通常需要至少3张有重叠的图像才能生成正射影像")
            
            # 创建任务目录
            task_dir = os.path.join(self.odm_tasks_dir, task_id)
            images_dir = os.path.join(task_dir, "images")
            os.makedirs(images_dir, exist_ok=True)
            self.logger.debug(f"【ODM】创建任务目录: {task_dir}")
            
            # 保存上传的文件
            saved_files = []
            valid_image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tif', '.tiff']
            self.logger.info(f"【ODM】开始处理上传的文件，有效图片格式: {', '.join(valid_image_extensions)}")
            
            for i, file_obj in enumerate(files):
                # 获取文件扩展名
                filename = file_obj['filename']
                ext = os.path.splitext(filename)[1].lower()
                
                # 检查是否为支持的图片格式
                if ext not in valid_image_extensions:
                    self.logger.warning(f"【ODM】跳过非图片文件: {filename}, 扩展名: {ext}")
                    continue
                
                # 保存文件
                file_path = os.path.join(images_dir, filename)
                with open(file_path, 'wb') as f:
                    f.write(file_obj['body'])
                
                file_size = len(file_obj['body'])
                saved_files.append({
                    'name': filename,
                    'size': file_size,
                    'path': file_path
                })
                
                self.logger.info(f"【ODM】保存文件 {i+1}/{len(files)}: {filename}, 大小: {file_size/1024:.2f} KB")
            
            # 如果没有保存任何文件，返回错误
            if not saved_files:
                self.logger.error("【ODM】没有保存任何有效的图片文件")
                return {
                    'success': False,
                    'message': '没有上传有效的图片文件',
                    'task_id': task_id
                }
            
            # 创建任务信息
            task_info = {
                'task_id': task_id,
                'name': task_name,
                'status': 'created',
                'progress': 0,
                'message': '任务已创建',
                'files': saved_files,
                'created_at': datetime.now().isoformat(),
                'result_path': None,
                'nodeodm_task_id': None,
                'images_dir': images_dir,
                'file_count': len(saved_files)
            }
            
            # 保存任务信息
            self.tasks[task_id] = task_info
            self._save_tasks()
            
            self.logger.info(f"【ODM】ODM任务创建成功: {task_id}, 保存了{len(saved_files)}个文件")
            
            # 启动处理线程
            processing_thread = threading.Thread(
                target=self._process_task,
                args=(task_id,)
            )
            processing_thread.daemon = True
            processing_thread.start()
            self.logger.info(f"【ODM】启动ODM处理线程: {task_id}")
            
            return {
                'success': True,
                'message': '任务创建成功，开始处理',
                'task_id': task_id,
                'file_count': len(saved_files)
            }
            
        except Exception as e:
            self.logger.error(f"【ODM】创建ODM任务失败: {str(e)}", exc_info=True)
            return {
                'success': False,
                'message': f'创建任务失败: {str(e)}'
            }
    
    def _process_task(self, task_id):
        """
        处理ODM任务的后台线程，将任务提交到NodeODM服务
        
        Args:
            task_id: 任务ID
        """
        try:
            task = self.tasks.get(task_id)
            if not task:
                self.logger.error(f"【ODM】任务不存在: {task_id}")
                return
            
            # 更新任务状态
            task['status'] = 'uploading'
            task['progress'] = 5
            task['message'] = '正在提交任务到NodeODM服务'
            self._save_tasks()
            self.logger.info(f"【ODM】开始处理任务: {task_id}")
            
            if not self.node:
                raise Exception("NodeODM服务未连接")
            
            # 准备图像文件路径列表
            image_paths = [file_info['path'] for file_info in task['files']]
            
            # 更新进度回调函数
            def upload_progress(progress):
                progress_value = min(int(progress), 100)  # 确保不超过100%
                task['progress'] = min(10 + progress_value * 0.2, 30)  # 映射到10-30之间，并确保不超过上限
                task['message'] = f'正在上传图像到NodeODM: {progress_value}%'
                self._save_tasks()
                self.logger.debug(f"【ODM】上传进度: {progress_value}%")
            
            # 创建ODM任务
            try:
                # 设置ODM选项
                options = {
                    'dsm': True,
                    'orthophoto-resolution': 2,
                    'skip-3dmodel': True,
                    'feature-quality': 'medium',
                    'pc-quality': 'low',
                    'min-num-features': 8000,
                    'force-gps': True,
                    'fast-orthophoto': True
                }
                
                self.logger.info(f"【ODM】开始创建PyODM任务: {task_id}")
                
                # 创建ODM任务并上传图像
                odm_task = self.node.create_task(
                    image_paths,
                    options=options,
                    name=task['name'],
                    progress_callback=upload_progress
                )
                
                # 保存NodeODM任务ID
                nodeodm_task_id = odm_task.info().uuid
                task['nodeodm_task_id'] = nodeodm_task_id
                task['status'] = 'processing'
                task['progress'] = 30
                task['message'] = 'NodeODM开始处理图像'
                self._save_tasks()
                
                self.logger.info(f"【ODM】NodeODM任务创建成功: {nodeodm_task_id}")
                
                # 定义状态更新回调
                def status_callback(info):
                    status_name = info.status.name
                    progress_value = min(info.progress * 100, 100)  # 确保不超过100%
                    
                    # 映射进度到30-90区间
                    mapped_progress = min(30 + int(progress_value * 0.6), 90)  # 确保不超过90
                    
                    self.logger.info(f"【ODM】NodeODM处理进度: {progress_value:.1f}%, 状态: {status_name}")
                    
                    task['progress'] = mapped_progress
                    task['message'] = f'处理中: {status_name} ({progress_value:.1f}%)'
                    self._save_tasks()
                
                # 等待任务完成
                try:
                    self.logger.info(f"【ODM】等待NodeODM任务完成: {nodeodm_task_id}")
                    odm_task.wait_for_completion(
                        status_callback=status_callback,
                        interval=5  # 每5秒检查一次状态
                    )
                    
                    # 下载结果
                    self.logger.info(f"【ODM】NodeODM任务处理完成，开始下载结果: {nodeodm_task_id}")
                    
                    # 创建结果目录
                    results_dir = os.path.join(self.odm_tasks_dir, task_id, "results")
                    os.makedirs(results_dir, exist_ok=True)
                    
                    # 下载进度回调
                    def download_callback(progress):
                        progress_value = min(int(progress), 100)  # 确保不超过100%
                        task['progress'] = min(90 + progress_value * 0.1, 100)  # 映射到90-100之间，并确保不超过100
                        task['message'] = f'正在下载结果: {progress_value}%'
                        self._save_tasks()
                        self.logger.debug(f"【ODM】下载进度: {progress_value}%")
                    
                    # 下载资产
                    assets_path = None
                    try:
                        # 创建临时目录用于下载
                        temp_results_dir = tempfile.mkdtemp(prefix="odm_results_", dir=results_dir)
                        
                        # 下载资产
                        try:
                            assets_path = odm_task.download_assets(
                                temp_results_dir,
                                progress_callback=download_callback
                            )
                        except PermissionError as pe:
                            self.logger.warning(f"【ODM】下载资产时权限错误，尝试直接获取结果: {str(pe)}")
                            # 不抛出异常，继续尝试其他方法获取资产
                            pass
                        except Exception as e:
                            self.logger.error(f"【ODM】下载资产失败: {str(e)}", exc_info=True)
                            # 不抛出异常，继续尝试其他方法获取资产
                            pass
                        
                        # 删除ZIP文件前确保关闭所有文件句柄
                        import gc
                        gc.collect()
                        
                        if assets_path:
                            self.logger.info(f"【ODM】成功下载处理结果到: {assets_path}")
                        
                        # 保存原始ZIP文件路径
                        for root, dirs, files in os.walk(results_dir):
                            for file in files:
                                if file.endswith('.zip'):
                                    task['zip_path'] = os.path.join(root, file)
                                    self.logger.info(f"【ODM】找到ZIP结果文件: {task['zip_path']}")
                                    break
                            if 'zip_path' in task:
                                break
                    except Exception as e:
                        self.logger.error(f"【ODM】下载资产失败: {str(e)}", exc_info=True)
                        # 如果下载失败，尝试直接获取结果URL
                        try:
                            # 记录错误但继续尝试获取结果
                            try:
                                # 先尝试获取所有资产的ZIP包
                                zip_url = f"{self.nodeodm_url}/task/{nodeodm_task_id}/download/all.zip"
                                self.logger.info(f"【ODM】尝试从URL直接下载所有结果: {zip_url}")
                                
                                # 下载ZIP文件
                                zip_path = os.path.join(results_dir, "all.zip")
                                
                                # 确保目标目录存在
                                os.makedirs(os.path.dirname(zip_path), exist_ok=True)
                                
                                # 使用带重试机制的下载
                                max_retries = 3
                                retry_count = 0
                                download_success = False
                                
                                while retry_count < max_retries and not download_success:
                                    try:
                                        response = requests.get(zip_url, stream=True)
                                        
                                        if response.status_code == 200:
                                            with open(zip_path, 'wb') as f:
                                                for chunk in response.iter_content(chunk_size=8192):
                                                    f.write(chunk)
                                            
                                            download_success = True
                                            self.logger.info(f"【ODM】成功下载ZIP文件: {zip_path}")
                                            
                                            # 保存ZIP路径，但不解压，保留原始ZIP
                                            task['zip_path'] = zip_path
                                            
                                            # 确保结果路径存在
                                            if not assets_path:
                                                assets_path = results_dir
                                                
                                            # 尝试解压，但即使失败也保留ZIP文件供下载
                                            try:
                                                import zipfile
                                                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                                                    zip_ref.extractall(results_dir)
                                                self.logger.info(f"【ODM】成功解压ZIP文件")
                                            except Exception as ex:
                                                self.logger.warning(f"【ODM】解压ZIP文件失败，但ZIP文件已保存: {str(ex)}")
                                                # 不影响后续流程，确保ZIP文件可供下载
                                                pass
                                            
                                            self.logger.info(f"【ODM】成功通过直接URL下载并保存结果ZIP")
                                        else:
                                            self.logger.warning(f"【ODM】下载ZIP文件失败，HTTP状态码：{response.status_code}，重试中...")
                                            retry_count += 1
                                            time.sleep(2)  # 等待2秒后重试
                                    except Exception as zip_e:
                                        self.logger.warning(f"【ODM】下载ZIP文件失败: {str(zip_e)}, 重试中...")
                                        retry_count += 1
                                        time.sleep(2)  # 等待2秒后重试
                                        
                                if not download_success:
                                    self.logger.error(f"【ODM】下载并保存ZIP文件失败，达到最大重试次数")
                            except Exception as zip_e:
                                self.logger.error(f"【ODM】下载并解压所有结果失败: {str(zip_e)}", exc_info=True)
                            
                            # 如果下载ZIP失败，尝试单独下载正射影像
                            if not assets_path:
                                ortho_url = f"{self.nodeodm_url}/task/{nodeodm_task_id}/download/orthophoto.tif"
                                self.logger.info(f"【ODM】尝试从URL直接下载正射影像: {ortho_url}")
                                
                                # 下载正射影像
                                orthophoto_path = os.path.join(results_dir, "odm_orthophoto.tif")
                                response = requests.get(ortho_url, stream=True)
                                
                                if response.status_code == 200:
                                    with open(orthophoto_path, 'wb') as f:
                                        for chunk in response.iter_content(chunk_size=8192):
                                            f.write(chunk)
                                    assets_path = results_dir
                                    self.logger.info(f"【ODM】成功通过直接URL下载正射影像")
                        except Exception as inner_e:
                            self.logger.error(f"【ODM】尝试直接下载也失败: {str(inner_e)}", exc_info=True)
                    
                    # 如果下载过程完全失败
                    if not assets_path:
                        # 检查是否找到了ZIP文件，如果找到则认为下载成功
                        if 'zip_path' in task and os.path.exists(task['zip_path']):
                            self.logger.info(f"【ODM】虽然下载资产失败，但找到了ZIP文件: {task['zip_path']}")
                            assets_path = os.path.dirname(task['zip_path'])
                        else:
                            raise Exception("无法下载处理结果")
                    
                    # 查找正射影像文件
                    orthophoto_path = None
                    for root, dirs, files in os.walk(results_dir):
                        for file in files:
                            if file.endswith('.tif') and ('ortho' in file.lower() or 'orthophoto' in file.lower()):
                                orthophoto_path = os.path.join(root, file)
                                self.logger.info(f"【ODM】找到正射影像文件: {orthophoto_path}")
                                break
                        if orthophoto_path:
                            break
                    
                    if not orthophoto_path:
                        orthophoto_path = os.path.join(results_dir, "odm_orthophoto.tif")
                        if not os.path.exists(orthophoto_path):
                            # 查找任何TIF文件作为备选
                            for root, dirs, files in os.walk(results_dir):
                                for file in files:
                                    if file.endswith('.tif'):
                                        orthophoto_path = os.path.join(root, file)
                                        self.logger.warning(f"【ODM】未找到正射影像，使用其他TIF文件替代: {orthophoto_path}")
                                        break
                                if orthophoto_path:
                                    break
                            
                            if not orthophoto_path:
                                raise Exception("无法找到正射影像结果文件")
                    
                    # 更新任务状态
                    task['status'] = 'completed'
                    task['progress'] = 100  # 确保进度不超过100%
                    task['message'] = '处理完成'
                    task['result_path'] = orthophoto_path
                    
                    # 复制结果到静态目录以便前端访问
                    try:
                        import shutil
                        static_results_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'results', task_id)
                        os.makedirs(static_results_dir, exist_ok=True)
                        
                        # 复制正射影像到静态目录
                        static_result_path = os.path.join(static_results_dir, os.path.basename(orthophoto_path))
                        shutil.copy2(orthophoto_path, static_result_path)
                        
                        # 添加Web访问URL
                        task['web_url'] = f"/static/results/{task_id}/{os.path.basename(orthophoto_path)}"
                        self.logger.info(f"【ODM】结果已复制到静态目录，Web访问URL: {task['web_url']}")
                        
                        # 生成预览图(如果是GeoTIFF)
                        if orthophoto_path.lower().endswith('.tif') or orthophoto_path.lower().endswith('.tiff'):
                            try:
                                # 首先尝试使用GDAL方法
                                preview_path = os.path.join(static_results_dir, "preview.jpg")
                                if gdal_convert_image(orthophoto_path, preview_path):
                                    # 添加预览图URL
                                    task['preview_url'] = f"/static/results/{task_id}/preview.jpg"
                                    self.logger.info(f"【ODM】已使用GDAL生成预览图: {task['preview_url']}")
                                else:
                                    # 如果GDAL失败，尝试使用subprocess方法运行PIL
                                    if convert_image_with_subprocess(orthophoto_path, preview_path):
                                        task['preview_url'] = f"/static/results/{task_id}/preview.jpg"
                                        self.logger.info(f"【ODM】已使用subprocess-PIL生成预览图: {task['preview_url']}")
                                    else:
                                        self.logger.warning(f"【ODM】无法生成预览图")
                            except Exception as e:
                                self.logger.warning(f"【ODM】生成预览图时发生错误: {str(e)}")
                                
                    except Exception as e:
                        self.logger.warning(f"【ODM】复制结果到静态目录失败: {str(e)}")
                    
                    self._save_tasks()
                    
                    self.logger.info(f"【ODM】任务处理完成: {task_id}, 结果路径: {orthophoto_path}")
                    
                except exceptions.TaskFailedError as e:
                    self.logger.error(f"【ODM】NodeODM任务处理失败: {str(e)}", exc_info=True)
                    task['status'] = 'failed'
                    task['progress'] = 0
                    task['message'] = f'处理失败: {str(e)}'
                    
                    # 尝试获取错误详情
                    try:
                        error_output = odm_task.output()[-10:]  # 获取最后10行输出
                        task['error_details'] = error_output
                        self.logger.error(f"【ODM】错误详情: {error_output}")
                    except Exception:
                        pass
                    
                    self._save_tasks()
            
            except Exception as e:
                self.logger.error(f"【ODM】创建或处理NodeODM任务失败: {str(e)}", exc_info=True)
                task['status'] = 'failed'
                task['progress'] = 0
                task['message'] = f'创建或处理任务失败: {str(e)}'
                self._save_tasks()
            
        except Exception as e:
            self.logger.error(f"【ODM】处理任务时发生异常: {str(e)}", exc_info=True)
            if task_id in self.tasks:
                self.tasks[task_id]['status'] = 'failed'
                self.tasks[task_id]['progress'] = 0
                self.tasks[task_id]['message'] = f'处理异常: {str(e)}'
                self._save_tasks()
    
    def get_task_status(self, task_id):
        """
        获取任务状态
        
        Args:
            task_id: 任务ID
            
        Returns:
            dict: 任务状态信息
        """
        self.logger.info(f"【ODM】获取任务状态: {task_id}")
        task = self.tasks.get(task_id)
        if not task:
            self.logger.warning(f"【ODM】任务不存在: {task_id}")
            return {
                'success': False,
                'message': f'任务不存在: {task_id}'
            }
        
        # 调试日志：打印从内存中获取的完整任务对象
        self.logger.info(f"【ODM_DEBUG】获取到的任务对象内容: {json.dumps(task, ensure_ascii=False, indent=2)}")

        # 返回任务状态
        self.logger.debug(f"【ODM】任务状态: {task['status']}, 进度: {task['progress']}%, 消息: {task['message']}")
        
        # 如果任务完成且有结果路径，准备下载URL
        download_url = None
        if task['status'] == 'completed' and task.get('result_path'):
            download_url = f"/api/odm/download/{task_id}"
        
        result = {
            'success': True,
            'task_id': task_id,
            'status': task['status'],
            'progress': task['progress'],
            'message': task['message'],
            'result_path': download_url,
            'name': task['name'],
            'created_at': task['created_at'],
            'file_count': task.get('file_count', 0)
        }
        
        # 添加其他可能的字段，确保nodeodm_task_id被包含
        for field in ['web_url', 'preview_url', 'zip_path', 'nodeodm_task_id']:
            if field in task:
                result[field] = task[field]
        
        # 直接生成可用的ZIP下载链接
        if result.get('nodeodm_task_id'):
            result['zip_download_url'] = f"http://{self.nodeodm_host}:{self.nodeodm_port}/task/{result['nodeodm_task_id']}/download/all.zip"

        # 调试日志：打印最终返回给前端的响应
        self.logger.info(f"【ODM_DEBUG】将返回给前端的响应: {json.dumps(result, ensure_ascii=False, indent=2)}")

        return result
    
    def get_all_tasks(self):
        """
        获取所有任务
        
        Returns:
            list: 任务列表
        """
        self.logger.info(f"【ODM】获取所有任务，共 {len(self.tasks)} 个任务")
        tasks_list = []
        for task_id, task in self.tasks.items():
            # 准备下载URL
            download_url = None
            if task['status'] == 'completed' and task.get('result_path'):
                download_url = f"/api/odm/download/{task_id}"
            
            tasks_list.append({
                'task_id': task_id,
                'name': task['name'],
                'status': task['status'],
                'progress': task['progress'],
                'message': task['message'],
                'created_at': task['created_at'],
                'result_path': download_url,
                'file_count': task.get('file_count', 0),
                'nodeodm_task_id': task.get('nodeodm_task_id')
            })
        
        return sorted(tasks_list, key=lambda x: x['created_at'], reverse=True)

    def get_task_result(self, task_id):
        """
        获取任务结果文件路径
        
        Args:
            task_id: 任务ID
            
        Returns:
            dict: 包含结果文件路径的字典
        """
        self.logger.info(f"【ODM】获取任务结果: {task_id}")
        task = self.tasks.get(task_id)
        if not task:
            self.logger.warning(f"【ODM】任务不存在: {task_id}")
            return {
                'success': False,
                'message': f'任务不存在: {task_id}'
            }
        
        if task['status'] != 'completed':
            self.logger.warning(f"【ODM】任务未完成，无法获取结果: {task_id}, 状态: {task['status']}")
            return {
                'success': False,
                'message': f'任务未完成，无法获取结果，当前状态: {task["status"]}'
            }
        
        # 优先返回ZIP文件（如果存在）
        if 'zip_path' in task and os.path.exists(task['zip_path']):
            # 检查文件是否可访问
            try:
                # 尝试打开文件检查访问权限
                with open(task['zip_path'], 'rb') as test_f:
                    test_f.read(1)
                
                self.logger.info(f"【ODM】返回ZIP结果文件: {task['zip_path']}")
                return {
                    'success': True,
                    'task_id': task_id,
                    'result_path': task['zip_path'],
                    'file_name': os.path.basename(task['zip_path']),
                    'is_zip': True
                }
            except Exception as e:
                self.logger.warning(f"【ODM】ZIP文件无法访问: {task['zip_path']}, 错误: {str(e)}")
                # 如果ZIP文件无法访问，回退到使用正射影像文件
                if not task.get('result_path') or not os.path.exists(task.get('result_path', '')):
                    self.logger.warning(f"【ODM】任务结果不存在: {task_id}")
                    return {
                        'success': False,
                        'message': '任务结果不存在'
                    }
                else:
                    return {
                        'success': True,
                        'task_id': task_id,
                        'result_path': task['result_path'],
                        'file_name': os.path.basename(task['result_path']),
                        'is_zip': False
                    }
        else:
            # 否则返回正射影像文件
            if not task.get('result_path') or not os.path.exists(task.get('result_path', '')):
                self.logger.warning(f"【ODM】任务结果不存在: {task_id}")
                return {
                    'success': False,
                    'message': '任务结果不存在'
                }
            else:
                return {
                    'success': True,
                    'task_id': task_id,
                    'result_path': task['result_path'],
                    'file_name': os.path.basename(task['result_path']),
                    'is_zip': False
                } 