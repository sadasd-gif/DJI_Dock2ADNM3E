# handlers/manual_route_handler.py
import tornado.web
import json
import logging
import os
from datetime import datetime

logger = logging.getLogger(__name__)

class ManualRouteHandler(tornado.web.RequestHandler):
    """手动航线上传处理器"""
    
    def initialize(self, config, kmz_service, workflow_service=None):
        self.config = config
        self.kmz_service = kmz_service
        self.workflow_service = workflow_service
    
    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
    
    async def options(self):
        """处理预检请求"""
        self.set_status(204)
        self.finish()
    
    async def post(self):
        """处理手动航线上传"""
        try:
            # 打印原始请求数据
            logger.info("=" * 50)
            logger.info("接收到手动航线上传请求")
            logger.info(f"请求体大小: {len(self.request.body)} 字节")
            logger.info(f"Content-Type: {self.request.headers.get('Content-Type', 'N/A')}")
            
            # 解析JSON数据
            raw_data = self.request.body.decode('utf-8')
            logger.info(f"原始JSON数据: {raw_data}")
            
            data = json.loads(raw_data)
            logger.info(f"解析后的数据类型: {type(data)}")
            logger.info(f"解析后的数据内容: {json.dumps(data, ensure_ascii=False, indent=2)}")
            
            # 验证数据格式
            if not isinstance(data, dict):
                raise ValueError("数据格式错误：应为JSON对象")
            
            waypoints = data.get('waypoints', [])
            drone_model = data.get('droneModel', 'M3D')  # 获取无人机型号，默认为M3D
            # 不再从前端获取航线名称，自动生成唯一名称
            route_name = f'手动航线_{drone_model}_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
            
            logger.info(f"无人机型号: {drone_model}")
            logger.info(f"航线名称: {route_name}")
            logger.info(f"航点数量: {len(waypoints)}")
            
            if not waypoints:
                raise ValueError("航点数据不能为空")
            
            # 验证航点数据格式
            for i, waypoint in enumerate(waypoints):
                logger.info(f"航点 {i+1}: {json.dumps(waypoint, ensure_ascii=False)}")
                
                if not isinstance(waypoint, dict):
                    raise ValueError(f"航点 {i+1} 格式错误：应为对象")
                
                required_fields = ['longitude', 'latitude', 'hoverTime']
                for field in required_fields:
                    if field not in waypoint:
                        raise ValueError(f"航点 {i+1} 缺少必需字段：{field}")
                
                # 验证经纬度范围
                lon = waypoint['longitude']
                lat = waypoint['latitude']
                hover_time = waypoint['hoverTime']
                
                logger.info(f"航点 {i+1} - 经度: {lon}, 纬度: {lat}, 悬停时间: {hover_time}秒")
                
                if not (-180 <= lon <= 180):
                    raise ValueError(f"航点 {i+1} 经度超出范围：{lon}")
                
                if not (-90 <= lat <= 90):
                    raise ValueError(f"航点 {i+1} 纬度超出范围：{lat}")
                
                if not (0 <= hover_time <= 3600):  # 最大悬停时间1小时
                    raise ValueError(f"航点 {i+1} 悬停时间超出范围：{hover_time}秒")
                
                # 如果是M3E或M3D机型，验证额外的参数
                if drone_model in ['M3E', 'M3D']:
                    # 验证飞行高度
                    if 'height' in waypoint:
                        height = waypoint['height']
                        if not (10 <= height <= 500):
                            raise ValueError(f"航点 {i+1} 飞行高度超出范围：{height}米 (有效范围: 10-500米)")
                    
                    # 验证云台俯仰角
                    if 'pitchAngle' in waypoint:
                        pitch_angle = waypoint['pitchAngle']
                        if not (-90 <= pitch_angle <= 30):
                            raise ValueError(f"航点 {i+1} 云台俯仰角超出范围：{pitch_angle}度 (有效范围: -90°到+30°)")
                        logger.info(f"航点 {i+1} - 俯仰角: {pitch_angle}度")
            
            logger.info(f"数据验证通过！接收到手动航线数据：{route_name}，包含 {len(waypoints)} 个航点")
            logger.info("=" * 50)
            
            # 生成KMZ文件
            try:
                # 转换为KMZ生成器需要的格式
                route_data = {
                    'name': route_name,
                    'waypoints': []
                }
                
                for waypoint in waypoints:
                    waypoint_data = {
                        'longitude': waypoint['longitude'],
                        'latitude': waypoint['latitude'],
                        'altitude': waypoint.get('altitude', 100),  # 默认高度100米
                        'speed': waypoint.get('speed', 5),  # 默认速度5m/s
                        'hoverTime': waypoint['hoverTime']
                    }
                    
                    # 如果是M3E或M3D机型，添加自定义高度和俯仰角参数
                    if drone_model in ['M3E', 'M3D']:
                        waypoint_data['height'] = waypoint.get('height', 100)  # 自定义高度
                        waypoint_data['pitchAngle'] = waypoint.get('pitchAngle', -90)  # 自定义俯仰角
                    
                    route_data['waypoints'].append(waypoint_data)
                
                # 使用KMZ服务生成文件，传递无人机型号
                kmz_filename, kmz_path = await self.generate_kmz_from_waypoints(route_data, drone_model)
                
                # 上传到司空2平台
                uploaded_kmz_info = None
                if self.workflow_service and os.path.exists(kmz_path):
                    try:
                        logger.info(f"开始将手动航线KMZ文件上传到司空2平台: {kmz_filename}")
                        
                        # 生成唯一的航线名称，模仿前端上传航线的命名逻辑
                        # 使用 manual + 时间戳 + wayline 的格式，确保唯一性
                        run_id = f"manual{datetime.now().strftime('%Y%m%d%H%M%S')}"
                        wayline_name = f"{run_id}wayline"
                        
                        upload_result = self.workflow_service.upload_kmz_workflow(kmz_path, wayline_name)
                        
                        if upload_result.get('success'):
                            logger.info(f"手动航线KMZ文件成功上传到司空2平台")
                            uploaded_kmz_info = {
                                'project_uuid': upload_result.get('project_uuid', ''),
                                'object_key': upload_result.get('object_key', ''),
                                'wayline_name': upload_result.get('wayline_name', ''),
                                'local_file': kmz_filename
                            }
                        else:
                            logger.error(f"手动航线KMZ文件上传到司空2平台失败: {upload_result.get('error', '未知错误')}")
                    except Exception as e:
                        logger.error(f"上传手动航线KMZ文件到司空2平台时出错: {str(e)}")
                
                # 返回成功响应
                response = {
                    'success': True,
                    'message': '手动航线上传成功',
                    'data': {
                        'routeName': route_name,
                        'droneModel': drone_model,  # 添加无人机型号信息
                        'waypointCount': len(waypoints),
                        'kmzFilename': kmz_filename,
                        'kmzPath': kmz_path,  # 添加完整的文件路径
                        'downloadUrl': f'/api/route/download/{kmz_filename}',
                        'uploadedToSikong2': uploaded_kmz_info is not None,
                        'sikong2Info': uploaded_kmz_info
                    }
                }
                
                logger.info(f"手动航线 {route_name} 处理成功，生成KMZ文件：{kmz_filename}")
                if uploaded_kmz_info:
                    logger.info(f"手动航线已成功上传到司空2平台")
                
            except Exception as e:
                logger.error(f"生成KMZ文件失败：{str(e)}")
                raise ValueError(f"生成航线文件失败：{str(e)}")
            
        except json.JSONDecodeError:
            logger.error("JSON解析失败")
            response = {
                'success': False,
                'message': 'JSON数据格式错误'
            }
            self.set_status(400)
            
        except ValueError as e:
            logger.error(f"数据验证失败：{str(e)}")
            response = {
                'success': False,
                'message': str(e)
            }
            self.set_status(400)
            
        except Exception as e:
            logger.error(f"处理手动航线时发生错误：{str(e)}")
            response = {
                'success': False,
                'message': f'服务器内部错误：{str(e)}'
            }
            self.set_status(500)
        
        self.set_header("Content-Type", "application/json; charset=utf-8")
        self.write(json.dumps(response, ensure_ascii=False))
    
    async def generate_kmz_from_waypoints(self, route_data, drone_model='M3D'):
        """从航点数据生成KMZ文件"""
        try:
            # 生成唯一的文件名，模仿前端上传航线的命名逻辑
            # 使用 manual + 时间戳 + wayline 的格式，确保唯一性
            run_id = f"manual{datetime.now().strftime('%Y%m%d%H%M%S')}"
            filename = f"{run_id}wayline.kmz"
            
            # 调用KMZ生成服务，传递无人机型号
            kmz_path = await self.kmz_service.generate_manual_route_kmz(route_data, filename, drone_model)
            
            return filename, kmz_path
            
        except Exception as e:
            logger.error(f"生成KMZ文件时发生错误：{str(e)}")
            raise