import json
import logging
import tornado.web
from tornado.ioloop import IOLoop
from .waypoint_service import WaypointService
import os
import tempfile
import qrcode
import uuid
from datetime import datetime
import shutil
from services.shp_processor.kmz_generator import KMZGeneratorService

logger = logging.getLogger('WaypointHandler')

class WaypointHandler(tornado.web.RequestHandler):
    """处理航点提取相关的请求"""
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type, authorization, accept")
        self.set_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS, PUT, DELETE')
    
    def initialize(self, config):
        """初始化处理器，注入配置"""
        self.config = config
        self.logger = logger
        self.waypoint_service = WaypointService(config)
        
        # 设置KMZ和QR码输出目录
        self.app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        # 修改：图板任务生成的KMZ文件保存到temp目录，与现有航线预览系统保持一致
        self.kmz_output_dir = os.path.join(self.app_root, 'temp')
        
        # QR码仍保存到static目录以便前端访问
        self.static_results_dir = os.path.join(self.app_root, 'static', 'results')
        self.qr_output_dir = os.path.join(self.static_results_dir, 'qr_codes')
        
        # 确保目录存在
        for directory in [self.static_results_dir, self.kmz_output_dir, self.qr_output_dir]:
            os.makedirs(directory, exist_ok=True)
    
    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
    
    async def post(self):
        """处理POST请求"""
        # 根据请求路径分派到对应的处理函数
        path = self.request.path
        
        if path.endswith('/extract'):
            await self.handle_extract()
        elif path.endswith('/calculate_mbr'):
            await self.handle_calculate_mbr()
        elif path.endswith('/generate_route'):
            await self.handle_generate_route()
        elif path.endswith('/generate_batch_route'):
            await self.handle_generate_batch_route()
        elif path.endswith('/regenerate_routes'):
            await self.handle_regenerate_routes()
        else:
            self.set_status(404)
            self.write({
                "success": False,
                "message": "未知的API端点"
            })
    
    async def handle_extract(self):
        """处理航点提取请求"""
        try:
            self.logger.info("接收到航点提取请求")
            
            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": str(e)
                })
                return
            
            # 获取必要参数
            tbbsm = data.get('tbbsm', '')
            xzqdm = data.get('xzqdm', '')
            task_id = data.get('taskId', '')  # 可选参数，仅用于记录日志
            spot_code = data.get('spotCode', '')  # 可选参数，仅用于记录日志
            
            if not tbbsm or not xzqdm:
                self.logger.warning("缺少必要参数: tbbsm或xzqdm")
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": "缺少必要参数: tbbsm和xzqdm是必需的"
                })
                return
            
            self.logger.info(f"提取航点: tbbsm={tbbsm}, xzqdm={xzqdm}, taskId={task_id}, spotCode={spot_code}")
            
            # 调用服务提取航点
            try:
                # 在IOLoop中执行请求，避免阻塞
                result = await IOLoop.current().run_in_executor(
                    None, lambda: self.waypoint_service.extract_waypoints(tbbsm, xzqdm)
                )
                
                # 检查是否有错误信息
                if not result.get('success', False):
                    self.logger.warning(f"提取航点失败: {result.get('message', '未知错误')}")
                    
                    # 检查是否是授权错误
                    if "授权令牌已过期" in result.get('message', ''):
                        self.logger.error("授权令牌已过期，需要更新token")
                        self.set_status(401)  # 使用401状态码通知前端
                        self.write({
                            "success": False,
                            "message": "授权令牌已过期，请联系管理员更新token",
                            "error_code": "TOKEN_EXPIRED",
                            "data": None
                        })
                        return
                
                # 如果API调用失败，返回详细错误信息，不使用模拟数据
                if not result.get('success', False) or not result.get('data'):
                    self.logger.warning(f"API调用失败，详细错误: {result}")
                    self.set_status(400)
                    self.write({
                        "success": False,
                        "message": f"获取图斑边界失败: {result.get('message', '未知错误')}",
                        "data": None,
                        "debug_info": {
                            "tbbsm": tbbsm,
                            "xzqdm": xzqdm,
                            "api_response": result
                        }
                    })
                    return
                
                self.logger.info(f"成功获取航点数据")
                
                # 返回处理后的结果
                self.write(result)
            except Exception as e:
                self.logger.error(f"提取航点失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"提取航点失败: {str(e)}"
                })
                
        except Exception as e:
            self.logger.error(f"处理航点提取请求时发生错误: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"服务器内部错误: {str(e)}"
            })
            
    async def handle_calculate_mbr(self):
        """处理计算最小外包矩形请求"""
        try:
            self.logger.info("接收到计算最小外包矩形请求")
            
            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": str(e)
                })
                return
                
            # 获取rings数据
            rings_data = data.get('rings', '')
            
            if not rings_data:
                self.logger.warning("缺少必要参数: rings")
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": "缺少必要参数: rings是必需的"
                })
                return
            
            self.logger.info("开始计算最小外包矩形")
            
            try:
                # 计算最小外包矩形
                mbr_result = self.waypoint_service.calculate_minimum_bounding_rectangle(rings_data)
                
                self.logger.info(f"成功计算最小外包矩形: {mbr_result}")
                
                # 返回结果
                self.write({
                    "success": True,
                    "message": "成功计算最小外包矩形",
                    "data": mbr_result
                })
            except Exception as e:
                self.logger.error(f"计算最小外包矩形失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"计算最小外包矩形失败: {str(e)}"
                })
                
        except Exception as e:
            self.logger.error(f"处理计算最小外包矩形请求时发生错误: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"服务器内部错误: {str(e)}"
            })

    async def handle_generate_route(self):
        """处理根据最小外包矩形生成航线的请求"""
        try:
            self.logger.info("接收到生成航线请求")
            
            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": str(e)
                })
                return
            
            # 获取必要参数
            mbr_data = data.get('mbr', {})
            rings_data = data.get('rings')  # 获取真实图斑边界数据
            route_name = data.get('route_name', '图斑航线')
            
            if not mbr_data:
                self.logger.warning("缺少必要参数: mbr")
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": "缺少必要参数: mbr是必需的"
                })
                return
            
            self.logger.info(f"开始生成航线，MBR数据: {mbr_data}")
            if rings_data:
                self.logger.info(f"包含图斑边界数据，长度: {len(rings_data)}")
            
            try:
                # 创建一个运行ID
                run_id = f"mbr{datetime.now().strftime('%Y%m%d%H%M%S')}"
                
                # 创建KMZ生成服务
                kmz_service = KMZGeneratorService(output_dir=self.kmz_output_dir)
                
                # 优先使用图斑边界数据生成航线，如果没有则使用MBR
                if rings_data:
                    result = await IOLoop.current().run_in_executor(
                        None, lambda: self.generate_route_from_rings(rings_data, mbr_data, kmz_service, run_id, route_name)
                    )
                else:
                    result = await IOLoop.current().run_in_executor(
                        None, lambda: self.generate_route_from_mbr(mbr_data, kmz_service, run_id, route_name)
                    )
                
                self.logger.info(f"航线生成结果: {result}")
                
                # 返回结果
                self.write(result)
            except Exception as e:
                self.logger.error(f"生成航线失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"生成航线失败: {str(e)}"
                })
                
        except Exception as e:
            self.logger.error(f"处理生成航线请求时发生错误: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"服务器内部错误: {str(e)}"
            })
    
    def generate_route_from_rings(self, rings_data, mbr_data, kmz_service, run_id, route_name):
        """
        根据真实图斑边界生成航线（参考SHP处理器的逻辑）
        
        Args:
            rings_data: 图斑边界数据（JSON字符串）
            mbr_data: 最小外包矩形数据（用于fallback）
            kmz_service: KMZ生成服务实例
            run_id: 运行ID
            route_name: 航线名称
            
        Returns:
            dict: 包含生成结果的字典
        """
        try:
            import json
            
            # 解析rings数据
            try:
                if isinstance(rings_data, str):
                    parsed_rings = json.loads(rings_data)
                else:
                    parsed_rings = rings_data
                    
                if not parsed_rings.get('rings') or not parsed_rings['rings']:
                    raise ValueError("rings数据格式无效")
                
            except Exception as e:
                self.logger.error(f"解析rings数据失败: {e}")
                return self.generate_route_from_mbr(mbr_data, kmz_service, run_id, route_name)
            
            # --- 对标SHP处理器：逐个处理每个ring（模拟每个MBR）---
            # 1. 首先收集所有图斑中心点，用于最短路径规划
            ring_centers = []
            ring_data = []  # 存储ring的详细信息，用于后续处理
            
            # 获取无人机成像参数（完全对标shp_processor的逻辑）
            params_0 = {
                'flight_height': 135,  # 飞行高度135米
                'image_width_px': 5280,  # 图像宽度5280像素
                'image_height_px': 3956,  # 图像高度3956像素
                'focal_length_equiv': 24,  # 等效焦距24mm
                'sensor_type': '4/3'  # 4/3英寸传感器
            }
            
            # 导入calculate_ground_coverage函数
            try:
                from services.shp_processor.calculate_ground_coverage import calculate_ground_coverage
                result_0 = calculate_ground_coverage(**params_0)
                imaging_width = result_0['ground_width_m']
                imaging_height = result_0['ground_height_m']
            except ImportError:
                # 如果导入失败，使用估算值
                imaging_width = 194.71  # 参考shp_processor日志中的值
                imaging_height = 146.32
            
            self.logger.info(f"无人机成像宽度: {imaging_width:.2f}米")
            self.logger.info(f"无人机成像高度: {imaging_height:.2f}米")

            # 2. 第一遍循环：收集所有图斑的中心点和基本信息
            for ring_index, ring in enumerate(parsed_rings['rings']):
                if not ring or len(ring) == 0:
                    continue
                    
                self.logger.info(f"\n==== 收集图斑 {ring_index + 1} 信息 ====")
            
                # --- 生成MBR：计算当前ring的最小外包矩形 ---
                ring_lngs = [coord[0] for coord in ring]
                ring_lats = [coord[1] for coord in ring]
                
                minx, maxx = min(ring_lngs), max(ring_lngs)
                miny, maxy = min(ring_lats), max(ring_lats)
                
                # 计算图斑中心点
                center_lng = (minx + maxx) / 2
                center_lat = (miny + maxy) / 2
                ring_center = (center_lng, center_lat)
                
                # 计算图斑的实际尺寸（使用SHP处理器的计算方法）
                mbr_width_m = (maxx - minx) * 111000  # 宽度（米）
                mbr_height_m = (maxy - miny) * 111000  # 高度（米）
            
                # --- 计算width参数和对角线距离 ---
                # 计算MBR四个角点的最大距离
                corners = [
                    (minx, miny),  # 左下角
                    (minx, maxy),  # 左上角
                    (maxx, miny),  # 右下角
                    (maxx, maxy)   # 右上角
                ]
                
                max_distance = 0
                for i in range(len(corners)):
                    for j in range(i+1, len(corners)):
                        lng1_corner, lat1_corner = corners[i]
                        lng2_corner, lat2_corner = corners[j]
                        dist = kmz_service.get_distance(lng1_corner, lat1_corner, lng2_corner, lat2_corner)
                        max_distance = max(max_distance, dist)
                
                # 对标SHP处理器：width参数 = 对角线距离的一半
                width_param = max_distance / 2
                
                # 计算扫描线的起点和终点 - 这是关键的逻辑，对标shp_processor
                # 参考process_shp_enhanced.py第565-577行：添加轻微偏差避免除零错误
                if mbr_width_m >= mbr_height_m:
                    # 水平扫描 - 图斑宽度大于等于高度
                    lng1 = minx
                    lat1 = (miny + maxy) / 2  # 中线
                    lng2 = maxx
                    lat2 = lat1 + 0.0001  # 添加轻微的纬度差异避免除零
                    scan_direction = "水平"
                else:
                    # 垂直扫描 - 图斑高度大于宽度
                    lng1 = (minx + maxx) / 2  # 中线
                    lat1 = miny
                    lng2 = lng1 + 0.0001  # 添加轻微的经度差异避免除零
                    lat2 = maxy
                    scan_direction = "垂直"
                
                # 计算扫描线长度
                shp_width = kmz_service.get_distance(lng1, lat1, lng2, lat2)
                
                # 保存ring的详细信息，用于后续按顺序处理
                ring_info = {
                    'index': ring_index,
                    'center': ring_center,
                    'minx': minx, 'maxx': maxx, 'miny': miny, 'maxy': maxy,
                    'mbr_width_m': mbr_width_m, 'mbr_height_m': mbr_height_m,
                    'width_param': width_param, 'shp_width': shp_width,
                    'lng1': lng1, 'lat1': lat1, 'lng2': lng2, 'lat2': lat2,
                    'scan_direction': scan_direction
                }
                
                ring_centers.append(ring_center)
                ring_data.append(ring_info)
                
                self.logger.info(f"图斑中心点: [{center_lng:.6f}, {center_lat:.6f}]")
                self.logger.info(f"图斑尺寸: {mbr_width_m:.2f}m x {mbr_height_m:.2f}m")
            
            if not ring_data:
                return {
                    "success": False,
                    "message": "未找到有效的图斑数据"
                }
            
            # 3. 计算区域中心点（所有图斑中心点的几何中心）
            if len(ring_centers) > 1:
                # 计算几何中心
                total_lng = sum(center[0] for center in ring_centers)
                total_lat = sum(center[1] for center in ring_centers)
                area_center = (total_lng / len(ring_centers), total_lat / len(ring_centers))
            else:
                # 只有一个图斑时，区域中心就是图斑中心
                area_center = ring_centers[0]
            
            self.logger.info(f"\n==== 区域中心点: [{area_center[0]:.6f}, {area_center[1]:.6f}] ====")
            
            # 4. 实现最短路径算法（完全对标shp_processor的find_shortest_path）
            # 这是旅行商问题(TSP)的启发式解法
            points_to_visit = [area_center] + ring_centers
            ordered_points = self._find_shortest_path(points_to_visit, kmz_service)
            
            # 创建从点坐标到ring_info的映射
            center_to_ring_map = {}
            for ring_info in ring_data:
                center = ring_info['center']
                center_key = f"{center[0]:.6f},{center[1]:.6f}"
                center_to_ring_map[center_key] = ring_info
            
            # 按最短路径顺序重排ring_data（跳过第一个点，因为它是区域中心）
            ordered_ring_data = []
            for point in ordered_points[1:]:  # 跳过第一个区域中心点
                point_key = f"{point[0]:.6f},{point[1]:.6f}"
                if point_key in center_to_ring_map:
                    ordered_ring_data.append(center_to_ring_map[point_key])
            
            self.logger.info(f"\n==== 最短路径算法计算的图斑访问顺序 ====")
            for i, ring_info in enumerate(ordered_ring_data):
                center = ring_info['center']
                distance = kmz_service.get_distance(area_center[0], area_center[1], center[0], center[1])
                self.logger.info(f"第{i+1}个访问: 图斑{ring_info['index']+1} 中心[{center[0]:.6f}, {center[1]:.6f}] (距离区域中心 {distance:.2f}米)")
            
            # 5. 按排序后的顺序生成航线
            all_waypoints = []
            
            # 首先添加区域中心点作为起始导航点
            all_waypoints.append(f"{area_center[0]},{area_center[1]}")
            self.logger.info(f"\n==== 添加区域中心导航点: [{area_center[0]:.6f}, {area_center[1]:.6f}] ====")
            
            for ring_info in ordered_ring_data:
                ring_index = ring_info['index']
                center = ring_info['center']
                
                self.logger.info(f"\n==== 开始处理图斑 {ring_index + 1} (按访问顺序) ====")
                
                # 添加图斑中心点作为导航点
                all_waypoints.append(f"{center[0]},{center[1]}")
                self.logger.info(f"添加图斑中心导航点: [{center[0]:.6f}, {center[1]:.6f}]")
                
                # 判断图斑大小并生成扫描航线
                mbr_width_m = ring_info['mbr_width_m']
                mbr_height_m = ring_info['mbr_height_m']
                
                self.logger.info(f"起点坐标: [{ring_info['lng1']}, {ring_info['lat1']}]")
                self.logger.info(f"终点坐标: [{ring_info['lng2']}, {ring_info['lat2']}]")
                self.logger.info(f"扫描方向: {ring_info['scan_direction']}")
                self.logger.info(f"图斑宽度(扫描线长度): {ring_info['shp_width']:.2f}米")
                self.logger.info(f"指定的width参数: {ring_info['width_param']:.2f}米")
            
                # 【关键】判断图斑大小，决定使用单点航线还是多点航线 - 完全对标shp_processor
                # 对标process_shp_enhanced.py第740行：图斑的宽度和高度都要小于等于成像范围
                if mbr_width_m <= imaging_width and mbr_height_m <= imaging_height:
                    self.logger.info(f"【小图斑处理】图斑尺寸较小，中心点已添加，无需额外扫描航线")
                    self.logger.info(f"判断依据: 图斑尺寸({mbr_width_m:.2f}m x {mbr_height_m:.2f}m) <= 成像范围({imaging_width:.2f}m x {imaging_height:.2f}m)")
                else:
                    self.logger.info(f"【大图斑处理】图斑尺寸较大，生成多点扫描航线")
                    self.logger.info(f"判断依据: 图斑尺寸({mbr_width_m:.2f}m x {mbr_height_m:.2f}m) > 成像范围({imaging_width:.2f}m x {imaging_height:.2f}m)")
                    
                    # 使用kmz_service的coordinate_processing方法生成多点航线
                    ring_waypoints = kmz_service.coordinate_processing(
                        ring_info['lng1'], ring_info['lat1'], ring_info['lng2'], ring_info['lat2'], 
                        width=ring_info['width_param']
                    )
                    
                    if ring_waypoints:
                        all_waypoints.extend(ring_waypoints)
                        self.logger.info(f"为当前图斑生成了 {len(ring_waypoints)} 个扫描航点")
                    else:
                        self.logger.warning(f"当前图斑未能生成扫描航点")
            
            if not all_waypoints:
                return {
                    "success": False,
                    "message": "未能生成有效航点"
                }
            
            self.logger.info(f"基于所有图斑边界生成了 {len(all_waypoints)} 个航点")
            
            # 后续处理与原方法相同
            return self._finalize_route_generation(all_waypoints, kmz_service, run_id, route_name)
            
        except Exception as e:
            self.logger.error(f"基于rings生成航线失败: {str(e)}", exc_info=True)
            # fallback到MBR方法
            return self.generate_route_from_mbr(mbr_data, kmz_service, run_id, route_name)
    
    def _finalize_route_generation(self, waypoints, kmz_service, run_id, route_name):
        """
        完成航线生成的后续处理（生成文件、上传等）
        
        Args:
            waypoints: 航点列表
            kmz_service: KMZ生成服务实例
            run_id: 运行ID
            route_name: 航线名称
            
        Returns:
            dict: 包含生成结果的字典
        """
        try:
            # 生成KML和WPML内容
            kml_content = kmz_service.generate_kml(waypoints, route_name)
            wpml_content = kmz_service.generate_wpml(waypoints)
            
            # 生成KMZ文件名
            kmz_filename = f"{run_id}wayline.kmz"
            
            # 保存并压缩文件
            kmz_path = kmz_service.save_and_zip_files(kml_content, wpml_content, kmz_filename)
            
            # KMZ文件URL路径
            kmz_url = f"/temp/{kmz_filename}"
            
            # 将KMZ文件上传到司空2平台
            uploaded_kmz_files = []
            try:
                # 获取DJI工作流服务实例
                app = self.application
                if hasattr(app, 'workflow_service'):
                    workflow_service = app.workflow_service
                else:
                    from services.dji_workflow_service import DJIWorkflowService
                    workflow_service = DJIWorkflowService(self.config)
                
                # 设置航线名称
                wayline_name = f"{run_id}wayline"
                
                # 上传KMZ文件到司空2平台
                self.logger.info(f"开始将KMZ文件上传到司空2平台: {kmz_filename}")
                upload_result = workflow_service.upload_kmz_workflow(kmz_path, wayline_name)
                
                if upload_result.get('success'):
                    self.logger.info(f"KMZ文件成功上传到司空2平台")
                    uploaded_kmz_files.append({
                        'id': upload_result.get('project_uuid', ''),
                        'wayline_id': upload_result.get('object_key', ''),
                        'name': upload_result.get('wayline_name', ''),
                        'local_file': kmz_filename
                    })
                else:
                    self.logger.error(f"KMZ文件上传到司空2平台失败: {upload_result.get('error', '未知错误')}")
            except Exception as e:
                self.logger.error(f"上传KMZ文件到司空2平台时出错: {str(e)}", exc_info=True)
            
            # 生成导航二维码（使用区域中心点，即第一个航点）
            if waypoints and len(waypoints) >= 1:
                # 解析第一个航点的坐标字符串 "经度,纬度"（这是区域中心点）
                first_coords = waypoints[0].split(',')
                area_center_point = [float(first_coords[0]), float(first_coords[1])]
                
                # 使用区域中心点作为导航目的地
                qr_codes = self.generate_navigation_qr(area_center_point, area_center_point, run_id)
                self.logger.info(f"导航二维码目的地设置为区域中心点: [{area_center_point[0]:.6f}, {area_center_point[1]:.6f}]")
            else:
                qr_codes = []
            
            # 构建返回结果
            return {
                "success": True,
                "message": f"成功生成航线，包含 {len(waypoints)} 个航点",
                "data": {
                    "route_name": route_name,
                    "waypoint_count": len(waypoints),
                    "kmz_file": {
                        "filename": kmz_filename,
                        "url": kmz_url,
                        "local_path": kmz_path
                    },
                    "uploaded_kmz_files": uploaded_kmz_files,
                    "qr_codes": qr_codes
                }
            }
            
        except Exception as e:
            self.logger.error(f"完成航线生成处理失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": f"航线生成后处理失败: {str(e)}"
            }

    def generate_route_from_mbr(self, mbr_data, kmz_service, run_id, route_name):
        """
        根据最小外包矩形生成航线
        
        Args:
            mbr_data: 最小外包矩形数据
            kmz_service: KMZ生成服务实例
            run_id: 运行ID
            route_name: 航线名称
            
        Returns:
            dict: 包含生成结果的字典
        """
        try:
            # 提取MBR坐标
            min_lng = mbr_data.get('minLng')
            max_lng = mbr_data.get('maxLng')
            min_lat = mbr_data.get('minLat')
            max_lat = mbr_data.get('maxLat')
            
            if not all([min_lng, max_lng, min_lat, max_lat]):
                return {
                    "success": False,
                    "message": "无效的MBR数据，缺少边界坐标"
                }
            
            # 计算MBR对角线长度（以便确定弓形航线的宽度）
            width = ((max_lng - min_lng) + (max_lat - min_lat)) * 50000  # 转换为大约米数
            width = max(80, width)  # 确保宽度至少为80米
            
            self.logger.info(f"使用宽度: {width}米")
            
            # 使用对角线作为弓形航线的基准线
            top_left = [min_lng, max_lat]
            bottom_right = [max_lng, min_lat]
            
            # 使用KMZ服务生成航点
            waypoints = kmz_service.coordinate_processing(
                top_left[0], top_left[1], bottom_right[0], bottom_right[1], width=width/2
            )
            
            if not waypoints:
                return {
                    "success": False,
                    "message": "未能生成有效航点"
                }
            
            self.logger.info(f"基于MBR生成了 {len(waypoints)} 个航点")
            
            # 使用统一的后续处理方法
            return self._finalize_route_generation(waypoints, kmz_service, run_id, route_name)
            
        except Exception as e:
            self.logger.error(f"基于MBR生成航线失败: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": f"航线生成失败: {str(e)}"
            }
            
    def _finalize_route_generation_old_code(self, waypoints, kmz_service, run_id, route_name):
        """原来的处理代码，保留作为参考"""
        try:
            # 生成KML和WPML内容
            kml_content = kmz_service.generate_kml(waypoints, route_name)
            wpml_content = kmz_service.generate_wpml(waypoints)
            
            # 生成KMZ文件名 - 修改为与现有系统一致的命名规范
            # 去掉特殊字符，使用类似现有shp模块的命名：shp{timestamp}grid{n}wayline.kmz
            # 图板任务使用：mbr{timestamp}wayline.kmz
            kmz_filename = f"{run_id}wayline.kmz"
            
            # 保存并压缩文件
            kmz_path = kmz_service.save_and_zip_files(kml_content, wpml_content, kmz_filename)
            
            # 修改：KMZ文件现在保存在temp目录，更新URL路径
            kmz_url = f"/temp/{kmz_filename}"
            
            # 将KMZ文件上传到司空2平台
            uploaded_kmz_files = []  # 保存上传成功的文件信息
            try:
                # 获取DJI工作流服务实例
                app = self.application
                if hasattr(app, 'workflow_service'):
                    workflow_service = app.workflow_service
                else:
                    # 如果应用实例中没有，创建一个新的
                    from services.dji_workflow_service import DJIWorkflowService
                    workflow_service = DJIWorkflowService(self.config)
                
                # 设置航线名称 - 修改为不含特殊字符的命名，与文件名保持一致
                wayline_name = f"{run_id}wayline"
                
                # 上传KMZ文件到司空2平台
                self.logger.info(f"开始将KMZ文件上传到司空2平台: {kmz_filename}")
                upload_result = workflow_service.upload_kmz_workflow(kmz_path, wayline_name)
                
                if upload_result.get('success'):
                    self.logger.info(f"KMZ文件成功上传到司空2平台")
                    # 记录上传信息
                    uploaded_kmz_files.append({
                        'id': upload_result.get('project_uuid', ''),
                        'wayline_id': upload_result.get('object_key', ''),
                        'name': upload_result.get('wayline_name', ''),
                        'local_file': kmz_filename
                    })
                else:
                    self.logger.error(f"KMZ文件上传到司空2平台失败: {upload_result.get('error', '未知错误')}")
            except Exception as e:
                self.logger.error(f"上传KMZ文件到司空2平台时出错: {str(e)}", exc_info=True)
            
            # 生成导航二维码
            qr_data = self.generate_navigation_qr(top_left, bottom_right, run_id)
            
            # 构建返回结果
            result = {
                "success": True,
                "message": "成功生成航线",
                "data": {
                    "run_id": run_id,
                    "kmz_file": {
                        "name": kmz_filename,
                        "url": kmz_url
                    },
                    "qr_codes": qr_data
                }
            }
            
            # 添加上传信息
            if uploaded_kmz_files:
                result["data"]["uploaded_kmz_files"] = uploaded_kmz_files
            
            return result
            
        except Exception as e:
            self.logger.error(f"生成航线时发生错误: {str(e)}", exc_info=True)
            return {
                "success": False,
                "message": f"生成航线失败: {str(e)}"
            }
    
    def generate_navigation_qr(self, point1, point2, run_id):
        """
        为图版中心点生成单个导航二维码
        
        Args:
            point1: 第一个点坐标 [经度, 纬度] (左上角)
            point2: 第二个点坐标 [经度, 纬度] (右下角)
            run_id: 运行ID
            
        Returns:
            list: 包含单个二维码信息的字典列表
        """
        qr_data = []
        
        try:
            # 计算图版中心点坐标
            center_lng = (point1[0] + point2[0]) / 2
            center_lat = (point1[1] + point2[1]) / 2
            
            self.logger.info(f"区域中心点坐标: 经度 {center_lng}, 纬度 {center_lat}")
            
            # 将WGS84坐标转换为GCJ-02坐标（高德地图使用）
            lon_gcj, lat_gcj = self.wgs84_to_gcj02(center_lng, center_lat)
            
            # 生成导航链接
            point_name = "区域中心"
            web_uri = f"https://uri.amap.com/marker?position={lon_gcj},{lat_gcj}&name={point_name}&src=航线规划&coordinate=gaode"
            
            # 生成二维码文件名
            qr_filename = f"{run_id}_nav_qr.png"
            qr_path = os.path.join(self.qr_output_dir, qr_filename)
            
            # 使用qrcode库生成二维码
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(web_uri)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(qr_path)
            
            # 构建二维码数据（只返回一个）
            qr_data.append({
                "id": "1",
                "image": f"/static/results/qr_codes/{qr_filename}",
                "navLink": web_uri,
                "description": "区域中心导航二维码"
            })
            
            self.logger.info(f"成功生成区域中心导航二维码: {qr_filename}")
            
        except Exception as e:
            self.logger.error(f"生成导航二维码时发生错误: {str(e)}", exc_info=True)
        
        return qr_data
    
    def wgs84_to_gcj02(self, lng, lat):
        """
        WGS-84坐标转换为GCJ-02坐标（高德地图使用）
        
        Args:
            lng: WGS-84经度
            lat: WGS-84纬度
            
        Returns:
            tuple: (GCJ-02经度, GCJ-02纬度)
        """
        import math
        
        # 定义椭球体参数
        x_pi = 3.14159265358979324 * 3000.0 / 180.0
        pi = 3.1415926535897932384626  # π
        a = 6378245.0  # 克拉索夫斯基椭球体长半轴
        ee = 0.00669342162296594323  # 扁率
        
        def _transform_lat(lng, lat):
            ret = -100.0 + 2.0 * lng + 3.0 * lat + 0.2 * lat * lat + \
                  0.1 * lng * lat + 0.2 * math.sqrt(abs(lng))
            ret += (20.0 * math.sin(6.0 * lng * pi) + 20.0 *
                    math.sin(2.0 * lng * pi)) * 2.0 / 3.0
            ret += (20.0 * math.sin(lat * pi) + 40.0 *
                    math.sin(lat / 3.0 * pi)) * 2.0 / 3.0
            ret += (160.0 * math.sin(lat / 12.0 * pi) + 320 *
                    math.sin(lat * pi / 30.0)) * 2.0 / 3.0
            return ret
        
        def _transform_lng(lng, lat):
            ret = 300.0 + lng + 2.0 * lat + 0.1 * lng * lng + \
                  0.1 * lng * lat + 0.1 * math.sqrt(abs(lng))
            ret += (20.0 * math.sin(6.0 * lng * pi) + 20.0 *
                    math.sin(2.0 * lng * pi)) * 2.0 / 3.0
            ret += (20.0 * math.sin(lng * pi) + 40.0 *
                    math.sin(lng / 3.0 * pi)) * 2.0 / 3.0
            ret += (150.0 * math.sin(lng / 12.0 * pi) + 300.0 *
                    math.sin(lng / 30.0 * pi)) * 2.0 / 3.0
            return ret
        
        # 坐标转换
        dlat = _transform_lat(lng - 105.0, lat - 35.0)
        dlng = _transform_lng(lng - 105.0, lat - 35.0)
        radlat = lat / 180.0 * pi
        magic = math.sin(radlat)
        magic = 1 - ee * magic * magic
        sqrtmagic = math.sqrt(magic)
        dlat = (dlat * 180.0) / ((a * (1 - ee)) / (magic * sqrtmagic) * pi)
        dlng = (dlng * 180.0) / (a / sqrtmagic * math.cos(radlat) * pi)
        mglat = lat + dlat
        mglng = lng + dlng
        return mglng, mglat
    
    def _find_shortest_path(self, points_to_visit, kmz_service):
        """
        使用最近邻算法寻找访问一系列点的最短路径，并固定第一个点为起点。
        这是一种经典的旅行商问题(TSP)的启发式解法。
        完全对标shp_processor/process_shp_enhanced.py的find_shortest_path函数
        
        Args:
            points_to_visit: 待访问的点列表 [(lng, lat), ...]
            kmz_service: KMZ服务实例，用于计算距离
            
        Returns:
            list: 按最短路径排序的点列表
        """
        if len(points_to_visit) <= 1:
            return points_to_visit
        
        self.logger.info(f"🚁 开始计算最短路径，待访问点数: {len(points_to_visit)}")
        
        path_indices = [0]  # 固定从第一个点（区域中心）开始
        unvisited_indices = set(range(1, len(points_to_visit)))
        
        current_idx = 0
        while unvisited_indices:
            # 计算当前点到所有未访问点的距离
            current_point = points_to_visit[current_idx]
            min_distance = float('inf')
            nearest_idx = None
            
            for unvisited_idx in unvisited_indices:
                unvisited_point = points_to_visit[unvisited_idx]
                distance = kmz_service.get_distance(
                    current_point[0], current_point[1],
                    unvisited_point[0], unvisited_point[1]
                )
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_idx = unvisited_idx
            
            # 将最近的点添加到路径中，并从"未访问"集合中移除
            if nearest_idx is not None:
                path_indices.append(nearest_idx)
                unvisited_indices.remove(nearest_idx)
                current_idx = nearest_idx
                
                current_point = points_to_visit[current_idx]
                self.logger.info(f"🚁 路径步骤 {len(path_indices)}: 移动到点[{current_point[0]:.6f}, {current_point[1]:.6f}] (距离: {min_distance:.2f}米)")
        
        # 按计算出的最优顺序返回原始的点列表
        ordered_points = [points_to_visit[i] for i in path_indices]
        
        # 计算总路径长度
        total_distance = 0
        for i in range(len(ordered_points) - 1):
            p1, p2 = ordered_points[i], ordered_points[i + 1]
            distance = kmz_service.get_distance(p1[0], p1[1], p2[0], p2[1])
            total_distance += distance
        
        self.logger.info(f"🚁 最短路径计算完成，总路径长度: {total_distance:.2f}米")
        
        return ordered_points
    
    async def handle_regenerate_routes(self):
        """
        处理重新生成航线的请求（用于编辑模式退出后）
        接收编辑后的航点数据，重新生成KMZ文件
        """
        try:
            self.logger.info("接收到重新生成航线请求")
            
            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": str(e)
                })
                return
            
            # 获取必要参数
            clusters = data.get('clusters', [])
            route_name = data.get('route_name', '编辑后航线')
            drone_model = data.get('drone_model', 'M3D')  # 无人机机型，默认M3D
            
            # 验证drone_model参数
            if drone_model not in ['M3D', 'M3E']:
                self.logger.warning(f"⚠️ 无效的drone_model参数: {drone_model}，使用默认值M3D")
                drone_model = 'M3D'
            
            self.logger.info(f"📋 无人机机型: {drone_model}")
            
            if not clusters:
                self.logger.warning("缺少必要参数: clusters")
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": "缺少必要参数: clusters是必需的"
                })
                return
            
            self.logger.info(f"开始重新生成航线，聚类数量: {len(clusters)}")
            
            try:
                # 创建一个运行ID
                run_id = f"edited{datetime.now().strftime('%Y%m%d%H%M%S')}"
                
                # 创建KMZ生成服务
                from services.shp_processor.kmz_generator import KMZGeneratorService
                kmz_service = KMZGeneratorService(output_dir=self.kmz_output_dir)
                
                # 处理每个聚类
                all_kmz_files = []
                
                for cluster_idx, cluster in enumerate(clusters):
                    cluster_id = cluster.get('id', cluster_idx + 1)
                    waypoints = cluster.get('waypoints', [])
                    
                    if not waypoints:
                        self.logger.warning(f"聚类 {cluster_id} 没有航点数据")
                        continue
                    
                    self.logger.info(f"\n==== 处理聚类 {cluster_id}，包含 {len(waypoints)} 个航点 ====")
                    
                    # 将航点转换为字典格式，保留高度信息和自定义朝向角度
                    waypoint_dicts = []
                    for idx, wp in enumerate(waypoints):
                        if isinstance(wp, dict):
                            lng = wp.get('lng')
                            lat = wp.get('lat')
                            # 优先使用alt字段（前端编辑后的高度），其次是height，最后默认135米
                            height = wp.get('alt') or wp.get('height', 135)
                            # 获取自定义朝向角度
                            custom_heading = wp.get('customHeading')
                            # 获取图斑中心信息
                            center = wp.get('center')
                            
                            self.logger.info(f"🔍 处理航点 {idx+1}: lng={lng}, lat={lat}, height={height}")
                            self.logger.info(f"   custom_heading={custom_heading}, center={center}")
                            
                            if lng is not None and lat is not None:
                                # 构建完整的航点数据，包含所有必需字段
                                waypoint_data = {
                                    'longitude': float(lng),
                                    'latitude': float(lat),
                                    'altitude': float(height),  # 基础高度字段
                                    'height': float(height),  # 用户设置的高度
                                    'speed': wp.get('speed', 5),  # 默认速度5m/s
                                    'hoverTime': wp.get('hoverTime', 0),  # 默认悬停时间0秒
                                    'pitchAngle': wp.get('pitchAngle', -45),  # 默认俯仰角-45度
                                    'coordinates': f"{lng},{lat}",  # 保留字符串格式用于兼容
                                    'coords': f"{lng},{lat}",  # KMZ生成器需要的格式
                                }
                                
                                # 只有当center存在时才添加center字段
                                if center is not None:
                                    waypoint_data['center'] = center
                                    self.logger.info(f"   ✅ 添加center字段: {center}")
                                else:
                                    self.logger.info(f"   ❌ center为None，不添加center字段")
                                
                                # 只有当custom_heading不为None时才添加customHeading字段
                                if custom_heading is not None:
                                    waypoint_data['customHeading'] = custom_heading
                                    self.logger.info(f"   ✅ 添加customHeading字段: {custom_heading}")
                                else:
                                    self.logger.info(f"   ❌ customHeading为None，不添加customHeading字段")
                                
                                self.logger.info(f"   最终waypoint_data字段: {list(waypoint_data.keys())}")
                                waypoint_dicts.append(waypoint_data)
                        elif isinstance(wp, str):
                            # 如果是字符串格式，解析并使用默认高度
                            coords = wp.split(',')
                            if len(coords) >= 2:
                                waypoint_dicts.append({
                                    'longitude': float(coords[0]),
                                    'latitude': float(coords[1]),
                                    'altitude': 135.0,
                                    'height': 135.0,
                                    'speed': 5,
                                    'hoverTime': 0,
                                    'pitchAngle': -90,
                                    'coordinates': wp,
                                    'coords': wp,
                                    'center': None,
                                    'customHeading': None
                                })
                    
                    if not waypoint_dicts:
                        self.logger.warning(f"聚类 {cluster_id} 没有有效航点")
                        continue
                    
                    # 🔧 修复：为所有缺少center的航点添加图斑中心信息
                    # 首先找到一个有效的center作为参考
                    reference_center = None
                    for wp in waypoint_dicts:
                        if 'center' in wp and wp.get('center') is not None:
                            reference_center = wp['center']
                            self.logger.info(f"✅ 找到参考center: {reference_center}")
                            break
                    
                    # 如果找到了参考center，为所有缺少center的航点添加
                    if reference_center is not None:
                        for i, wp in enumerate(waypoint_dicts):
                            if 'center' not in wp or wp.get('center') is None:
                                wp['center'] = reference_center
                                self.logger.info(f"✅ 为航点{i+1}添加center: {reference_center}")
                    else:
                        self.logger.warning(f"⚠️ 未找到有效的center，无法为缺失的航点添加center")
                    
                    self.logger.info(f"聚类 {cluster_id} 共有 {len(waypoint_dicts)} 个有效航点")
                    
                    # 记录每个航点的高度信息
                    for i, wp in enumerate(waypoint_dicts):
                        self.logger.info(f"  航点 {i+1}: [{wp['longitude']:.6f}, {wp['latitude']:.6f}] 高度: {wp['height']}米")
                    
                    # 生成KMZ文件
                    try:
                        # 使用手动航线生成方法，支持自定义高度
                        route_data = {
                            'name': f"{route_name}_cluster{cluster_id}",
                            'waypoints': waypoint_dicts
                        }
                        
                        # 生成KMZ文件名（不使用下划线）
                        kmz_filename = f"{run_id}cluster{cluster_id}.kmz"
                        
                        # 使用generate_manual_route_kmz方法生成KMZ（支持自定义高度和指定机型）
                        # 注意：这里使用await，因为handle_regenerate_routes已经是async方法
                        kmz_path = await kmz_service.generate_manual_route_kmz(route_data, kmz_filename, drone_model=drone_model)
                        
                        self.logger.info(f"成功生成KMZ文件: {kmz_filename}")
                        
                        # KMZ文件URL路径
                        kmz_url = f"/temp/{kmz_filename}"
                        
                        # 上传到司空2平台
                        uploaded_info = None
                        try:
                            app = self.application
                            if hasattr(app, 'workflow_service'):
                                workflow_service = app.workflow_service
                            else:
                                from services.dji_workflow_service import DJIWorkflowService
                                workflow_service = DJIWorkflowService(self.config)
                            
                            wayline_name = f"{run_id}cluster{cluster_id}"
                            
                            self.logger.info(f"开始上传聚类 {cluster_id} 的KMZ文件到司空2平台")
                            upload_result = workflow_service.upload_kmz_workflow(kmz_path, wayline_name)
                            
                            if upload_result.get('success'):
                                self.logger.info(f"聚类 {cluster_id} 的KMZ文件成功上传")
                                uploaded_info = {
                                    'id': upload_result.get('project_uuid', ''),
                                    'wayline_id': upload_result.get('object_key', ''),
                                    'name': upload_result.get('wayline_name', ''),
                                    'local_file': kmz_filename
                                }
                            else:
                                self.logger.error(f"聚类 {cluster_id} 的KMZ文件上传失败: {upload_result.get('error', '未知错误')}")
                        except Exception as e:
                            self.logger.error(f"上传聚类 {cluster_id} 的KMZ文件时出错: {str(e)}", exc_info=True)
                        
                        # 计算聚类中心（第一个航点）
                        first_wp = waypoints[0]
                        if isinstance(first_wp, dict):
                            center_lng = first_wp.get('lng', 0)
                            center_lat = first_wp.get('lat', 0)
                        else:
                            coords = first_wp.split(',')
                            center_lng = float(coords[0])
                            center_lat = float(coords[1])
                        
                        # 生成导航二维码
                        qr_codes = self.generate_navigation_qr(
                            [center_lng, center_lat],
                            [center_lng, center_lat],
                            f"{run_id}cluster{cluster_id}"
                        )
                        
                        # 记录生成的文件信息
                        all_kmz_files.append({
                            "cluster_id": cluster_id,
                            "waypoint_count": len(waypoint_dicts),
                            "waypoints": waypoint_dicts,  # 返回处理后的航点数据（包含完整字段）
                            "kmz_file": {
                                "filename": kmz_filename,
                                "url": kmz_url,
                                "local_path": kmz_path
                            },
                            "uploaded_info": uploaded_info,
                            "qr_codes": qr_codes
                        })
                        
                    except Exception as e:
                        self.logger.error(f"生成聚类 {cluster_id} 的KMZ文件时出错: {str(e)}", exc_info=True)
                        continue
                
                if not all_kmz_files:
                    self.write({
                        "success": False,
                        "message": "未能生成任何有效的KMZ文件"
                    })
                    return
                
                # 返回结果
                self.write({
                    "success": True,
                    "message": f"成功重新生成 {len(all_kmz_files)} 个聚类的航线",
                    "data": {
                        "run_id": run_id,
                        "cluster_count": len(all_kmz_files),
                        "kmz_files": all_kmz_files
                    }
                })
                
            except Exception as e:
                self.logger.error(f"重新生成航线失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"重新生成航线失败: {str(e)}"
                })
                
        except Exception as e:
            self.logger.error(f"处理重新生成航线请求时发生错误: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"服务器内部错误: {str(e)}"
            })
    
    async def handle_generate_batch_route(self):
        """
        处理批量图斑的航线生成请求
        接收多个图斑的简化顶点数据，生成单个KMZ文件
        """
        try:
            self.logger.info("=" * 80)
            self.logger.info("🚀 接收到批量航线生成请求")
            self.logger.info("=" * 80)
            
            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": str(e)
                })
                return
            
            # 获取必要参数
            clusters = data.get('clusters', [])  # 聚类数据
            route_name = data.get('route_name', '批量图斑航线')
            drone_model = data.get('drone_model', 'M3D')  # 无人机机型，默认M3D
            
            # 验证drone_model参数
            if drone_model not in ['M3D', 'M3E']:
                self.logger.warning(f"⚠️ 无效的drone_model参数: {drone_model}，使用默认值M3D")
                drone_model = 'M3D'
            
            self.logger.info(f"📋 无人机机型: {drone_model}")
            
            if not clusters:
                self.logger.warning("❌ 缺少必要参数: clusters")
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": "缺少必要参数: clusters是必需的"
                })
                return
            
            self.logger.info(f"📊 开始生成批量航线，聚类数量: {len(clusters)}")
            
            # 统计所有图斑信息
            total_tasks = sum(len(cluster.get('tasks', [])) for cluster in clusters)
            self.logger.info(f"📊 总图斑数量: {total_tasks}")
            
            try:
                # 创建一个运行ID
                run_id = f"batch{datetime.now().strftime('%Y%m%d%H%M%S')}"
                
                # 导入多边形简化服务
                from services.polygon_simplifier import PolygonSimplifier
                simplifier = PolygonSimplifier(target_points=10)
                
                # 创建KMZ生成服务
                from services.shp_processor.kmz_generator import KMZGeneratorService
                kmz_service = KMZGeneratorService(output_dir=self.kmz_output_dir)
                
                # 处理每个聚类
                all_kmz_files = []
                
                # 用于统计失败的图斑
                failed_plots = []
                successful_plots = []
                
                for cluster_idx, cluster in enumerate(clusters):
                    cluster_id = cluster.get('id', cluster_idx + 1)
                    tasks = cluster.get('tasks', [])
                    
                    if not tasks:
                        self.logger.warning(f"⚠️ 聚类 {cluster_id} 没有任务数据")
                        continue
                    
                    self.logger.info(f"\n{'='*80}")
                    self.logger.info(f"📦 处理聚类 {cluster_id}，包含 {len(tasks)} 个图斑")
                    self.logger.info(f"{'='*80}")
                    
                    # 打印聚类中所有图斑的基本信息
                    self.logger.info(f"📋 聚类 {cluster_id} 图斑列表:")
                    for idx, task in enumerate(tasks):
                        spot_code = task.get('spotCode', 'unknown')
                        tbbsm = task.get('tbbsm', 'N/A')
                        xzqdm = task.get('xzqdm', 'N/A')
                        has_rings = 'rings' in task and task.get('rings')
                        self.logger.info(f"  {idx+1}. spotCode={spot_code}, tbbsm={tbbsm}, xzqdm={xzqdm}, has_rings={has_rings}")
                    
                    # 收集所有图斑的航点
                    all_waypoints = []
                    
                    # 计算聚类中心（所有图斑中心的平均值）
                    cluster_center_lng = sum(task.get('center', [0, 0])[0] for task in tasks) / len(tasks)
                    cluster_center_lat = sum(task.get('center', [0, 0])[1] for task in tasks) / len(tasks)
                    cluster_center = (cluster_center_lng, cluster_center_lat)
                    
                    # 添加聚类中心作为第一个航点（不需要朝向信息）
                    all_waypoints.append({
                        'coords': f"{cluster_center_lng},{cluster_center_lat}",
                        'center': None  # 聚类中心点不需要朝向
                    })
                    self.logger.info(f"📍 聚类中心: [{cluster_center_lng:.6f}, {cluster_center_lat:.6f}]")
                    
                    # 按优化顺序处理每个图斑
                    for task_idx, task in enumerate(tasks):
                        spot_code = task.get('spotCode', f'unknown_{task_idx}')
                        tbbsm = task.get('tbbsm', 'N/A')
                        xzqdm = task.get('xzqdm', 'N/A')
                        rings_data = task.get('rings')
                        
                        self.logger.info(f"\n{'─'*60}")
                        self.logger.info(f"🔍 处理图斑 {task_idx + 1}/{len(tasks)}")
                        self.logger.info(f"   spotCode: {spot_code}")
                        self.logger.info(f"   tbbsm: {tbbsm}")
                        self.logger.info(f"   xzqdm: {xzqdm}")
                        
                        if not rings_data:
                            error_msg = "边界数据(rings)为空"
                            self.logger.error(f"❌ 图斑 {spot_code} 处理失败: {error_msg}")
                            failed_plots.append({
                                'spotCode': spot_code,
                                'tbbsm': tbbsm,
                                'xzqdm': xzqdm,
                                'cluster_id': cluster_id,
                                'reason': error_msg
                            })
                            continue
                        
                        try:
                            # 解析rings数据
                            self.logger.info(f"   开始解析rings数据...")
                            if isinstance(rings_data, str):
                                parsed_rings = json.loads(rings_data)
                            else:
                                parsed_rings = rings_data
                            
                            if not parsed_rings.get('rings') or len(parsed_rings['rings']) == 0:
                                raise ValueError("rings数组为空")
                            
                            ring = parsed_rings['rings'][0]
                            if not ring or len(ring) == 0:
                                raise ValueError("第一个ring为空")
                            
                            ring_lngs = [coord[0] for coord in ring]
                            ring_lats = [coord[1] for coord in ring]
                            
                            # 计算图斑中心和尺寸
                            center_lng = (max(ring_lngs) + min(ring_lngs)) / 2
                            center_lat = (max(ring_lats) + min(ring_lats)) / 2
                            mbr_width_m = (max(ring_lngs) - min(ring_lngs)) * 111000
                            mbr_height_m = (max(ring_lats) - min(ring_lats)) * 111000
                            
                            self.logger.info(f"   ✓ 图斑中心: [{center_lng:.6f}, {center_lat:.6f}]")
                            self.logger.info(f"   ✓ 图斑尺寸: {mbr_width_m:.2f}m x {mbr_height_m:.2f}m")
                            
                            # 计算图斑面积（粗略）
                            area_km2 = (mbr_width_m * mbr_height_m) / 1000000
                            self.logger.info(f"   ✓ 图斑面积: {area_km2:.4f}km²")
                            
                            # ===== 新的智能航点生成策略 =====
                            # 基于图斑大小分类：小图斑(4-5点)、中图斑(5-6点)、大图斑(1中心+8-10角点)
                            # 拍照点在角点（拐点），为后期方向角功能做准备
                            
                            # 1. 判断图斑大小类别（进一步放宽标准）
                            if area_km2 < 0.1:  # < 0.1km² (约320m×320m)
                                # 小图斑：4-5个角点（不需要中心点）
                                plot_type = "小图斑"
                                target_corner_points = 4  # 4个关键角点
                                need_center = False
                                self.logger.info(f"【{plot_type}】面积 {area_km2:.4f}km² < 0.1km²，目标: 4个角点")
                            elif area_km2 < 0.3:  # 0.1-0.3km² (约320m×320m 到 550m×550m)
                                # 中图斑：5-6个角点（不需要中心点）
                                plot_type = "中图斑"
                                target_corner_points = 5  # 5个关键角点
                                need_center = False
                                self.logger.info(f"【{plot_type}】面积 {area_km2:.4f}km²，目标: 5个角点")
                            else:  # >= 0.3km²
                                # 大图斑：1个中心点 + 8-10个角点
                                plot_type = "大图斑"
                                target_corner_points = 8  # 8个关键角点
                                need_center = True
                                self.logger.info(f"【{plot_type}】面积 {area_km2:.4f}km²，目标: 1中心 + 8角点 = 9点")
                            
                            # 2. 添加中心点（如果需要）- 带图斑中心信息用于智能朝向
                            if need_center:
                                all_waypoints.append({
                                    'coords': f"{center_lng},{center_lat}",
                                    'center': (center_lng, center_lat),  # 记录图斑中心，用于计算朝向
                                    'spotCode': spot_code  # 🔥 直接记录spotCode用于照片匹配
                                })
                                self.logger.info(f"✓ 添加中心点: [{center_lng:.6f}, {center_lat:.6f}] (spotCode: {spot_code})")
                            
                            # 3. 使用Douglas-Peucker算法提取角点（拐点）- 带图斑中心信息
                            if target_corner_points > 0:
                                # 使用PolygonSimplifier提取关键角点
                                custom_simplifier = PolygonSimplifier(target_points=target_corner_points)
                                corner_points = custom_simplifier.simplify_rings(rings_data)
                                
                                if corner_points and len(corner_points) > 0:
                                    # 添加角点作为拍照点，记录图斑中心用于智能朝向
                                    for i, corner in enumerate(corner_points):
                                        all_waypoints.append({
                                            'coords': f"{corner[0]},{corner[1]}",
                                            'center': (center_lng, center_lat),  # 记录图斑中心，用于计算朝向
                                            'spotCode': spot_code  # 🔥 直接记录spotCode用于照片匹配
                                        })
                                        self.logger.info(f"✓ 添加角点 {i+1}: [{corner[0]:.6f}, {corner[1]:.6f}] -> 朝向图斑中心[{center_lng:.6f}, {center_lat:.6f}] (spotCode: {spot_code})")
                                    
                                    total_points = (1 if need_center else 0) + len(corner_points)
                                    self.logger.info(f"   ✓ 图斑总航点数: {total_points} ({1 if need_center else 0}中心 + {len(corner_points)}角点)")
                                    
                                    # 记录成功处理的图斑
                                    successful_plots.append({
                                        'spotCode': spot_code,
                                        'tbbsm': tbbsm,
                                        'xzqdm': xzqdm,
                                        'cluster_id': cluster_id,
                                        'waypoint_count': total_points
                                    })
                                    self.logger.info(f"✅ 图斑 {spot_code} 处理成功")
                                else:
                                    error_msg = "未能提取角点"
                                    self.logger.warning(f"⚠️ 图斑 {spot_code} {error_msg}")
                                    failed_plots.append({
                                        'spotCode': spot_code,
                                        'tbbsm': tbbsm,
                                        'xzqdm': xzqdm,
                                        'cluster_id': cluster_id,
                                        'reason': error_msg
                                    })
                            else:
                                self.logger.info(f"   ✓ 小图斑无需角点，总航点数: 1")
                                successful_plots.append({
                                    'spotCode': spot_code,
                                    'tbbsm': tbbsm,
                                    'xzqdm': xzqdm,
                                    'cluster_id': cluster_id,
                                    'waypoint_count': 1
                                })
                                self.logger.info(f"✅ 图斑 {spot_code} 处理成功")
                            
                        except Exception as e:
                            error_msg = f"处理异常: {str(e)}"
                            self.logger.error(f"❌ 图斑 {spot_code} 处理失败: {error_msg}", exc_info=True)
                            failed_plots.append({
                                'spotCode': spot_code,
                                'tbbsm': tbbsm,
                                'xzqdm': xzqdm,
                                'cluster_id': cluster_id,
                                'reason': error_msg
                            })
                            continue
                    
                    if len(all_waypoints) <= 1:
                        self.logger.warning(f"聚类 {cluster_id} 没有生成有效航点")
                        continue
                    
                    self.logger.info(f"聚类 {cluster_id} 共生成 {len(all_waypoints)} 个航点")
                    
                    # 生成KMZ文件
                    try:
                        # 将航点转换为字典格式，以便使用generate_manual_route_kmz
                        waypoint_dicts = []
                        for wp in all_waypoints:
                            if isinstance(wp, dict):
                                # 已经是字典格式，提取coords字段
                                coords_str = wp.get('coords', '')
                                lng, lat = coords_str.split(',')
                                waypoint_dicts.append({
                                    'longitude': float(lng),
                                    'latitude': float(lat),
                                    'altitude': 135.0,
                                    'height': 135.0,
                                    'speed': 10,
                                    'hoverTime': 0,
                                    'pitchAngle': -45,
                                    'center': wp.get('center'),
                                    'customHeading': wp.get('customHeading')
                                })
                            else:
                                # 字符串格式
                                lng, lat = wp.split(',')
                                waypoint_dicts.append({
                                    'longitude': float(lng),
                                    'latitude': float(lat),
                                    'altitude': 135.0,
                                    'height': 135.0,
                                    'speed': 10,
                                    'hoverTime': 0,
                                    'pitchAngle': -45,
                                    'center': None,
                                    'customHeading': None
                                })
                        
                        # 使用generate_manual_route_kmz方法生成KMZ（支持drone_model参数）
                        route_data = {
                            'name': f"{route_name}_cluster{cluster_id}",
                            'waypoints': waypoint_dicts
                        }
                        
                        # 生成KMZ文件名（不使用下划线）
                        kmz_filename = f"{run_id}cluster{cluster_id}.kmz"
                        
                        # 使用generate_manual_route_kmz方法生成KMZ（支持指定机型）
                        kmz_path = await kmz_service.generate_manual_route_kmz(route_data, kmz_filename, drone_model=drone_model)
                        
                        # KMZ文件URL路径
                        kmz_url = f"/temp/{kmz_filename}"
                        
                        # 上传到司空2平台
                        uploaded_info = None
                        try:
                            app = self.application
                            if hasattr(app, 'workflow_service'):
                                workflow_service = app.workflow_service
                            else:
                                from services.dji_workflow_service import DJIWorkflowService
                                workflow_service = DJIWorkflowService(self.config)
                            
                            wayline_name = f"{run_id}cluster{cluster_id}"
                            
                            self.logger.info(f"开始上传聚类 {cluster_id} 的KMZ文件到司空2平台")
                            upload_result = workflow_service.upload_kmz_workflow(kmz_path, wayline_name)
                            
                            if upload_result.get('success'):
                                self.logger.info(f"聚类 {cluster_id} 的KMZ文件成功上传")
                                uploaded_info = {
                                    'id': upload_result.get('project_uuid', ''),
                                    'wayline_id': upload_result.get('object_key', ''),
                                    'name': upload_result.get('wayline_name', ''),
                                    'local_file': kmz_filename
                                }
                            else:
                                self.logger.error(f"聚类 {cluster_id} 的KMZ文件上传失败: {upload_result.get('error', '未知错误')}")
                        except Exception as e:
                            self.logger.error(f"上传聚类 {cluster_id} 的KMZ文件时出错: {str(e)}", exc_info=True)
                        
                        # 生成导航二维码
                        qr_codes = self.generate_navigation_qr(
                            [cluster_center_lng, cluster_center_lat],
                            [cluster_center_lng, cluster_center_lat],
                            f"{run_id}cluster{cluster_id}"
                        )
                        
                        # 解析航点坐标用于前端显示
                        waypoint_coords = []
                        for wp in all_waypoints:
                            try:
                                # 支持字典格式和字符串格式
                                if isinstance(wp, dict):
                                    # 字典格式：{'coords': 'lng,lat', 'center': (center_lng, center_lat), 'spotCode': 'xxx'}
                                    coords_str = wp.get('coords', '')
                                    lng, lat = coords_str.split(',')
                                    
                                    # 🔧 修复：统一center格式为列表
                                    center = wp.get('center')
                                    if center is not None:
                                        if isinstance(center, tuple):
                                            center = list(center)  # 元组转列表
                                        elif not isinstance(center, list):
                                            center = None  # 其他类型设为None
                                    
                                    waypoint_coords.append({
                                        "lng": float(lng),
                                        "lat": float(lat),
                                        "center": center,  # 保留图斑中心信息（列表格式）
                                        "spotCode": wp.get('spotCode')  # 🔥 传递spotCode用于照片匹配
                                    })
                                else:
                                    # 字符串格式：'lng,lat'（向后兼容）
                                    lng, lat = wp.split(',')
                                    waypoint_coords.append({
                                        "lng": float(lng),
                                        "lat": float(lat),
                                        "center": None,
                                        "spotCode": None
                                    })
                            except Exception as e:
                                self.logger.warning(f"解析航点坐标失败: {e}, 航点数据: {wp}")
                                pass
                        
                        # 记录生成的文件信息
                        all_kmz_files.append({
                            "cluster_id": cluster_id,
                            "waypoint_count": len(all_waypoints),
                            "task_count": len(tasks),
                            "plot_count": len(tasks),  # 添加plot_count字段（与task_count相同）
                            "waypoints": waypoint_coords,  # 添加航点坐标列表
                            "kmz_file": {
                                "filename": kmz_filename,
                                "url": kmz_url,
                                "local_path": kmz_path
                            },
                            "uploaded_info": uploaded_info,
                            "qr_codes": qr_codes
                        })
                        
                    except Exception as e:
                        self.logger.error(f"生成聚类 {cluster_id} 的KMZ文件时出错: {str(e)}", exc_info=True)
                        continue
                
                if not all_kmz_files:
                    self.logger.error("❌ 未能生成任何有效的KMZ文件")
                    self.write({
                        "success": False,
                        "message": "未能生成任何有效的KMZ文件"
                    })
                    return
                
                # 打印最终统计信息
                self.logger.info(f"\n{'='*80}")
                self.logger.info(f"📊 批量航线生成完成统计")
                self.logger.info(f"{'='*80}")
                self.logger.info(f"✅ 成功处理的图斑数量: {len(successful_plots)}")
                self.logger.info(f"❌ 失败处理的图斑数量: {len(failed_plots)}")
                self.logger.info(f"📦 生成的KMZ文件数量: {len(all_kmz_files)}")
                
                # 打印成功的图斑详情
                if successful_plots:
                    self.logger.info(f"\n{'─'*80}")
                    self.logger.info(f"✅ 成功处理的图斑详情:")
                    for idx, plot in enumerate(successful_plots, 1):
                        self.logger.info(f"  {idx}. spotCode={plot['spotCode']}, tbbsm={plot['tbbsm']}, "
                                       f"cluster={plot['cluster_id']}, waypoints={plot['waypoint_count']}")
                
                # 打印失败的图斑详情
                if failed_plots:
                    self.logger.info(f"\n{'─'*80}")
                    self.logger.error(f"❌ 失败处理的图斑详情:")
                    for idx, plot in enumerate(failed_plots, 1):
                        self.logger.error(f"  {idx}. spotCode={plot['spotCode']}, tbbsm={plot['tbbsm']}, "
                                        f"xzqdm={plot['xzqdm']}, cluster={plot['cluster_id']}")
                        self.logger.error(f"      失败原因: {plot['reason']}")
                
                self.logger.info(f"{'='*80}\n")
                
                # 建立任务上下文 - 用于照片匹配
                try:
                    from services.task_context_manager import get_task_context_manager
                    task_context_manager = get_task_context_manager()
                    
                    # 准备任务上下文数据
                    context_clusters = []
                    for cluster_data in all_kmz_files:
                        # 获取该聚类的所有图版信息
                        cluster_id = cluster_data['cluster_id']
                        cluster_tasks = []
                        
                        # 从clusters中找到对应的tasks
                        for cluster in clusters:
                            if cluster.get('id') == cluster_id:
                                cluster_tasks = cluster.get('tasks', [])
                                break
                        
                        context_clusters.append({
                            'cluster_id': cluster_id,
                            'waypoints': cluster_data.get('waypoints', []),
                            'tasks': cluster_tasks
                        })
                    
                    # 设置任务上下文
                    task_context_manager.set_task_context(run_id, context_clusters)
                    self.logger.info("=" * 80)
                    self.logger.info("✅ 任务上下文已建立")
                    self.logger.info(f"   📋 Run ID: {run_id}")
                    self.logger.info(f"   📊 聚类数: {len(context_clusters)}")
                    total_plots = sum(len(c.get('tasks', [])) for c in context_clusters)
                    self.logger.info(f"   📍 图版数: {total_plots}")
                    self.logger.info("   🎯 照片接收服务现在可以开始匹配照片")
                    self.logger.info("   📸 照片将按图版(spotCode)自动分类保存")
                    self.logger.info("=" * 80)
                    
                except Exception as e:
                    self.logger.error(f"⚠️ 建立任务上下文失败: {e}", exc_info=True)
                    # 不影响主流程,继续返回结果
                
                # 返回结果
                self.write({
                    "success": True,
                    "message": f"成功生成 {len(all_kmz_files)} 个聚类的航线",
                    "data": {
                        "run_id": run_id,
                        "cluster_count": len(all_kmz_files),
                        "kmz_files": all_kmz_files,
                        "statistics": {
                            "total_plots": len(successful_plots) + len(failed_plots),
                            "successful_plots": len(successful_plots),
                            "failed_plots": len(failed_plots),
                            "failed_plot_details": failed_plots
                        }
                    }
                })
                
            except Exception as e:
                self.logger.error(f"生成批量航线失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"生成批量航线失败: {str(e)}"
                })
                
        except Exception as e:
            self.logger.error(f"处理批量航线生成请求时发生错误: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"服务器内部错误: {str(e)}"
            })