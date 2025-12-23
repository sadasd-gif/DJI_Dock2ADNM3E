import os
import json
import tornado.web
import logging
import uuid
# 修改导入语句，使用 shp_processor 中的 KMZGeneratorService
# 不需要修改导入语句，因为我们已经在 app.py 中修改了 kmz_service 的初始化
from services.kmz_generator import KMZGeneratorService

logger = logging.getLogger('WaylinePreviewHandler')

class WaylinePreviewHandler(tornado.web.RequestHandler):
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header('Access-Control-Allow-Origin', '*')  # 允许所有来源
        self.set_header('Access-Control-Allow-Credentials', 'true')
        self.set_header('Access-Control-Allow-Headers', 'x-requested-with, content-type')
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def initialize(self, kmz_service, config):
        """初始化Handler，注入服务和配置"""
        self.kmz_service = kmz_service
        self.config = config
        self.logger = logger
        self.route_map_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp", "route_map.json")
        # 清除任何可能存在的缓存
        if hasattr(self, 'waypoint_cache'):
            delattr(self, 'waypoint_cache')

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    def get_route_mapping(self, route_id):
        """从映射文件中获取航线ID对应的KMZ文件名"""
        try:
            self.logger.info(f"开始查找航线ID: {route_id} 的映射")
            
            if os.path.exists(self.route_map_file):
                self.logger.info(f"映射文件存在: {self.route_map_file}")
                
                with open(self.route_map_file, 'r', encoding='utf-8') as f:
                    route_map = json.load(f)
                    self.logger.info(f"成功加载映射文件")
                
                # 查找ID对应的name
                if route_id in route_map:
                    wayline_name = route_map[route_id]
                    self.logger.info(f"找到航线名称: ID {route_id} -> 名称 {wayline_name}")
                    
                    # 构建KMZ文件路径
                    temp_dir = self.config.TEMP_DIR
                    
                    # 直接拼接文件名
                    if not wayline_name.endswith('.kmz'):
                        kmz_filename = f"{wayline_name}.kmz"
                    else:
                        kmz_filename = wayline_name
                    
                    kmz_path = os.path.join(temp_dir, kmz_filename)
                    
                    # 检查文件是否存在
                    if os.path.exists(kmz_path):
                        self.logger.info(f"找到KMZ文件: {kmz_path}")
                        return kmz_path
                    else:
                        self.logger.warning(f"KMZ文件不存在: {kmz_path}，尝试查找匹配的文件")
                        
                        # 尝试查找包含航线名称的文件
                        for filename in os.listdir(temp_dir):
                            if filename.endswith('.kmz') and wayline_name in filename:
                                matched_path = os.path.join(temp_dir, filename)
                                self.logger.info(f"找到匹配的KMZ文件: {matched_path}")
                                return matched_path
                        
                        self.logger.warning(f"没有找到包含名称 {wayline_name} 的KMZ文件")
                else:
                    self.logger.warning(f"在映射表中没有找到ID: {route_id} 的映射")
            else:
                self.logger.warning(f"映射文件不存在: {self.route_map_file}")
            
            # 如果没找到映射或文件不存在，返回原始ID作为文件名
            self.logger.info(f"使用原始ID作为文件名: {route_id}")
            return route_id
        except Exception as e:
            self.logger.error(f"读取航线映射失败: {str(e)}", exc_info=True)
            return route_id

    async def get(self):
        """处理GET请求，解析KMZ文件并返回航点坐标"""
        # 为每个请求生成唯一的请求ID，便于日志跟踪
        request_id = str(uuid.uuid4())[:8]
        
        try:
            # 从查询参数中获取KMZ文件名
            route_id = self.get_argument('filename', None)
            if not route_id:
                self.set_status(400)
                self.write({
                    'success': False,
                    'status': 'error',
                    'message': '缺少必要参数: filename',
                    'request_id': request_id
                })
                return

            self.logger.info('[%s] 接收到航线预览请求: route_id=%s', request_id, route_id)
            
            # 使用映射表查找对应的KMZ文件名
            kmz_filename = self.get_route_mapping(route_id)
            self.logger.info('[%s] 映射后的KMZ文件名: %s', request_id, kmz_filename)

            # 解析KMZ文件中的航点坐标
            try:
                self.logger.info('[%s] 开始解析KMZ文件: %s', request_id, kmz_filename)
                
                # 始终重新解析KMZ文件，不使用缓存
                waypoints = self.kmz_service.parse_kmz_coordinates(kmz_filename)
                self.logger.info('[%s] 成功解析航线坐标，共 %d 个航点', request_id, len(waypoints))
                
                # 记录坐标范围信息，帮助调试
                if waypoints and len(waypoints) > 0:
                    # 找出最小和最大的经纬度
                    min_lon = min(wp['longitude'] for wp in waypoints)
                    max_lon = max(wp['longitude'] for wp in waypoints)
                    min_lat = min(wp['latitude'] for wp in waypoints)
                    max_lat = max(wp['latitude'] for wp in waypoints)
                    
                    self.logger.info('[%s] 航线边界范围: 经度(%.6f 到 %.6f), 纬度(%.6f 到 %.6f)', 
                                    request_id, min_lon, max_lon, min_lat, max_lat)
                    
                    # 记录第一个和最后一个航点
                    self.logger.info('[%s] 第一个航点: 经度=%.6f, 纬度=%.6f', 
                                    request_id, waypoints[0]['longitude'], waypoints[0]['latitude'])
                    self.logger.info('[%s] 最后一个航点: 经度=%.6f, 纬度=%.6f', 
                                    request_id, waypoints[-1]['longitude'], waypoints[-1]['latitude'])
                    
                    # 记录部分航点信息用于调试
                    sample_points = waypoints[:3] if len(waypoints) > 3 else waypoints
                    self.logger.info('[%s] 航点样本: %s', request_id, json.dumps(sample_points))

                # 返回航点坐标
                self.write({
                    'success': True,
                    'status': 'success',
                    'message': '成功解析 %d 个航点' % len(waypoints),
                    'waypoints': waypoints,
                    'coordinates': waypoints,  # 兼容旧版前端
                    'request_id': request_id   # 添加请求ID便于前端调试
                })
            except FileNotFoundError as e:
                self.logger.error('[%s] 找不到KMZ文件: %s', request_id, str(e))
                self.set_status(404)
                self.write({
                    'success': False,
                    'status': 'error',
                    'message': str(e),
                    'request_id': request_id
                })
            except Exception as e:
                self.logger.error('[%s] 解析KMZ文件坐标失败: %s', request_id, str(e), exc_info=True)
                self.set_status(500)
                self.write({
                    'success': False,
                    'status': 'error',
                    'message': '解析航线坐标失败: %s' % str(e),
                    'request_id': request_id
                })
        except Exception as e:
            self.logger.error('[%s] 处理航线预览请求失败: %s', request_id, str(e), exc_info=True)
            self.set_status(500)
            self.write({
                'success': False,
                'status': 'error',
                'message': '服务器内部错误: %s' % str(e),
                'request_id': request_id
            })
