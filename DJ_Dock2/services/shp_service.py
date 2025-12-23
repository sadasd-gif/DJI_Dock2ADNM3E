import os
import glob
import uuid
import zipfile
import shutil
import base64
import logging
import tempfile
import json
from pathlib import Path
import traceback

# 由于此服务与 process_shp_enhanced 在同一个 services 目录下，因此可以直接导入
# 确保 shp_processor 是一个包 (包含 __init__.py)
from .shp_processor import process_shp_enhanced

# 配置日志记录
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# 配置日志
logger = logging.getLogger(__name__)  # 这样定义logger变量

class ShpService:
    """
    负责处理SHP文件生成航线图和导航二维码的服务.
    """
    def __init__(self, config):
        """
        初始化服务.

        Args:
            config (Config): 应用的配置对象.
        """
        self.config = config
        # 从配置对象中获取临时目录路径，如果未定义则使用默认值
        self.temp_base_dir = getattr(config, 'SHP_TEMP_DIR', 'temp/shp_runs')
        os.makedirs(self.temp_base_dir, exist_ok=True)
        logger.info(f"SHP服务已初始化, 临时文件根目录: {self.temp_base_dir}")

        # 确保服务目录存在
        self.output_dir = os.path.join(self.config.TEMP_DIR, 'shp_runs')
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 确保临时目录和结果目录存在
        self.static_results_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'results')
        self.maps_dir = os.path.join(self.static_results_dir, 'maps')
        self.qr_codes_dir = os.path.join(self.static_results_dir, 'qr_codes')
        self.kmz_dir = os.path.join(self.static_results_dir, 'kmz')
        
        os.makedirs(self.maps_dir, exist_ok=True)
        os.makedirs(self.qr_codes_dir, exist_ok=True)
        os.makedirs(self.kmz_dir, exist_ok=True)
        
        logger.info(f"SHP服务初始化完成，输出目录: {self.output_dir}")
        logger.info(f"地图输出目录: {self.maps_dir}")
        logger.info(f"二维码输出目录: {self.qr_codes_dir}")
        logger.info(f"KMZ输出目录: {self.kmz_dir}")

    def _encode_image_to_base64(self, image_path):
        """将图片文件编码为Base64字符串."""
        try:
            with open(image_path, "rb") as image_file:
                encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
                return f"data:image/png;base64,{encoded_string}"
        except FileNotFoundError:
            logger.error(f"无法找到要编码的图片: {image_path}")
            return None
        except Exception as e:
            logger.error(f"编码图片时发生错误 {image_path}: {e}")
            return None

    def process_shp_zip(self, file_info):
        """处理SHP ZIP文件
        
        Args:
            file_info: 上传文件信息
            
        Returns:
            处理结果
        """
        try:
            logger.info(f"开始处理SHP ZIP文件: {file_info.get('filename', '未知文件名')}")
            
            # 这里的代码实际上没有被使用，所有的处理逻辑都在ShpUploadHandler中实现
            # 如果需要在ShpUploadHandler中调用本服务，可以在此实现核心逻辑
            
            return {
                "success": True,
                "message": "SHP文件处理由处理器直接处理"
            }
            
        except Exception as e:
            logger.error(f"处理SHP文件时出错: {str(e)}")
            traceback.print_exc()
            return {
                "success": False,
                "error": f"处理SHP文件时发生错误: {str(e)}"
            }

    def process_shp_zip_old(self, zip_file_storage):
        """
        处理上传的包含SHP文件的ZIP压缩包.

        Args:
            zip_file_storage: Werkzeug FileStorage 对象 (从Flask request.files 获取).

        Returns:
            一个包含处理结果的字典, 或在失败时返回包含错误信息的字典.
        """
        # 为本次运行创建一个唯一的临时目录
        run_id = str(uuid.uuid4())
        run_dir = os.path.join(self.temp_base_dir, run_id)
        os.makedirs(run_dir, exist_ok=True)
        logger.info(f"开始处理新的SHP任务, ID: {run_id}, 目录: {run_dir}")

        # zip_file_storage 在Tornado中是一个字典，而不是FileStorage对象
        file_info = zip_file_storage
        original_fname = file_info['filename']
        zip_body = file_info['body']

        try:
            # 1. 保存ZIP文件
            zip_path = os.path.join(run_dir, original_fname)
            with open(zip_path, 'wb') as f:
                f.write(zip_body)
            
            extract_dir = os.path.join(run_dir, 'extracted')
            os.makedirs(extract_dir, exist_ok=True)
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            logger.info(f"文件已解压至: {extract_dir}")

            # 2. 查找解压后的 .shp 文件
            shp_files = glob.glob(os.path.join(extract_dir, '**', '*.shp'), recursive=True)
            if not shp_files:
                logger.error(f"任务 {run_id}: 在ZIP包中未找到.shp文件")
                raise ValueError("上传的ZIP压缩包中必须包含一个.shp文件。")
            
            shp_path = shp_files[0]
            if len(shp_files) > 1:
                logger.warning(f"任务 {run_id}: 找到多个.shp文件, 将只使用第一个: {shp_path}")
            
            logger.info(f"任务 {run_id}: 找到SHP文件: {shp_path}")

            # 3. 调用核心处理脚本
            output_dir = os.path.join(run_dir, 'output')
            logger.info(f"任务 {run_id}: 开始调用核心处理脚本, 输出目录: {output_dir}")
            
            # 调用改造后的 main 函数, 并禁用绘图窗口
            result_paths = process_shp_enhanced.main(shp_file=shp_path, output_dir=output_dir, show_plot=False)
            logger.info(f"任务 {run_id}: 核心脚本处理完成")

            # 4. 收集并编码结果
            planning_map_path = result_paths.get("map_image")
            qr_codes_dir = result_paths.get("qr_code_dir")

            # 编码规划图
            planning_map_base64 = self._encode_image_to_base64(planning_map_path)
            if not planning_map_base64:
                raise ValueError("未能生成或找到规划图。")

            # 编码二维码
            qr_codes_base64 = []
            if qr_codes_dir and os.path.isdir(qr_codes_dir):
                qr_files = sorted(glob.glob(os.path.join(qr_codes_dir, '*.png')))
                for qr_file in qr_files:
                    qr_base64 = self._encode_image_to_base64(qr_file)
                    if qr_base64:
                        file_name = os.path.basename(qr_file)
                        qr_codes_base64.append({
                            "id": os.path.splitext(file_name)[0],
                            "image": qr_base64
                        })
            
            logger.info(f"任务 {run_id}: 成功编码 {len(qr_codes_base64)} 个二维码和1张规划图。")

            # 5. 准备成功响应
            return {
                "success": True,
                "planning_map": planning_map_base64,
                "qr_codes": qr_codes_base64
            }

        except Exception as e:
            logger.error(f"处理SHP任务 {run_id} 时发生严重错误: {e}", exc_info=True)
            # 返回错误信息
            return {"success": False, "error": str(e)}

        finally:
            # 6. 清理临时目录
            try:
                shutil.rmtree(run_dir)
                logger.info(f"成功清理临时目录: {run_dir}")
            except OSError as e:
                logger.error(f"清理临时目录 {run_dir} 失败: {e}") 