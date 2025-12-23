# app.py
import tornado.ioloop
import tornado.web
import tornado.autoreload
import tornado.log
import tornado.options
import tornado.locks
import tornado.queues
import logging
import os
import signal
import sys
import json
import urllib3
import platform
from handlers.route_handler import RouteHandler
from handlers.download_handler import DownloadHandler
from handlers.route_list_handler import RouteListHandler
from handlers.route_execute_handler import RouteExecuteHandler
from handlers.route_test_handler import RouteTestHandler
from handlers.flight_task_handlers import FlightTaskListHandler, MediaResourceHandler
from handlers.image_proxy_handler import ImageProxyHandler
from handlers.direct_image_handler import DirectImageHandler
from handlers.odm_handler import ODMUploadHandler, ODMTaskStatusHandler, ODMDownloadHandler, ODMRedirectHandler
from handlers.ai_handler import AIAnalyzeHandler, AITaskStatusHandler, AIResultHandler, AIDownloadHandler
from handlers.device_state_handler import DeviceStateHandler
from handlers.location_websocket_handler import LocationWebSocketHandler
from handlers.gnss_websocket_handler import GNSSWebSocketHandler  # 新增GNSS WebSocket处理程序
from handlers.drone_status_handler import DroneStatusHandler
from handlers.drone_data_handler import DroneDataWebSocketHandler  # 无人机数据WebSocket
from handlers.drone_position_handler import DronePositionHandler  # 无人机位置数据接收
from handlers.test_waypoint_handler import TestWaypointsHandler, TestWaypointReachedHandler, TestWaypointPhotoHandler  # 测试航点handlers
from handlers.kmz_send_handler import KMZSendHandler  # KMZ文件发送
from handlers.waypoint_photo_handler import EnableWaypointPhotoHandler, DisableWaypointPhotoHandler, WaypointPhotoStatusHandler  # 航点拍照handlers
# 照片上传服务使用 photo_receiver_service.py (Flask独立服务，端口5000)
from handlers.wayline_preview_handler import WaylinePreviewHandler
from handlers.shp_handler import ShpUploadHandler
from handlers.kmz_download_handler import KMZDownloadHandler
from handlers.evidence_upload_handler import EvidenceUploadHandler
from handlers.live_stream_handler import LiveStreamHandler
from handlers.manual_route_handler import ManualRouteHandler
from handlers.navigation_handler import NavigationQRHandler, NavigationSearchHandler
from handlers.local_shp_handler import LocalShpHandler
from handlers.config_handler import ConfigHandler  # 配置信息handler
from task_module.task_handler import TaskHandler
from task_module.waypoint_handler import WaypointHandler

# 禁用 SSL 证书验证警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

from config import Config
from services.dji_workflow_service import DJIWorkflowService
from services.kmz_generator import KMZGeneratorService as OriginalKMZGeneratorService
from services.shp_processor.kmz_generator import KMZGeneratorService as ShpKMZGeneratorService
from services.wayline_list_service import WaylineListService
from services.flight_task_service import FlightTaskService
from services.flight_task_media_service import FlightTaskMediaService
from services.odm_processing_service import ODMProcessingService
from services.ai_analysis_service import AIAnalysisService
from services.device_state_service import DeviceStateService
from services.gnss_service import GNSSService  # 新增GNSS服务
from services.drone_data_service import get_drone_data_service  # 无人机数据服务
from services.shp_service import ShpService
from services.shp_processor.calculate_ground_coverage import calculate_ground_coverage
from services.database_service import DatabaseService  # 数据库服务
from services.task_sync_service import TaskSyncService  # 任务同步服务
from task_module.task_service import TaskService  # 任务爬虫服务
from tornado.ioloop import PeriodicCallback  # 定时任务

# 检测是否在Windows环境下
is_windows = platform.system() == 'Windows'
if is_windows:
    try:
        import colorama
        colorama.init()  # 初始化colorama，使ANSI颜色在Windows控制台中工作
        print("已启用Windows彩色终端支持")
    except ImportError:
        print("提示: 安装colorama可以在Windows上获得彩色日志支持 (pip install colorama)")

# 配置日志
# 添加彩色日志格式化类
class ColoredFormatter(logging.Formatter):
    """为不同级别的日志添加颜色"""
    
    COLORS = {
        'DEBUG': '\033[94m',  # 蓝色
        'INFO': '\033[92m',   # 绿色
        'WARNING': '\033[93m', # 黄色
        'ERROR': '\033[91m',   # 红色
        'CRITICAL': '\033[95m', # 紫色
        'RESET': '\033[0m'     # 重置颜色
    }
    
    def format(self, record):
        log_color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        log_fmt = f"{log_color}%(asctime)s - %(name)s - %(levelname)s - %(message)s{self.COLORS['RESET']}"
        formatter = logging.Formatter(log_fmt, datefmt='%Y-%m-%d %H:%M:%S')
        return formatter.format(record)

# 配置日志处理器
root_logger = logging.getLogger()
root_logger.setLevel(logging.DEBUG)

# 移除已有的处理器
for handler in root_logger.handlers:
    root_logger.removeHandler(handler)

# 添加控制台处理器
console_handler = logging.StreamHandler()
console_handler.setFormatter(ColoredFormatter())
root_logger.addHandler(console_handler)

# 创建一个文件处理器用于记录所有日志到文件
log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, 'app.log')
file_handler = logging.FileHandler(log_file, encoding='utf-8')
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
root_logger.addHandler(file_handler)

logger = logging.getLogger('app')

class CORSStaticFileHandler(tornado.web.StaticFileHandler):
    """支持CORS的静态文件处理器"""
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        self.set_status(204)
        self.finish()

class MainHandler(tornado.web.RequestHandler):
    async def get(self):
        self.render("index.html")

class ODMPageHandler(tornado.web.RequestHandler):
    async def get(self):
        self.render("odm_processing.html")

class DeviceStatePageHandler(tornado.web.RequestHandler):
    async def get(self):
        self.render("device_state.html")

def make_app(config):
    # 确保临时目录存在
    if not os.path.exists(config.TEMP_DIR):
        os.makedirs(config.TEMP_DIR)
        logger.info(f"创建临时目录: {config.TEMP_DIR}")
    
    # 创建数据目录
    data_dir = os.path.join(os.path.dirname(__file__), 'data')
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
        logger.info(f"创建数据目录: {data_dir}")
    
    # 创建静态结果目录
    static_results_dir = os.path.join(os.path.dirname(__file__), 'static', 'results')
    if not os.path.exists(static_results_dir):
        os.makedirs(static_results_dir)
        logger.info(f"创建静态结果目录: {static_results_dir}")

    # 创建服务实例
    workflow_service = DJIWorkflowService(config)
    # 使用 shp_processor 目录下的 KMZGeneratorService
    kmz_service = ShpKMZGeneratorService(config.TEMP_DIR)
    wayline_list_service = WaylineListService(config)
    flight_task_media_service = FlightTaskMediaService(config)
    flight_task_service = FlightTaskService(config)
    odm_processing_service = ODMProcessingService(config)
    ai_analysis_service = AIAnalysisService(config)
    device_state_service = DeviceStateService(config)
    gnss_service = GNSSService(config)  # 创建GNSS服务实例
    shp_service = ShpService(config)
    
    # 创建数据库和同步服务
    database_service = None
    task_sync_service = None
    
    if getattr(config, 'ENABLE_DB_SYNC', False):
        try:
            logger.info("=" * 60)
            logger.info("初始化PostgreSQL数据库服务...")
            database_service = DatabaseService(config)
            database_service.connect()
            logger.info("数据库连接成功！")
            
            # 创建任务爬虫服务实例
            task_crawler_service = TaskService(config)
            
            # 创建同步服务
            task_sync_service = TaskSyncService(config, task_crawler_service, database_service)
            logger.info("任务同步服务初始化完成")
            logger.info("=" * 60)
        except Exception as e:
            logger.error(f"数据库服务初始化失败: {str(e)}")
            logger.warning("将使用爬虫模式（实时查询）")
            database_service = None
            task_sync_service = None
    else:
        logger.info("数据库同步功能未启用，使用爬虫模式（实时查询）")
    
    # 设置服务之间的依赖关系
    flight_task_service.set_media_service(flight_task_media_service)
    
    # 输出OSS配置状态
    if config.ENABLE_OSS_UPLOAD:
        logger.info("阿里云OSS上传功能已启用")
        logger.info(f"OSS配置 - Endpoint: {config.ALIYUN_ENDPOINT}, Bucket: {config.ALIYUN_BUCKET_NAME}")
        logger.info("大疆工作流服务已启用")
    else:
        logger.info("阿里云OSS上传功能已禁用")
        logger.info("大疆工作流服务也将被跳过（依赖于OSS上传）")
    
    logger.info("航线列表API已启用，访问路径: /api/route/list")
    logger.info("航线测试API已启用，访问路径: /api/route/test")
    logger.info("航线执行API已启用，访问路径: /api/route/execute")
    logger.info("航线预览API已启用，访问路径: /api/route/preview?filename={kmz_filename}")
    logger.info("飞行任务列表API已启用，访问路径: /api/route/flight_task_list")
    logger.info("获取媒体资源API已启用，访问路径: /api/route/get_media_resource?wayline_uuid={uuid}")
    logger.info("图片代理API已启用，访问路径: /api/proxy/image?url={encoded_url}")
    logger.info("直接图片访问API已启用，访问路径: /api/direct_image/{encoded_url}/{filename}")
    logger.info("ODM图片上传API已启用，访问路径: /api/odm/upload")
    logger.info("ODM任务状态API已启用，访问路径: /api/odm/task/{task_id}")
    logger.info("ODM任务列表API已启用，访问路径: /api/odm/tasks")
    logger.info("ODM下载API已启用，访问路径: /api/odm/download/{task_id}")
    # 新增AI分析相关日志
    logger.info("AI变化分析上传API已启用，访问路径: /api/ai/analyze")
    logger.info("AI变化分析任务状态API已启用，访问路径: /api/ai/task/{task_id}")
    logger.info("AI变化分析任务列表API已启用，访问路径: /api/ai/tasks")
    logger.info("AI变化分析结果API已启用，访问路径: /api/ai/result/{task_id}")
    logger.info("AI变化分析下载API已启用，访问路径: /api/ai/download/{task_id}?format=zip")
    # 新增设备状态API日志
    logger.info("设备状态API已启用，访问路径: /api/device/state?device_sn={device_sn}")
    logger.info("设备位置WebSocket已启用，访问路径: /api/location/ws")
    logger.info("GNSS位置WebSocket已启用，访问路径: /api/gnss/ws")  # 新增GNSS WebSocket日志
    logger.info("无人机数据WebSocket已启用，访问路径: /api/drone/data/ws")  # 新增无人机数据WebSocket
    logger.info("KMZ文件发送API已启用，访问路径: /api/kmz/send")  # 新增KMZ发送API
    logger.info("设备状态页面已启用，访问路径: /device_state")
    logger.info("首页已启用，访问路径: /")
    logger.info("ODM处理页面已启用，访问路径: /odm (将重定向到http://localhost:3000)")
    logger.info("SHP航线规划API已启用，访问路径: /api/shp/upload")
    logger.info("图斑任务查询API已启用，访问路径: /api/task/query")
    logger.info("航点提取API已启用，访问路径: /api/waypoint/extract")
    logger.info("最小外包矩形计算API已启用，访问路径: /api/waypoint/calculate_mbr")
    logger.info("MBR航线生成API已启用，访问路径: /api/waypoint/generate_route")
    logger.info("批量航线生成API已启用，访问路径: /api/waypoint/generate_batch_route")
    logger.info("重新生成航线API已启用，访问路径: /api/waypoint/regenerate_routes")
    # 照片上传服务使用 photo_receiver_service.py (Flask独立服务，端口5000)
    # 照片按图版(spotCode)分类保存到 uploaded_photos/{spotCode}/
    # 前端通过 /uploaded_photos/{spotCode}/{filename} 访问照片
    logger.info("照片接收服务(Flask)将在端口5000启动，照片按spotCode分类保存")

    # 创建应用实例
    application = tornado.web.Application([
        (r"/", MainHandler),
        (r"/odm", ODMPageHandler),  # 保留原始页面处理器
        (r"/device_state", DeviceStatePageHandler),  # 添加设备状态页面处理器
        (r"/api/generate_route", RouteHandler, {"kmz_service": kmz_service, "config": config}),
        (r"/api/route/download/([^/]+)", DownloadHandler, {"config": config}),
        (r"/api/route/list", RouteListHandler, {"config": config}),
        (r"/api/route/test", RouteTestHandler, {"config": config}),
        (r"/api/route/execute", RouteExecuteHandler, {
            "config": config, 
            "wayline_list_service": wayline_list_service, 
            "flight_task_service": flight_task_service,
            "device_state_service": device_state_service
        }),
        (r"/api/route/preview", WaylinePreviewHandler, {
            "config": config,
            "kmz_service": kmz_service
        }),
        (r"/api/route/flight_task_list", FlightTaskListHandler, {
            "config": config,
            "flight_task_media_service": flight_task_media_service
        }),
        (r"/api/route/get_media_resource", MediaResourceHandler, {
            "config": config,
            "flight_task_media_service": flight_task_media_service
        }),
        (r"/api/proxy/image", ImageProxyHandler, {"config": config}),
        (r"/api/proxy/image/(.*)", ImageProxyHandler, {"config": config}),
        # 添加直接图片访问处理器，支持两种URL格式
        (r"/api/direct_image/([^/]+)", DirectImageHandler, {"config": config}),  # 不带文件名
        (r"/api/direct_image/([^/]+)/([^/]+)", DirectImageHandler, {"config": config}),  # 带文件名，用于下载
        # 添加ODM处理相关路由
        (r"/api/odm/upload", ODMUploadHandler, {
            "config": config,
            "odm_processing_service": odm_processing_service
        }),
        (r"/api/odm/task/([^/]+)", ODMTaskStatusHandler, {
            "config": config,
            "odm_processing_service": odm_processing_service
        }),
        (r"/api/odm/tasks", ODMTaskStatusHandler, {
            "config": config,
            "odm_processing_service": odm_processing_service
        }),
        (r"/api/odm/download/([^/]+)", ODMDownloadHandler, {
            "config": config,
            "odm_processing_service": odm_processing_service
        }),
        # 添加ODM重定向路由
        (r"/api/odm/redirect", ODMRedirectHandler, {"config": config}),
        # 添加AI分析相关路由
        (r"/api/ai/analyze", AIAnalyzeHandler, {
            "config": config,
            "ai_analysis_service": ai_analysis_service
        }),
        (r"/api/ai/task/([^/]+)", AITaskStatusHandler, {
            "config": config,
            "ai_analysis_service": ai_analysis_service
        }),
        (r"/api/ai/tasks", AITaskStatusHandler, {
            "config": config,
            "ai_analysis_service": ai_analysis_service
        }),
        (r"/api/ai/result/([^/]+)", AIResultHandler, {
            "config": config,
            "ai_analysis_service": ai_analysis_service
        }),
        (r"/api/ai/download/([^/]+)", AIDownloadHandler, {
            "config": config,
            "ai_analysis_service": ai_analysis_service
        }),
        # 新增SHP处理路由
        (r"/api/shp/upload", ShpUploadHandler, {
            "config": config,
            "shp_service": shp_service
        }),
        # 添加图斑任务相关路由
        (r"/api/task/query", TaskHandler, {
            "config": config,
            "database_service": database_service
        }),
        # 添加本地SHP处理路由
        (r"/api/task/process_local_shp", LocalShpHandler, {
            "config": config
        }),
        # 添加同步管理API
        (r"/api/task/sync", SyncManagementHandler, {
            "config": config,
            "task_sync_service": task_sync_service
        }),
        # 添加航点提取相关路由
        (r"/api/waypoint/extract", WaypointHandler, {
            "config": config
        }),
        (r"/api/waypoint/calculate_mbr", WaypointHandler, {
            "config": config
        }),
        (r"/api/waypoint/generate_route", WaypointHandler, {
            "config": config
        }),
        (r"/api/waypoint/generate_batch_route", WaypointHandler, {
            "config": config
        }),
        (r"/api/waypoint/regenerate_routes", WaypointHandler, {
            "config": config
        }),
        # 导航相关API
        (r"/api/navigation/qr", NavigationQRHandler, {"config": config}),
        (r"/api/navigation/search", NavigationSearchHandler, {"config": config}),
        # 添加举证成果上传路由
        (r"/api/evidence/upload", EvidenceUploadHandler, {
            "config": config
        }),
        # 添加设备状态相关路由
        (r"/api/device/state", DeviceStateHandler, {
            "config": config,
            "device_state_service": device_state_service
        }),
        # 添加设备位置WebSocket路由
        (r"/api/location/ws", LocationWebSocketHandler, {
            "config": config,
            "device_state_service": device_state_service
        }),
        # 添加GNSS WebSocket处理路由
        (r"/api/gnss/ws", GNSSWebSocketHandler, {
            "config": config, 
            "gnss_service": gnss_service
        }),
        # 新增无人机状态API
        (r"/api/device/status", DroneStatusHandler, {
            "config": config,
            "device_state_service": device_state_service
        }),
        # 添加KMZ文件下载处理器
        (r"/api/download_kmz", KMZDownloadHandler, {
            "config": config,
            "kmz_dir": os.path.join(os.path.dirname(__file__), "static", "results", "kmz")
        }),
        # 添加无人机数据WebSocket路由
        (r"/api/drone/data/ws", DroneDataWebSocketHandler, {
            "config": config
        }),
        # 添加无人机位置数据接收路由（用于测试模拟器）
        (r"/api/drone/position", DronePositionHandler, {
            "config": config
        }),
        # 添加测试航点相关路由
        (r"/api/test/waypoints", TestWaypointsHandler, {
            "config": config
        }),
        (r"/api/test/waypoint_reached", TestWaypointReachedHandler, {
            "config": config
        }),
        (r"/api/test/waypoint_photo", TestWaypointPhotoHandler, {
            "config": config
        }),
        # 添加KMZ文件发送路由
        (r"/api/kmz/send", KMZSendHandler, {
            "config": config
        }),
        # 添加航点自动拍照路由
        (r"/api/waypoint_photo/enable", EnableWaypointPhotoHandler, {
            "config": config
        }),
        (r"/api/waypoint_photo/disable", DisableWaypointPhotoHandler, {
            "config": config
        }),
        (r"/api/waypoint_photo/status", WaypointPhotoStatusHandler, {
            "config": config
        }),
        
        (r"/api/config", ConfigHandler, {
            "config": config
        }),
        
        # 直播流管理API
        (r"/api/live/sources", LiveStreamHandler, {"config": config}),
        (r"/api/live/status/(.*)", LiveStreamHandler, {"config": config}),
        (r"/api/live/control", LiveStreamHandler, {"config": config}),
        
        # 手动航线上传API
        (r"/api/manual_route/upload", ManualRouteHandler, {
            "config": config,
            "kmz_service": kmz_service,
            "workflow_service": workflow_service
        }),
        # 添加静态文件处理器（支持CORS）
        (r"/static/(.*)", CORSStaticFileHandler, {"path": os.path.join(os.path.dirname(__file__), "static")}),
        # 添加temp目录的访问路由，用于图版任务生成的KMZ文件访问（支持CORS）
        (r"/temp/(.*)", CORSStaticFileHandler, {"path": os.path.join(os.path.dirname(__file__), "temp")}),
        # 添加uploaded_photos目录的访问路由，用于照片接收服务上传的照片访问（支持CORS）
        (r"/uploaded_photos/(.*)", CORSStaticFileHandler, {"path": os.path.join(os.path.dirname(__file__), "uploaded_photos")}),
        # 添加uploaded_metadata目录的访问路由（支持CORS）
        (r"/uploaded_metadata/(.*)", CORSStaticFileHandler, {"path": os.path.join(os.path.dirname(__file__), "uploaded_metadata")}),
        (r"/(.*)", tornado.web.StaticFileHandler, {
            "path": os.path.join(os.path.dirname(__file__), "static"),
            "default_filename": "index.html"
        })
    ],
        workflow_service=workflow_service,
        wayline_list_service=wayline_list_service,
        flight_task_service=flight_task_service,
        flight_task_media_service=flight_task_media_service,
        odm_processing_service=odm_processing_service,
        ai_analysis_service=ai_analysis_service,
        device_state_service=device_state_service,
        shp_service=shp_service,
        database_service=database_service,
        task_sync_service=task_sync_service,
        template_path=os.path.join(os.path.dirname(__file__), "templates"),
        static_path=os.path.join(os.path.dirname(__file__), "static"),
        debug=config.DEBUG)
    
    logger.info("Tornado应用创建完成")
    return application

# 同步管理Handler
class SyncManagementHandler(tornado.web.RequestHandler):
    """同步管理API处理器"""
    
    def set_default_headers(self):
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
    
    def initialize(self, config, task_sync_service):
        self.config = config
        self.task_sync_service = task_sync_service
        self.logger = logging.getLogger('SyncManagementHandler')
    
    def options(self):
        self.set_status(204)
        self.finish()
    
    async def post(self):
        """手动触发同步"""
        try:
            if not self.task_sync_service:
                self.write({"success": False, "message": "同步服务未启用"})
                return
            
            data = json.loads(self.request.body)
            sync_type = data.get('type', 'full')  # full 或 incremental
            
            self.logger.info(f"手动触发同步: {sync_type}")
            
            # 在后台执行同步
            result = await tornado.ioloop.IOLoop.current().run_in_executor(
                None,
                lambda: self.task_sync_service.sync_all_data() if sync_type == 'full'
                        else self.task_sync_service.sync_incremental()
            )
            
            self.write(result)
            
        except Exception as e:
            self.logger.error(f"同步失败: {str(e)}")
            self.write({"success": False, "message": str(e)})
    
    async def get(self):
        """获取同步状态"""
        try:
            if not self.task_sync_service:
                self.write({"success": False, "message": "同步服务未启用"})
                return
            
            status = await tornado.ioloop.IOLoop.current().run_in_executor(
                None,
                self.task_sync_service.check_sync_status
            )
            
            self.write(status)
            
        except Exception as e:
            self.logger.error(f"获取同步状态失败: {str(e)}")
            self.write({"success": False, "message": str(e)})

async def main():
    config = Config()
    app = make_app(config)

    # 监听端口
    app.listen(config.PORT)
    logger.info(f"服务器启动: 端口={config.PORT}, 调试模式={config.DEBUG}")
    logger.info(f"CORS配置: 允许来源 http://localhost:8888")

    # 初始化测试
    logger.info("系统初始化中...")
    try:
        # 启动时同步数据
        if getattr(config, 'ENABLE_DB_SYNC', False) and getattr(config, 'SYNC_ON_STARTUP', False):
            task_sync_service = app.settings.get('task_sync_service')
            if task_sync_service:
                logger.info("=" * 60)
                logger.info("启动时自动同步数据...")
                result = await tornado.ioloop.IOLoop.current().run_in_executor(
                    None,
                    task_sync_service.sync_all_data
                )
                if result.get('success'):
                    logger.info(f"✅ 启动同步完成: {result}")
                else:
                    logger.error(f"❌ 启动同步失败: {result}")
                logger.info("=" * 60)
        
        # 设置定时同步任务
        if getattr(config, 'ENABLE_DB_SYNC', False):
            task_sync_service = app.settings.get('task_sync_service')
            if task_sync_service:
                sync_interval_hours = getattr(config, 'SYNC_INTERVAL_HOURS', 1)
                sync_interval_ms = sync_interval_hours * 60 * 60 * 1000  # 转换为毫秒
                
                def periodic_sync():
                    logger.info(f"⏰ 定时同步任务触发（每{sync_interval_hours}小时）")
                    tornado.ioloop.IOLoop.current().run_in_executor(
                        None,
                        task_sync_service.sync_incremental
                    )
                
                periodic_callback = PeriodicCallback(periodic_sync, sync_interval_ms)
                periodic_callback.start()
                logger.info(f"✅ 定时同步任务已启动: 每{sync_interval_hours}小时执行一次")
        
        # 启动无人机数据服务
        logger.info("=" * 80)
        logger.info("启动无人机数据监控服务...")
        drone_service = get_drone_data_service()
        drone_service.start()
        logger.info("=" * 80)
        
        # 启动照片接收服务
        logger.info("=" * 80)
        logger.info("🚀 启动照片接收服务...")
        from services.photo_receiver_service import get_photo_receiver_service
        from services.task_context_manager import get_task_context_manager
        
        photo_receiver = get_photo_receiver_service()
        task_context_manager = get_task_context_manager()
        
        # 设置任务上下文管理器
        photo_receiver.set_task_context_manager(task_context_manager)
        logger.info("   ✓ 任务上下文管理器已设置")
        
        # 设置WebSocket广播回调
        from handlers.drone_data_handler import DroneDataWebSocketHandler
        photo_receiver.set_broadcast_callback(DroneDataWebSocketHandler.broadcast_photo_uploaded)
        logger.info("   ✓ WebSocket广播回调已设置")
        
        # 启动服务
        photo_receiver.start()
        logger.info("   ✓ 照片接收服务已启动")
        logger.info("   📸 照片将按图版(spotCode)分类保存到: uploaded_photos/{spotCode}/")
        logger.info("   🔗 目标主机需要上传照片到此服务的 /upload 接口")
        logger.info("=" * 80)
        
        logger.info("系统初始化完成")
    except Exception as e:
        logger.error(f"系统初始化失败: {str(e)}")

if __name__ == "__main__":
    # 确保临时目录存在
    config = Config()
    if not os.path.exists(config.TEMP_DIR):
        os.makedirs(config.TEMP_DIR)
        logger.info(f"创建临时目录: {config.TEMP_DIR}")

    tornado.ioloop.IOLoop.current().run_sync(main)
    tornado.ioloop.IOLoop.current().start()