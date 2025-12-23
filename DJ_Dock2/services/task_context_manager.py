#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务上下文管理器
管理当前执行的航线任务信息,用于照片匹配
"""

import logging
import threading
from typing import Dict, List, Optional, Tuple
import math

logger = logging.getLogger(__name__)


class TaskContextManager:
    """任务上下文管理器 - 单例模式"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if not hasattr(self, 'initialized'):
            self.current_task = None
            self._data_lock = threading.RLock()  # 数据访问锁，使用RLock支持递归锁定
            self.initialized = True
            logger.info("✅ 任务上下文管理器初始化完成")
    
    def set_task_context(self, run_id: str, clusters: List[Dict]):
        """
        设置当前任务上下文
        
        Args:
            run_id: 运行ID
            clusters: 聚类数据列表,每个聚类包含多个图版和航点信息
        """
        with self._data_lock:  # 线程安全：写入时加锁
            try:
                logger.info("=" * 80)
                logger.info(f"📋 [任务上下文] 开始设置任务上下文")
                logger.info(f"   run_id: {run_id}")
                logger.info(f"   聚类数量: {len(clusters)}")
                
                # 构建任务上下文数据结构
                task_context = {
                    "run_id": run_id,
                    "clusters": {}
                }
                
                for cluster in clusters:
                    cluster_id = cluster.get('cluster_id')
                    waypoints = cluster.get('waypoints', [])
                    tasks = cluster.get('tasks', [])
                    
                    logger.info(f"\n   🔹 处理聚类 {cluster_id}:")
                    logger.info(f"      - 图版数量: {len(tasks)}")
                    logger.info(f"      - 航点数量: {len(waypoints)}")
                    
                    # 为每个聚类建立图版映射
                    cluster_data = {
                        "plots": {}
                    }
                    
                    # 从tasks中提取图版信息
                    for task_idx, task in enumerate(tasks, 1):
                        spot_code = task.get('spotCode')
                        center = task.get('center', [0, 0])
                        
                        logger.info(f"\n      📍 图版 {task_idx}/{len(tasks)}:")
                        logger.info(f"         spotCode: {spot_code}")
                        logger.info(f"         center: [{center[0]:.6f}, {center[1]:.6f}]")
                        
                        if not spot_code:
                            logger.warning(f"         ⚠️ 缺少spotCode，跳过此图版")
                            continue
                        
                        # 找到属于该图版的所有航点
                        plot_waypoints = []
                        for idx, wp in enumerate(waypoints):
                            # 🔥 优先使用spotCode匹配（最可靠）
                            if wp.get('spotCode') == spot_code:
                                plot_waypoints.append({
                                    'index': idx,
                                    'lng': wp.get('lng'),
                                    'lat': wp.get('lat')
                                })
                                logger.debug(f"         ✓ 航点{idx}: [{wp.get('lng'):.6f}, {wp.get('lat'):.6f}] (spotCode匹配)")
                            # 如果没有spotCode，fallback到center匹配（向后兼容）
                            elif not wp.get('spotCode'):
                                wp_center = wp.get('center')
                                if wp_center and self._is_same_point(wp_center, center):
                                    plot_waypoints.append({
                                        'index': idx,
                                        'lng': wp.get('lng'),
                                        'lat': wp.get('lat')
                                    })
                                    logger.debug(f"         ✓ 航点{idx}: [{wp.get('lng'):.6f}, {wp.get('lat'):.6f}] (center匹配)")
                        
                        cluster_data['plots'][spot_code] = {
                            'center': center,
                            'waypoints': plot_waypoints
                        }
                        
                        logger.info(f"         ✅ 匹配到 {len(plot_waypoints)} 个航点")
                    
                    task_context['clusters'][str(cluster_id)] = cluster_data
                
                self.current_task = task_context
                
                # 统计信息
                total_plots = sum(len(c['plots']) for c in task_context['clusters'].values())
                total_waypoints = sum(
                    len(plot['waypoints']) 
                    for cluster in task_context['clusters'].values() 
                    for plot in cluster['plots'].values()
                )
                
                logger.info(f"\n{'='*80}")
                logger.info(f"✅ [任务上下文] 设置完成")
                logger.info(f"   📊 统计信息:")
                logger.info(f"      - 总聚类数: {len(task_context['clusters'])}")
                logger.info(f"      - 总图版数: {total_plots}")
                logger.info(f"      - 总航点数: {total_waypoints}")
                logger.info(f"   🎯 照片接收服务现在可以开始匹配照片")
                logger.info("=" * 80)
                
            except Exception as e:
                logger.error(f"❌ 设置任务上下文失败: {e}", exc_info=True)
    
    def _is_same_point(self, point1, point2, tolerance: float = 0.0001) -> bool:
        """
        判断两个坐标点是否相同(在容差范围内)
        支持列表和元组格式，容差放宽到约11米
        
        Args:
            point1: 第一个点 [lng, lat] 或 (lng, lat)
            point2: 第二个点 [lng, lat] 或 (lng, lat)
            tolerance: 容差值（默认0.0001度，约11米）
            
        Returns:
            bool: 是否相同
        """
        # 转换为列表（如果是元组）
        if isinstance(point1, tuple):
            point1 = list(point1)
        if isinstance(point2, tuple):
            point2 = list(point2)
        
        if not point1 or not point2 or len(point1) < 2 or len(point2) < 2:
            return False
        
        # 放宽容差，从0.000001（约0.11米）增加到0.0001（约11米）
        # 这样可以容忍精度差异和轻微的坐标偏移
        return abs(point1[0] - point2[0]) < tolerance and abs(point1[1] - point2[1]) < tolerance
    
    def match_photo(self, latitude: float, longitude: float) -> Optional[Dict]:
        """
        根据照片GPS坐标匹配图版和航点（直接匹配最近航点）
        
        策略：直接在所有航点中找到最近的航点，该航点所属的图斑就是照片所属的图斑
        优点：避免了因图斑形状不规则导致的分类错误
        
        Args:
            latitude: 纬度
            longitude: 经度
            
        Returns:
            匹配结果字典,包含spot_code, cluster_id, waypoint_index, distance等
            如果未匹配返回None
        """
        with self._data_lock:  # 线程安全：读取时加锁
            logger.info("=" * 80)
            logger.info(f"📸 [照片匹配] 开始匹配照片")
            logger.info(f"   GPS坐标: ({latitude:.6f}, {longitude:.6f})")
            
            if not self.current_task:
                logger.error("❌ [照片匹配] 当前没有活动任务上下文！")
                logger.error("   请先生成航线并建立任务上下文")
                logger.info("=" * 80)
                return None
            
            if latitude == 0.0 and longitude == 0.0:
                logger.warning("⚠️ [照片匹配] GPS坐标无效 (0.0, 0.0)")
                logger.info("=" * 80)
                return None
            
            try:
                # 直接在所有航点中找到最近的航点
                logger.info(f"\n   🔍 在所有航点中查找最近的航点")
                
                min_distance = float('inf')
                matched_cluster_id = None
                matched_spot_code = None
                matched_waypoint_index = None
                matched_waypoint_coords = None
                matched_plot_center = None
                
                total_waypoint_count = 0
                plot_count = 0
                
                # 遍历所有聚类、图版和航点
                for cluster_id, cluster_data in self.current_task['clusters'].items():
                    for spot_code, plot_data in cluster_data['plots'].items():
                        plot_count += 1
                        center = plot_data['center']
                        waypoints = plot_data['waypoints']
                        
                        if not waypoints:
                            logger.debug(f"      图版 {spot_code}: 无航点，跳过")
                            continue
                        
                        # 遍历该图版的所有航点
                        for waypoint in waypoints:
                            total_waypoint_count += 1
                            distance = self._haversine_distance(
                                latitude, longitude,
                                waypoint['lat'], waypoint['lng']
                            )
                            
                            logger.debug(f"      图版 {spot_code}, 航点{waypoint['index']}: 距离 {distance:.1f}m")
                            
                            # 找到最近的航点
                            if distance < min_distance:
                                min_distance = distance
                                matched_cluster_id = cluster_id
                                matched_spot_code = spot_code
                                matched_waypoint_index = waypoint['index']
                                matched_waypoint_coords = (waypoint['lng'], waypoint['lat'])
                                matched_plot_center = center
                
                logger.info(f"      检查了 {plot_count} 个图版，{total_waypoint_count} 个航点")
                
                if not matched_spot_code:
                    logger.error("❌ [照片匹配] 未找到匹配的航点")
                    logger.info("=" * 80)
                    return None
                
                # 计算到图版中心的距离（用于日志）
                plot_center_distance = self._haversine_distance(
                    latitude, longitude,
                    matched_plot_center[1], matched_plot_center[0]
                )
                
                logger.info(f"   ✅ 匹配完成:")
                logger.info(f"      匹配图版: {matched_spot_code}")
                logger.info(f"      聚类ID: {matched_cluster_id}")
                logger.info(f"      匹配航点: {matched_waypoint_index}")
                logger.info(f"      航点坐标: [{matched_waypoint_coords[0]:.6f}, {matched_waypoint_coords[1]:.6f}]")
                logger.info(f"      距离航点: {min_distance:.1f}m")
                logger.info(f"      图版中心: [{matched_plot_center[0]:.6f}, {matched_plot_center[1]:.6f}]")
                logger.info(f"      距离图版中心: {plot_center_distance:.1f}m")
                
                # 判断是否在阈值范围内
                threshold = 50.0  # 50米阈值
                is_within_threshold = min_distance <= threshold
                
                logger.info(f"\n   📏 距离判断:")
                logger.info(f"      阈值: {threshold}m")
                logger.info(f"      实际距离: {min_distance:.1f}m")
                logger.info(f"      是否在阈值内: {'✅ 是' if is_within_threshold else '⚠️ 否'}")
                
                if not is_within_threshold:
                    logger.warning(f"   ⚠️ 照片距离航点较远，可能不是该航点拍摄的")
                
                result = {
                    'matched': True,
                    'spot_code': matched_spot_code,
                    'cluster_id': matched_cluster_id,
                    'waypoint_index': matched_waypoint_index,
                    'distance': min_distance,
                    'within_threshold': is_within_threshold,
                    'plot_center_distance': plot_center_distance
                }
                
                logger.info(f"\n{'='*80}")
                logger.info(f"✅ [照片匹配] 匹配成功")
                logger.info(f"   📋 匹配结果:")
                logger.info(f"      spotCode: {matched_spot_code}")
                logger.info(f"      聚类ID: {matched_cluster_id}")
                logger.info(f"      航点索引: {matched_waypoint_index}")
                logger.info(f"      距离航点: {min_distance:.1f}m")
                logger.info(f"      距离图版中心: {plot_center_distance:.1f}m")
                logger.info(f"   💾 照片将保存到: uploaded_photos/{matched_spot_code}/")
                logger.info("=" * 80)
                
                return result
                
            except Exception as e:
                logger.error(f"❌ 照片匹配失败: {e}", exc_info=True)
                return None
    
    def _haversine_distance(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """
        使用Haversine公式计算两点间距离(米)
        
        Args:
            lat1, lon1: 第一个点的纬度和经度
            lat2, lon2: 第二个点的纬度和经度
            
        Returns:
            float: 距离(米)
        """
        R = 6371000  # 地球半径(米)
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = math.sin(delta_lat/2)**2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        distance = R * c
        return distance
    
    def get_current_task(self) -> Optional[Dict]:
        """获取当前任务上下文"""
        with self._data_lock:  # 线程安全：读取时加锁
            return self.current_task
    
    def clear_task_context(self):
        """清除当前任务上下文"""
        with self._data_lock:  # 线程安全：写入时加锁
            logger.info("🗑️ 清除任务上下文")
            self.current_task = None


# 创建全局单例实例
_task_context_manager = TaskContextManager()


def get_task_context_manager() -> TaskContextManager:
    """获取任务上下文管理器单例"""
    return _task_context_manager
