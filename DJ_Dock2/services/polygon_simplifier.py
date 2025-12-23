"""
多边形简化服务
使用Shapely库简化复杂的图斑多边形，提取关键顶点作为航点
"""
import json
import logging
from shapely.geometry import Polygon

logger = logging.getLogger('PolygonSimplifier')


class PolygonSimplifier:
    """多边形简化服务类"""
    
    def __init__(self, target_points=10):
        """
        初始化简化服务
        
        Args:
            target_points: 目标顶点数量，默认10个
        """
        self.target_points = target_points
    
    def simplify_rings(self, rings_data):
        """
        简化rings数据中的所有多边形
        
        Args:
            rings_data: rings数据（JSON字符串或字典）
            
        Returns:
            list: 简化后的顶点列表，每个元素为 [经度, 纬度]
        """
        try:
            # 解析rings数据
            if isinstance(rings_data, str):
                parsed_rings = json.loads(rings_data)
            else:
                parsed_rings = rings_data
            
            if not parsed_rings.get('rings') or not parsed_rings['rings']:
                logger.warning("rings数据为空")
                return []
            
            all_simplified_points = []
            
            # 处理每个ring（通常第一个是外环）
            for ring_index, ring in enumerate(parsed_rings['rings']):
                if not ring or len(ring) < 3:
                    logger.warning(f"Ring {ring_index} 点数不足，跳过")
                    continue
                
                # 只处理外环（第一个ring）
                if ring_index > 0:
                    logger.info(f"跳过内环 {ring_index}")
                    continue
                
                logger.info(f"处理外环，原始点数: {len(ring)}")
                
                # 简化多边形
                simplified_points = self._simplify_polygon(ring)
                
                if simplified_points:
                    all_simplified_points.extend(simplified_points)
                    logger.info(f"简化后点数: {len(simplified_points)}")
            
            return all_simplified_points
            
        except Exception as e:
            logger.error(f"简化rings数据失败: {str(e)}", exc_info=True)
            return []
    
    def _simplify_polygon(self, coordinates):
        """
        简化单个多边形
        
        Args:
            coordinates: 坐标列表 [[lng, lat], ...]
            
        Returns:
            list: 简化后的坐标列表
        """
        try:
            # 创建Shapely多边形
            polygon = Polygon(coordinates)
            
            if not polygon.is_valid:
                logger.warning("多边形无效，尝试修复")
                polygon = polygon.buffer(0)
            
            # 使用二分查找找到合适的容差值
            tolerance = self._find_optimal_tolerance(polygon, self.target_points)
            
            # 简化多边形
            simplified = polygon.simplify(tolerance=tolerance, preserve_topology=True)
            
            # 提取简化后的坐标
            if simplified.exterior:
                simplified_coords = list(simplified.exterior.coords)
                # 移除最后一个重复点（闭合点）
                if len(simplified_coords) > 1 and simplified_coords[0] == simplified_coords[-1]:
                    simplified_coords = simplified_coords[:-1]
                
                logger.info(f"简化完成: {len(coordinates)} -> {len(simplified_coords)} 个点")
                logger.info(f"使用容差: {tolerance:.6f}")
                
                # 验证面积变化
                area_change = abs(polygon.area - simplified.area) / polygon.area * 100
                logger.info(f"面积变化: {area_change:.2f}%")
                
                return simplified_coords
            
            return []
            
        except Exception as e:
            logger.error(f"简化多边形失败: {str(e)}", exc_info=True)
            return []
    
    def _find_optimal_tolerance(self, polygon, target_points=10, max_iterations=20):
        """
        使用二分查找找到合适的容差值，使简化后的点数接近目标值
        
        Args:
            polygon: Shapely多边形对象
            target_points: 目标点数
            max_iterations: 最大迭代次数
            
        Returns:
            float: 最优容差值
        """
        low_tol = 0.00001
        high_tol = 0.01
        best_tolerance = low_tol
        
        for iteration in range(max_iterations):
            mid_tol = (low_tol + high_tol) / 2
            simplified = polygon.simplify(tolerance=mid_tol, preserve_topology=True)
            point_count = len(simplified.exterior.coords) - 1  # 减去闭合点
            
            logger.debug(f"迭代 {iteration + 1}: 容差={mid_tol:.6f}, 点数={point_count}")
            
            if point_count == target_points:
                return mid_tol
            elif point_count > target_points:
                low_tol = mid_tol
                best_tolerance = mid_tol
            else:
                high_tol = mid_tol
            
            # 如果容差范围已经很小，返回当前结果
            if high_tol - low_tol < 0.000001:
                return best_tolerance
        
        return best_tolerance
    
    def simplify_multiple_polygons(self, polygons_data_list):
        """
        简化多个图斑的多边形
        
        Args:
            polygons_data_list: 多个图斑的rings数据列表
            
        Returns:
            list: 所有简化后的顶点列表
        """
        all_points = []
        
        for idx, rings_data in enumerate(polygons_data_list):
            logger.info(f"简化第 {idx + 1} 个图斑")
            simplified_points = self.simplify_rings(rings_data)
            if simplified_points:
                all_points.extend(simplified_points)
        
        logger.info(f"总共简化得到 {len(all_points)} 个航点")
        return all_points