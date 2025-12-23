import tornado.web
import json
import logging
import os
import zipfile
import shutil
from datetime import datetime
import tornado.gen
import tornado.concurrent
import tornado.ioloop

from services.shp_processor.process_shp_enhanced import process_shp
from services.dji_workflow_service import DJIWorkflowService

logger = logging.getLogger(__name__)

class LocalShpHandler(tornado.web.RequestHandler):
    """
    处理本地SHP文件的航线生成请求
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

    def initialize(self, config):
        """初始化处理器"""
        self.config = config
        self.app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # 本地SHP文件目录
        # app_root = /Users/cwh/Desktop/hunan/620 (2)/620/DJ_Dock2
        # 需要到 /Users/cwh/Desktop/hunan/620 (2)/620/
        self.local_shp_dir = os.path.dirname(self.app_root)
        
        # 临时目录
        self.temp_dir = os.path.join(self.app_root, "temp", "shp_runs")
        os.makedirs(self.temp_dir, exist_ok=True)
        
        # KMZ输出目录
        self.kmz_output_dir = os.path.join(self.app_root, "static", "results", "kmz")
        os.makedirs(self.kmz_output_dir, exist_ok=True)
        
        # QR码输出目录
        self.qr_output_dir = os.path.join(self.app_root, "static", "results", "qr_codes")
        os.makedirs(self.qr_output_dir, exist_ok=True)
        
        # 获取大疆工作流服务
        app = self.application
        if hasattr(app, 'workflow_service'):
            self.workflow_service = app.workflow_service
        else:
            self.workflow_service = DJIWorkflowService(config)

    @tornado.gen.coroutine
    def post(self):
        """处理POST请求"""
        try:
            # 解析请求体
            data = json.loads(self.request.body)
            shp_file = data.get('shp_file', '')
            task_id = data.get('taskId', '')
            spot_code = data.get('spotCode', '')
            
            logger.info(f"接收到本地SHP处理请求: shp_file={shp_file}, task_id={task_id}, spot_code={spot_code}")
            
            if not shp_file:
                self.set_status(400)
                self.write(json.dumps({
                    "success": False,
                    "message": "缺少shp_file参数"
                }))
                return
            
            # 构建本地SHP文件路径
            shp_zip_path = os.path.join(self.local_shp_dir, shp_file)
            
            if not os.path.exists(shp_zip_path):
                logger.error(f"本地SHP文件不存在: {shp_zip_path}")
                self.set_status(404)
                self.write(json.dumps({
                    "success": False,
                    "message": f"本地SHP文件不存在: {shp_file}"
                }))
                return
            
            # 异步处理SHP文件
            result = yield self.process_local_shp_async(shp_zip_path, spot_code)
            
            self.write(json.dumps(result))
            
        except Exception as e:
            logger.error(f"处理本地SHP请求失败: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write(json.dumps({
                "success": False,
                "message": f"处理失败: {str(e)}"
            }))
    
    @tornado.gen.coroutine
    def process_local_shp_async(self, shp_zip_path, spot_code):
        """异步处理本地SHP文件"""
        future = tornado.concurrent.Future()
        
        tornado.ioloop.IOLoop.current().run_in_executor(
            None,
            lambda: future.set_result(self.process_local_shp(shp_zip_path, spot_code))
        )
        
        result = yield future
        return result
    
    def process_local_shp(self, shp_zip_path, spot_code):
        """处理本地SHP文件"""
        try:
            # 创建运行ID（包含微秒以避免冲突）
            run_id = f"shp{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
            run_dir = os.path.join(self.temp_dir, run_id)
            os.makedirs(run_dir, exist_ok=True)
            
            logger.info("=" * 80)
            logger.info(f"🔍 [本地SHP处理] 开始处理")
            logger.info(f"   SHP文件路径: {shp_zip_path}")
            logger.info(f"   SHP文件名: {os.path.basename(shp_zip_path)}")
            logger.info(f"   spotCode: {spot_code}")
            logger.info(f"   run_id: {run_id}")
            logger.info("=" * 80)
            
            # 解压ZIP文件
            extract_dir = os.path.join(run_dir, "extracted")
            os.makedirs(extract_dir, exist_ok=True)
            
            with zipfile.ZipFile(shp_zip_path, 'r') as zip_ref:
                zip_ref.extractall(extract_dir)
            
            # 查找SHP文件（跳过macOS隐藏文件）
            shp_files = []
            for root, dirs, files in os.walk(extract_dir):
                # 跳过 __MACOSX 目录
                if '__MACOSX' in root:
                    continue
                for file in files:
                    # 跳过以 ._ 开头的隐藏文件
                    if file.endswith('.shp') and not file.startswith('._'):
                        shp_files.append(os.path.join(root, file))
            
            if not shp_files:
                return {
                    "success": False,
                    "message": "ZIP文件中没有找到SHP文件"
                }
            
            shp_file_path = shp_files[0]
            logger.info(f"找到SHP文件: {shp_file_path}")
            
            # 读取SHP文件获取图斑边界
            import geopandas as gpd
            gdf = gpd.read_file(shp_file_path)
            
            logger.info(f"读取SHP文件成功，包含 {len(gdf)} 个图斑")
            logger.info(f"原始坐标系统: {gdf.crs}")
            
            # 检查是否有图斑数据
            if len(gdf) == 0:
                return {
                    "success": False,
                    "message": "SHP文件中没有图斑数据"
                }
            
            # 🔧 转换坐标系统为WGS84 (EPSG:4326)
            if gdf.crs is not None and gdf.crs != 'EPSG:4326':
                logger.info(f"转换坐标系统: {gdf.crs} -> EPSG:4326")
                gdf = gdf.to_crs('EPSG:4326')
            else:
                logger.warning("SHP文件没有坐标系统信息，假设已经是WGS84")
            
            # 🔧 提取所有图斑的边界坐标
            all_rings = []
            for idx, row in gdf.iterrows():
                geom = row.geometry
                
                # 提取外环坐标
                if geom.geom_type == 'Polygon':
                    coords = list(geom.exterior.coords)
                    all_rings.append(coords)
                elif geom.geom_type == 'MultiPolygon':
                    # 如果是多边形集合，提取所有多边形
                    for poly in geom.geoms:
                        coords = list(poly.exterior.coords)
                        all_rings.append(coords)
                else:
                    logger.warning(f"跳过不支持的几何类型: {geom.geom_type}")
                    continue
            
            if len(all_rings) == 0:
                return {
                    "success": False,
                    "message": "没有找到有效的多边形数据"
                }
            
            # 转换为前端期望的格式（多个rings）
            rings_data = {
                "rings": all_rings
            }
            
            logger.info(f"提取图斑边界成功，共 {len(all_rings)} 个图斑")
            logger.info(f"第一个图斑坐标点数: {len(all_rings[0]) if all_rings else 0}")
            logger.info(f"第一个坐标点: {all_rings[0][0] if all_rings and all_rings[0] else 'N/A'}")
            logger.info(f"前3个坐标点: {all_rings[0][:3] if all_rings and all_rings[0] else 'N/A'}")
            
            # 返回rings格式（与外部API一致）
            return {
                "success": True,
                "data": {
                    "rings": json.dumps(rings_data),
                    "tbbsm": spot_code,
                    "spot_code": spot_code
                }
            }
            
        except Exception as e:
            logger.error(f"处理本地SHP文件时出错: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": str(e)
            }