import json
import logging
import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning
import os
import zipfile
import tempfile
import shutil

# 禁用不安全请求的警告
urllib3.disable_warnings(InsecureRequestWarning)

logger = logging.getLogger('WaypointService')

class WaypointService:
    """航点提取服务，负责与外部API交互获取图斑航点数据"""
    
    def __init__(self, config=None):
        """
        初始化服务
        
        Args:
            config: 应用配置
        """
        self.config = config
        self.logger = logger
        
        # 外部API配置
        self.api_base_url = "https://hngtdcy.cn:4443/webapi/api"
        
        # 授权令牌 - 与task_service中保持一致
        self.bearer_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJqdGkiOiJkYWIyZjY2NC04MmM5LTRkODYtYmFiMi01ZjhiNTk2ZDk1MzciLCJ1c2VyaWQiOiI0NzEzMCIsInBob25lIjoiMTU4MjcyNzMwMTYiLCJ1bml0dHlwZWNvZGUiOiIzMCIsImxldmVsIjoiMSIsImlzYWRtaW4iOiIwIiwib3JndHlwZWJzbSI6IjUiLCJvcmdic20iOiJiNDlmYmYyNzQ3NWU0YjJkYmEzN2FjMTdmZTM5YmRmNyIsInVuaXRic20iOiJiNDlmYmYyNzQ3NWU0YjJkYmEzN2FjMTdmZTM5YmRmNyIsInVuaXRuYW1lIjoi5p2t5bee5LuK5aWl5L-h5oGv56eR5oqA6IKh5Lu95pyJ6ZmQ5YWs5Y-4IiwieHpxZG0iOiI0MzAxMTIiLCJ1c2VydGl0bGUiOiIiLCJyb2xlaWQiOiIwIiwicmVhbG5hbWUiOiLlvpDnmpPlhokiLCJkYXRhcG93ZXJ0eXBlIjoiMCIsImlkZW50aXR5YnNtIjoiMjM2OTA2MyIsInVuaXF1ZV9uYW1lIjoi5b6Q55qT5YaJIiwicm9sZSI6InRhc2siLCJuYmYiOjE3NjUxODYwMzAsImV4cCI6MTc2NTI3MjQzMCwiaWF0IjoxNzY1MTg2MDMwLCJpc3MiOiJodHRwOi8vd3d3LmtpbmdvaXQuY29tIiwiYXVkIjoiS2luZ28ifQ.eJtdu_WHf6C8was170np7Ye-lKnmmbr0DEcQbpr5iUw"
        
        # 请求头 - 完全按照成功请求的头信息
        self.headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
            "Authorization": f"bearer {self.bearer_token}",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "application/json",
            "Host": "hngtdcy.cn:4443",
            "Origin": "https://hngtdcy.cn",
            "Referer": "https://hngtdcy.cn/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36 Edg/138.0.0.0",
            "sec-ch-ua": '"Not)A;Brand";v="8", "Chromium";v="138", "Microsoft Edge";v="138"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"'
        }
    
    def extract_waypoints(self, tbbsm, xzqdm):
        """
        提取图斑航点
        
        Args:
            tbbsm: 图斑标识码
            xzqdm: 行政区代码
            
        Returns:
            航点数据
        """
        try:
            # 检查是否是本地SHP数据
            if tbbsm == "LOCAL_SHP_DATA":
                self.logger.info("检测到本地SHP数据请求，使用本地文件处理")
                return self.extract_waypoints_from_local_shp()
            
            # 设置API端点
            endpoint = "/Rings"
            api_url = f"{self.api_base_url}{endpoint}"
            
            # 构建请求负载
            payload = {
                "tbbsm": tbbsm,
                "xzqdm": xzqdm,
                "tablename": "NDBG2025"
            }
            
            self.logger.info(f"=== 开始提取航点 ===")
            self.logger.info(f"输入参数: tbbsm={tbbsm}, xzqdm={xzqdm}")
            self.logger.info(f"API地址: {api_url}")
            self.logger.info(f"完整请求数据: {json.dumps(payload, ensure_ascii=False, indent=2)}")
            
            # 检查参数是否为空
            if not tbbsm:
                self.logger.warning("警告: tbbsm参数为空！")
            if not xzqdm:
                self.logger.warning("警告: xzqdm参数为空！")
            
            # 发送POST请求
            response = requests.post(
                api_url,
                headers=self.headers,
                json=payload,
                verify=False  # 禁用SSL验证
            )
            
            # 记录响应信息
            self.logger.info(f"=== 外部API响应 ===")
            self.logger.info(f"响应状态码: {response.status_code}")
            self.logger.info(f"响应头: {dict(response.headers)}")
            
            # 获取响应文本
            response_text = response.text
            
            # 记录响应内容长度和前200字符，避免日志过长
            self.logger.info(f"响应内容长度: {len(response_text)} 字符")
            self.logger.info(f"响应内容前200字符: {response_text[:200]}...")
            
            # 如果响应较短，记录完整内容
            if len(response_text) <= 500:
                self.logger.info(f"完整响应内容: {response_text}")
            
            # 检查响应状态
            if response.status_code == 200:
                # 尝试解析JSON响应
                try:
                    response_data = response.json()
                    
                    # 检查响应中是否有数据
                    if "data" in response_data and response_data["data"]:
                        # 检查rings字段是否有实际内容
                        if "rings" in response_data["data"] and response_data["data"]["rings"]:
                            self.logger.info(f"成功获取航点数据: {response_data['data']}")
                            
                            return {
                                "success": True,
                                "data": response_data["data"]
                            }
                        else:
                            # 如果rings为空，返回错误信息
                            self.logger.warning(f"API返回的rings字段为空")
                            
                            return {
                                "success": False,
                                "message": "API返回的rings字段为空，无法提取航点",
                                "data": None
                            }
                    else:
                        # 如果没有data字段或data为空，返回错误信息
                        error_msg = response_data.get("error", "无效的数据格式")
                        self.logger.warning(f"API没有返回有效的航点数据: {error_msg}")
                        
                        return {
                            "success": False,
                            "message": f"没有找到航点数据: {error_msg}",
                            "data": None
                        }
                        
                except Exception as e:
                    self.logger.error(f"解析响应JSON失败: {str(e)}")
                    return {
                        "success": False,
                        "message": f"解析响应失败: {str(e)}",
                        "data": None
                    }
            else:
                # 处理非200响应
                self.logger.error(f"API请求失败，状态码: {response.status_code}")
                return {
                    "success": False,
                    "message": f"API请求失败，状态码: {response.status_code}",
                    "data": None
                }
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"请求外部API失败: {str(e)}")
            return {
                "success": False,
                "message": f"请求API失败: {str(e)}",
                "data": None
            }
        except Exception as e:
            self.logger.error(f"提取航点时发生错误: {str(e)}")
            return {
                "success": False,
                "message": f"提取航点失败: {str(e)}",
                "data": None
            }
    
    def calculate_minimum_bounding_rectangle(self, rings_json_str):
        """
        计算多边形的最小外包矩形
        
        Args:
            rings_json_str: 包含航点坐标的JSON字符串
            
        Returns:
            dict: 包含最小外包矩形信息的字典
        """
        try:
            # 解析rings JSON字符串
            self.logger.info(f"解析rings数据: {rings_json_str}")
            rings_data = json.loads(rings_json_str)
            
            if not rings_data.get("rings") or not rings_data["rings"] or not rings_data["rings"][0]:
                self.logger.warning("rings数据格式无效或为空")
                return None
                
            # 获取坐标点
            coordinates = rings_data["rings"][0]
            
            if not coordinates or len(coordinates) < 3:  # 至少需要3个点才能形成多边形
                self.logger.warning("坐标点数量不足，无法形成多边形")
                return None
            
            # 找出经纬度的最小和最大值
            min_lng = float('inf')
            max_lng = float('-inf')
            min_lat = float('inf')
            max_lat = float('-inf')
            
            for coord in coordinates:
                lng, lat = coord[0], coord[1]
                
                min_lng = min(min_lng, lng)
                max_lng = max(max_lng, lng)
                min_lat = min(min_lat, lat)
                max_lat = max(max_lat, lat)
            
            # 创建最小外包矩形
            mbr = {
                "minLng": min_lng,
                "maxLng": max_lng,
                "minLat": min_lat,
                "maxLat": max_lat,
                "width": max_lng - min_lng,  # 经度范围（宽度）
                "height": max_lat - min_lat,  # 纬度范围（高度）
                "center": {
                    "lng": (min_lng + max_lng) / 2,
                    "lat": (min_lat + max_lat) / 2
                }
            }
            
            self.logger.info(f"计算得到的最小外包矩形: {mbr}")
            return mbr
            
        except json.JSONDecodeError as e:
            self.logger.error(f"解析rings JSON失败: {str(e)}")
            raise ValueError(f"无效的rings数据格式: {str(e)}")
        except Exception as e:
            self.logger.error(f"计算最小外包矩形时发生错误: {str(e)}")
            raise Exception(f"计算最小外包矩形失败: {str(e)}")
            
    def _generate_mock_waypoints(self, tbbsm, xzqdm):
        """
        生成模拟的航点数据(当API请求失败时使用)
        
        Args:
            tbbsm: 图斑标识码
            xzqdm: 行政区代码
            
        Returns:
            模拟的航点数据
        """
        # 根据xzqdm决定经纬度的基准值
        if xzqdm == "430104":  # 岳麓区
            base_lng = 112.94
            base_lat = 28.21
        else:  # 天心区(430103)或默认
            base_lng = 112.99
            base_lat = 28.12
            
        # 生成模拟的航点多边形(简单的矩形)
        rings_data = {
            "rings": [
                [
                    [base_lng + 0.002, base_lat + 0.002],
                    [base_lng + 0.004, base_lat + 0.002],
                    [base_lng + 0.004, base_lat + 0.004],
                    [base_lng + 0.002, base_lat + 0.004],
                    [base_lng + 0.002, base_lat + 0.002]
                ]
            ]
        }
        
        # 返回模拟数据
        return {
            "rings": json.dumps(rings_data),
            "tbbsm": tbbsm,
            "dkid": None
        }
    
    def extract_waypoints_from_local_shp(self):
        """
        从本地SHP文件提取航点数据
        
        Returns:
            航点数据
        """
        try:
            # 本地SHP文件路径
            # __file__ 是 waypoint_service.py: /Users/cwh/Desktop/hunan/620 (2)/620/DJ_Dock2/task_module/waypoint_service.py
            # 向上两级到 DJ_Dock2: /Users/cwh/Desktop/hunan/620 (2)/620/DJ_Dock2
            # 然后向上一级到 620: /Users/cwh/Desktop/hunan/620 (2)/620
            dj_dock_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            parent_620_dir = os.path.dirname(dj_dock_dir)
            shp_zip_path = os.path.join(parent_620_dir, "cugnew(3).zip")
            
            self.logger.info(f"开始处理本地SHP文件: {shp_zip_path}")
            
            # 检查文件是否存在
            if not os.path.exists(shp_zip_path):
                self.logger.error(f"本地SHP文件不存在: {shp_zip_path}")
                return {
                    "success": False,
                    "message": f"本地SHP文件不存在: {shp_zip_path}",
                    "data": None
                }
            
            # 创建临时目录
            temp_dir = tempfile.mkdtemp()
            
            try:
                # 解压ZIP文件
                with zipfile.ZipFile(shp_zip_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                
                self.logger.info(f"ZIP文件已解压到: {temp_dir}")
                
                # 查找SHP文件
                shp_file = None
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        if file.endswith('.shp'):
                            shp_file = os.path.join(root, file)
                            break
                    if shp_file:
                        break
                
                if not shp_file:
                    self.logger.error("ZIP文件中未找到SHP文件")
                    return {
                        "success": False,
                        "message": "ZIP文件中未找到SHP文件",
                        "data": None
                    }
                
                self.logger.info(f"找到SHP文件: {shp_file}")
                
                # 使用geopandas读取SHP文件
                try:
                    import geopandas as gpd
                    gdf = gpd.read_file(shp_file)
                    
                    self.logger.info(f"成功读取SHP文件，包含 {len(gdf)} 个要素")
                    self.logger.info(f"原始坐标系: {gdf.crs}")
                    
                    # 如果不是WGS84，转换为WGS84 (EPSG:4326)
                    if gdf.crs and gdf.crs.to_epsg() != 4326:
                        self.logger.info(f"将坐标系从 {gdf.crs} 转换为 WGS84 (EPSG:4326)")
                        gdf = gdf.to_crs(epsg=4326)
                        self.logger.info("坐标系转换完成")
                    
                    # 处理所有要素（图斑）
                    if len(gdf) > 0:
                        all_rings = []
                        
                        # 遍历所有要素
                        for idx, row in gdf.iterrows():
                            geometry = row.geometry
                            
                            # 提取坐标
                            if geometry.geom_type == 'Polygon':
                                coords = list(geometry.exterior.coords)
                                all_rings.append([[coord[0], coord[1]] for coord in coords])
                            elif geometry.geom_type == 'MultiPolygon':
                                # 如果是多边形集合，处理每个多边形
                                for geom in geometry.geoms:
                                    coords = list(geom.exterior.coords)
                                    all_rings.append([[coord[0], coord[1]] for coord in coords])
                            else:
                                self.logger.warning(f"跳过不支持的几何类型: {geometry.geom_type}")
                                continue
                        
                        if not all_rings:
                            self.logger.error("没有提取到有效的图斑坐标")
                            return {
                                "success": False,
                                "message": "没有提取到有效的图斑坐标",
                                "data": None
                            }
                        
                        # 转换为rings格式
                        rings_data = {
                            "rings": all_rings
                        }
                        
                        self.logger.info(f"成功提取 {len(all_rings)} 个图斑的坐标")
                        if all_rings:
                            self.logger.info(f"第一个图斑的第一个坐标点: [{all_rings[0][0][0]}, {all_rings[0][0][1]}]")
                        
                        return {
                            "success": True,
                            "data": {
                                "rings": json.dumps(rings_data),
                                "tbbsm": "LOCAL_SHP_DATA",
                                "dkid": None
                            }
                        }
                    else:
                        self.logger.error("SHP文件中没有要素")
                        return {
                            "success": False,
                            "message": "SHP文件中没有要素",
                            "data": None
                        }
                        
                except ImportError:
                    self.logger.error("geopandas未安装，无法读取SHP文件")
                    return {
                        "success": False,
                        "message": "geopandas未安装，无法读取SHP文件",
                        "data": None
                    }
                except Exception as e:
                    self.logger.error(f"读取SHP文件失败: {str(e)}")
                    return {
                        "success": False,
                        "message": f"读取SHP文件失败: {str(e)}",
                        "data": None
                    }
                    
            finally:
                # 清理临时目录
                try:
                    shutil.rmtree(temp_dir)
                    self.logger.info(f"已清理临时目录: {temp_dir}")
                except Exception as e:
                    self.logger.warning(f"清理临时目录失败: {str(e)}")
                    
        except Exception as e:
            self.logger.error(f"处理本地SHP文件时发生错误: {str(e)}")
            return {
                "success": False,
                "message": f"处理本地SHP文件失败: {str(e)}",
                "data": None
            }