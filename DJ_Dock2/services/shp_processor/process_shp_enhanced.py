import geopandas as gpd
import numpy as np
from shapely.geometry import Polygon, box, Point, LineString, MultiPoint, MultiPolygon
from shapely.ops import unary_union
import matplotlib
matplotlib.use('Agg')  # 使用非GUI后端，避免在非主线程崩溃
import matplotlib.pyplot as plt
import math
import urllib.parse
import webbrowser
from rtree import index
import pyproj
from pyproj import CRS, Transformer
from sklearn.cluster import KMeans
import pandas as pd
import os
import shutil
import uuid
try:
    import qrcode
    QRCODE_INSTALLED = True
except ImportError:
    QRCODE_INSTALLED = False
from .kmz_generator import KMZGeneratorService
from .calculate_ground_coverage import calculate_ground_coverage

# --- 全局路径定义 ---
# 获取脚本文件所在的绝对路径，确保所有输出文件都在脚本旁边
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# --- 坐标系转换常量 (WGS-84 <-> GCJ-02) ---
# 定义椭球体参数
x_pi = 3.14159265358979324 * 3000.0 / 180.0
pi = 3.1415926535897932384626  # π
a = 6378245.0  # 克拉索夫斯基椭球体长半轴
ee = 0.00669342162296594323  # 扁率

# 设置matplotlib支持中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial Unicode MS', 'Microsoft YaHei', 'SimSun', 'sans-serif']
plt.rcParams['axes.unicode_minus'] = False  # 解决负号显示问题
plt.rcParams['font.family'] = 'sans-serif'  # 使用无衬线字体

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

def wgs84_to_gcj02(lng, lat):
    """
    WGS-84 to GCJ-02 (火星坐标系)
    :param lng: WGS-84经度
    :param lat: WGS-84纬度
    :return: (GCJ-02经度, GCJ-02纬度)
    """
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

def generate_qr_code(text, filename):
    """生成并保存二维码图像"""
    if not QRCODE_INSTALLED:
        # 如果没有安装qrcode库，则跳过
        return
    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(text)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        img.save(filename)
        print(f"  二维码已保存至: {filename}")
    except Exception as e:
        print(f"  生成二维码失败: {e}")

def read_shp_file(file_path):
    """读取SHP文件中的面矢量"""
    print(f"读取SHP文件: {file_path}")
    gdf = gpd.read_file(file_path)
    
    # 打印坐标系信息
    crs = gdf.crs
    print(f"SHP文件坐标系: {crs}")
    
    return gdf

def generate_minimum_bounding_rectangles(gdf):
    """为每个图斑生成最小外包矩形"""
    print("为每个图斑生成最小外包矩形...")
    gdf['mbr'] = gdf.geometry.apply(lambda geom: box(*geom.bounds))
    return gdf

def create_grid(gdf, cell_size_km=5):
    """
    创建网格，同时满足以下条件：
    1. 每个外包矩形完全位于一个网格内
    2. 同一网格内任意两个外包矩形距离不超过指定距离(默认5公里)
    3. 每个网格尽量包含5-15个外包矩形
    4. 网格完全覆盖整个区域，不留空白
    """
    print("开始创建分区均衡且完全覆盖的网格...")
    
    if 'mbr' not in gdf.columns:
        gdf = generate_minimum_bounding_rectangles(gdf)
    
    if gdf.empty:
        print("警告: 输入的GeoDataFrame为空，无法创建网格。")
        return gpd.GeoDataFrame({'geometry': [], 'center': [], 'mbr_count': []}, crs=gdf.crs)

    # --- 步骤 1: 使用DBSCAN基于距离限制进行初步聚类 ---
    from sklearn.cluster import DBSCAN, KMeans
    import pyproj
    from pyproj import CRS
    from scipy.spatial.distance import pdist, squareform
    
    # 获取外包矩形中心点
    mbr_centers = np.array([p.centroid.coords[0] for p in gdf['mbr']])
    
    # 设置DBSCAN参数，eps为最大距离，单位与坐标系统一致
    max_distance = cell_size_km * 1000  # 将km转为m
    print(f"设置聚类最大距离阈值为: {max_distance}米")
    
    # 检查坐标系，确保我们可以正确计算距离
    is_geographic = False
    if gdf.crs:
        try:
            is_geographic = gdf.crs.is_geographic
        except:
            is_geographic = CRS.from_user_input(gdf.crs).is_geographic
    
    # 如果是地理坐标系(如WGS84)，使用Haversine距离而不是欧几里德距离
    if is_geographic:
        print("检测到地理坐标系(经纬度)，将使用Haversine距离计算...")
        
        # 定义Haversine距离函数
        def haversine_distance(p1, p2):
            # 地球半径（米）
            R = 6371000
            # 经度和纬度转换为弧度
            lon1, lat1 = np.radians(p1)
            lon2, lat2 = np.radians(p2)
            # Haversine公式
            dlon = lon2 - lon1
            dlat = lat2 - lat1
            a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
            c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
            distance = R * c
            return distance
        
        # 计算点之间的距离矩阵
        n_points = len(mbr_centers)
        distance_matrix = np.zeros((n_points, n_points))
        for i in range(n_points):
            for j in range(i+1, n_points):
                # 注意坐标系可能是[lon, lat]或[lat, lon]，需要确认
                # 这里假设是[lon, lat]
                dist = haversine_distance(mbr_centers[i], mbr_centers[j])
                distance_matrix[i, j] = dist
                distance_matrix[j, i] = dist
        
        # 使用预计算的距离矩阵进行DBSCAN聚类
        dbscan = DBSCAN(eps=max_distance, min_samples=1, metric='precomputed')
        pre_clusters = dbscan.fit_predict(distance_matrix)
        
        print("使用Haversine距离进行DBSCAN聚类完成。")
    else:
        # 如果是投影坐标系，直接使用欧几里德距离
        print("检测到投影坐标系，将使用欧几里德距离计算...")
        dbscan = DBSCAN(eps=max_distance, min_samples=1)
        pre_clusters = dbscan.fit_predict(mbr_centers)
        print("使用欧几里德距离进行DBSCAN聚类完成。")
    
    # 处理噪声点(-1)，将其分配为新的独立聚类
    if -1 in pre_clusters:
        max_pre_cluster = pre_clusters.max()
        next_cluster_id = max_pre_cluster + 1
        
        for i in range(len(pre_clusters)):
            if pre_clusters[i] == -1:
                pre_clusters[i] = next_cluster_id
                next_cluster_id += 1
        
        print(f"处理了 {next_cluster_id - max_pre_cluster - 1} 个超出距离限制的点，将它们分配为独立聚类。")
    
    # --- 步骤 2: 基于飞行距离对聚类进行优化细分 ---
    # 目标：充分利用20公里续航，同时保持5km距离限制
    final_clusters = np.zeros_like(pre_clusters)
    next_cluster_id = 0
    
    # 设置最大飞行距离（米）- 留出安全余量
    MAX_FLIGHT_DISTANCE = 18000  # 18公里，为20公里续航留2公里安全余量
    
    print(f"\n优化聚类以充分利用续航能力...")
    print(f"目标：每个聚类飞行距离接近但不超过 {MAX_FLIGHT_DISTANCE/1000:.1f}公里")
    
    # 遍历每个初步聚类
    for cluster_id in np.unique(pre_clusters):
        cluster_indices = np.where(pre_clusters == cluster_id)[0]
        cluster_size = len(cluster_indices)
        cluster_points = mbr_centers[cluster_indices]
        
        # 估算该聚类的飞行距离（使用TSP近似）
        def estimate_flight_distance(points):
            """估算访问所有点的飞行距离（简化TSP）"""
            if len(points) <= 1:
                return 0
            # 使用最近邻算法估算总距离
            total_dist = 0
            visited = [0]
            unvisited = set(range(1, len(points)))
            current = 0
            while unvisited:
                distances = np.linalg.norm(points[list(unvisited)] - points[current], axis=1)
                nearest_idx = np.argmin(distances)
                nearest = list(unvisited)[nearest_idx]
                total_dist += distances[nearest_idx]
                visited.append(nearest)
                unvisited.remove(nearest)
                current = nearest
            return total_dist
        
        estimated_distance = estimate_flight_distance(cluster_points)
        
        # 如果是地理坐标系，需要转换为实际距离（米）
        if is_geographic:
            # 粗略转换：1度约等于111km
            estimated_distance = estimated_distance * 111000
        
        print(f"聚类 {cluster_id}: {cluster_size}个图斑, 估算飞行距离: {estimated_distance:.0f}米")
        
        # 判断是否需要细分
        if estimated_distance > MAX_FLIGHT_DISTANCE:
            # 需要细分：计算需要分成几个子聚类
            sub_clusters_count = max(2, int(np.ceil(estimated_distance / MAX_FLIGHT_DISTANCE)))
            print(f"  -> 飞行距离超过限制，将细分为 {sub_clusters_count} 个子聚类")
            
            sub_points = mbr_centers[cluster_indices]
            
            # 使用KMeans进行细分
            kmeans = KMeans(n_clusters=sub_clusters_count, random_state=42, n_init=10)
            sub_clusters = kmeans.fit_predict(sub_points)
            
            # 将子聚类ID映射到全局ID
            for i, idx in enumerate(cluster_indices):
                final_clusters[idx] = next_cluster_id + sub_clusters[i]
            
            # 验证每个子聚类的飞行距离
            for sub_id in range(sub_clusters_count):
                sub_indices = [cluster_indices[i] for i in range(len(cluster_indices)) if sub_clusters[i] == sub_id]
                if sub_indices:
                    sub_points_check = mbr_centers[sub_indices]
                    sub_distance = estimate_flight_distance(sub_points_check)
                    if is_geographic:
                        sub_distance = sub_distance * 111000
                    print(f"     子聚类 {next_cluster_id + sub_id}: {len(sub_indices)}个图斑, 估算距离: {sub_distance:.0f}米")
            
            next_cluster_id += sub_clusters_count
        else:
            # 不需要细分，保持原样
            print(f"  -> 飞行距离在限制内，保持为单个聚类")
            for idx in cluster_indices:
                final_clusters[idx] = next_cluster_id
            next_cluster_id += 1
    
    # 为GeoDataFrame分配最终聚类ID
    gdf['cluster_id'] = final_clusters
    
    # 计算最终聚类数量
    n_clusters = len(np.unique(final_clusters))
    print(f"最终聚类数量为: {n_clusters}")
    
    # --- 步骤 3: 验证聚类结果，确保同一聚类内的点距离不超过阈值 ---
    from scipy.spatial import distance_matrix
    
    for cluster_id in np.unique(final_clusters):
        cluster_indices = np.where(final_clusters == cluster_id)[0]
        if len(cluster_indices) > 1:  # 只检查有多个点的聚类
            cluster_points = mbr_centers[cluster_indices]
            dist_matrix = distance_matrix(cluster_points, cluster_points)
            max_dist = np.max(dist_matrix[dist_matrix < np.inf])
            if max_dist > max_distance:
                print(f"警告: 聚类{cluster_id}内部最大距离为{max_dist:.0f}米，超过了{max_distance}米阈值")
    
    # --- 步骤 4: 为每个聚类创建核心作业网格 ---
    core_grids = []
    grid_mbr_counts = []
    for cluster_id in range(int(n_clusters)):
        cluster_gdf = gdf[gdf['cluster_id'] == cluster_id]
        if cluster_gdf.empty:
            continue
        
        # 使用凸包来创建一个紧密包裹所有MBR的网格
        cluster_mbrs_union = unary_union(cluster_gdf['mbr'].tolist())
        core_grid = cluster_mbrs_union.convex_hull
        
        core_grids.append(core_grid)
        grid_mbr_counts.append(len(cluster_gdf))

    # --- 步骤 5: 填充空白区域，确保完全覆盖 ---
    filler_grids = []
    total_bounds_geom = box(*gdf.total_bounds)
    
    if core_grids:
        all_core_geom = unary_union(core_grids)
        gap_geom = total_bounds_geom.difference(all_core_geom)
        
        if not gap_geom.is_empty:
            if isinstance(gap_geom, MultiPolygon):
                filler_grids.extend(list(gap_geom.geoms))
            else:
                filler_grids.append(gap_geom)
    else:
        # 如果没有任何核心网格 (例如，输入为空)，则整个区域都是空白
        filler_grids.append(total_bounds_geom)

    # --- 步骤 6: 合并核心网格和填充网格，创建最终的GeoDataFrame ---
    final_geoms = core_grids + filler_grids
    final_mbr_counts = grid_mbr_counts + [0] * len(filler_grids)
    
    cell_centers = [g.centroid for g in final_geoms]

    grid_gdf = gpd.GeoDataFrame({
        'geometry': final_geoms,
        'center': cell_centers,
        'mbr_count': final_mbr_counts
    }, crs=gdf.crs)
    grid_gdf['id'] = range(len(grid_gdf))
    grid_gdf['area_km2'] = grid_gdf.geometry.area / 1e6

    print(f"网格创建完成。总计 {len(grid_gdf)} 个网格。")
    print(f"其中 {len(core_grids)} 个是核心作业网格, {len(filler_grids)} 个是空白填充网格。")
    if grid_mbr_counts:
        print(f"核心网格包含的外包矩形数量 - 最小: {min(grid_mbr_counts)}, 最大: {max(grid_mbr_counts)}, 平均: {np.mean(grid_mbr_counts):.1f}")

    return grid_gdf

def find_polygons_in_cell(gdf, cell):
    """查找网格内的所有图斑"""
    # 使用 intersects 确保与网格边界接触的图斑也被选中
    return gdf[gdf.geometry.intersects(cell)]

def find_shortest_path(points_to_visit):
    """
    使用最近邻算法寻找访问一系列点的最短路径，并固定第一个点为起点。
    这是一种经典的旅行商问题(TSP)的启发式解法。
    """
    if len(points_to_visit) <= 1:
        return points_to_visit

    # 将Shapely Point对象转换为numpy数组以便进行快速的距离计算
    coords = np.array([p.coords[0] for p in points_to_visit])
    
    num_points = len(coords)
    path_indices = [0]  # 固定从第一个点（网格中心）开始
    unvisited_indices = set(range(1, num_points))
    
    current_idx = 0
    while unvisited_indices:
        # 计算当前点到所有未访问点的距离
        distances = np.linalg.norm(coords[list(unvisited_indices)] - coords[current_idx], axis=1)
        
        # 在未访问点中找到最近点的索引
        nearest_local_idx = np.argmin(distances)
        nearest_global_idx = list(unvisited_indices)[nearest_local_idx]
        
        # 将最近的点添加到路径中，并从"未访问"集合中移除
        path_indices.append(nearest_global_idx)
        unvisited_indices.remove(nearest_global_idx)
        current_idx = nearest_global_idx
        
    # 按计算出的最优顺序返回原始的Point对象列表
    return [points_to_visit[i] for i in path_indices]

def generate_path_for_cell(gdf, cell, grid_center, cell_id, max_path_length=5000):
    """
    为一个网格生成最短航线。
    航线从网格中心点开始，访问该网格内所有外包矩形的中心点。
    """
    # 查找网格内的图斑
    cell_polygons_gdf = find_polygons_in_cell(gdf, cell)
    
    if cell_polygons_gdf.empty:
        return []
    
    # 获取该网格内所有外包矩形的中心点
    mbr_centers = [mbr.centroid for mbr in cell_polygons_gdf['mbr']]
    
    # 将网格中心点作为航线的起点，所有外包矩形中心点作为途经点
    points_to_visit = [grid_center] + mbr_centers
    
    # 至少需要两个点（起点和一个目标点）才能构成航线
    if len(points_to_visit) < 2:
        return []
        
    # 计算最短访问路径
    ordered_points = find_shortest_path(points_to_visit)
    
    # 从有序点列表创建一条完整的航线
    route = LineString(ordered_points)
    
    # 如果计算出的航线总长度超过设定的最大值，打印警告
    if route.length > max_path_length:
        print(f"  警告: 网格 {cell_id} 的最短航线长度 ({route.length:.0f}米) 已超出建议的最大长度 ({max_path_length}米)。")

    # 返回包含一条完整航线的列表
    return [route]

def transform_point_to_wgs84(point, source_crs):
    """将点坐标从源坐标系转换为WGS84经纬度"""
    try:
        # 如果已经是WGS84经纬度，则直接返回
        if source_crs.is_geographic:
            return point.x, point.y # 修正了潜在的bug，之前是(y, x)
            
        # 创建坐标转换器
        transformer = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)
        
        # 转换坐标
        lon, lat = transformer.transform(point.x, point.y)
        return lon, lat
    except Exception as e:
        print(f"坐标转换错误: {e}")
        # 如果无法转换，返回一个默认的北京坐标作为示例
        print("警告: 坐标转换失败，返回默认坐标(北京)，请手动修正")
        return 116.3975, 39.9086  # 北京天安门坐标

def generate_amap_uri(point, name="作业点", source_crs=None):
    """生成高德地图URI用于导航，起点设置为当前位置"""
    if source_crs is None:
        # 如果没有提供源坐标系，假设已经是WGS84经纬度
        lon_wgs, lat_wgs = point.x, point.y
    else:
        # 将点坐标从源坐标系转换为WGS84经纬度
        lon_wgs, lat_wgs = transform_point_to_wgs84(point, source_crs)
    
    # 将WGS84坐标转换为GCJ-02坐标，以适配高德地图
    lon_gcj, lat_gcj = wgs84_to_gcj02(lon_wgs, lat_wgs)
    
    # --- 为不同平台生成链接 ---
    # 1. 为移动端App生成专门的导航(navi)链接
    android_uri = f"androidamap://navi?sourceApplication=航线规划&poiname={urllib.parse.quote(name)}&lat={lat_gcj}&lon={lon_gcj}&dev=0&style=2"
    ios_uri = f"iosamap://navi?sourceApplication=航线规划&poiname={urllib.parse.quote(name)}&lat={lat_gcj}&lon={lon_gcj}&dev=0&style=2"
    
    # 2. 为网页和二维码生成更可靠、兼容性更好的标记(marker)链接
    #    这可以避免直接使用 /navigation 在PC网页端解析错误的bug
    web_uri = f"https://uri.amap.com/marker?position={lon_gcj},{lat_gcj}&name={urllib.parse.quote(name)}&src=航线规划&coordinate=gaode"
    
    return android_uri, ios_uri, web_uri, lon_gcj, lat_gcj

def export_navigation_links(grid_gdf, qr_code_dir, output_filename="navigation_links.txt", run_id=None):
    """
    导出所有网格中心点的导航链接和经纬度到文本文件，并生成导航二维码。
    
    Args:
        grid_gdf: 网格GeoDataFrame
        qr_code_dir: 保存二维码的目录路径
        output_filename: 输出文本文件名
        run_id: 运行ID，用于生成唯一的文件名
        
    Returns:
        输出文件路径
    """
    # 确保二维码目录存在
    os.makedirs(qr_code_dir, exist_ok=True)
    
    # 如果提供了运行ID，在文件名前添加前缀
    if run_id:
        base_name, ext = os.path.splitext(output_filename)
        output_filename = f"{run_id}{base_name}{ext}"
    
    # 确保输出文件路径是绝对的
    output_filepath = os.path.join(SCRIPT_DIR, output_filename)
    with open(output_filepath, 'w', encoding='utf-8') as f:
        f.write("网格ID,X坐标(原始),Y坐标(原始),经度(GCJ02),纬度(GCJ02),安卓版链接,iOS版链接,网页版(二维码)链接,网格面积(km²),包含外包矩形数量\n")
        for idx, row in grid_gdf.iterrows():
            cell_id = row.id
            center = row.center
            area = row.area_km2
            mbr_count = row.mbr_count
            android_uri, ios_uri, web_uri, lon, lat = generate_amap_uri(center, f"网格{cell_id}", grid_gdf.crs)
            f.write(f"{cell_id},{center.x},{center.y},{lon},{lat},{android_uri},{ios_uri},{web_uri},{area:.2f},{mbr_count}\n")
            
            # 打印到控制台，方便用户直接查看
            print(f"网格{cell_id} 中心点 - 经度(GCJ02): {lon:.6f}, 纬度(GCJ02): {lat:.6f}, 面积: {area:.2f}km², 外包矩形数: {mbr_count}")
            
            # 只为核心作业网格生成二维码和打印链接
            if mbr_count > 0:
                print(f"  网页/二维码链接 (在地图上标记位置): {web_uri}")
                # 生成二维码，添加run_id前缀
                if QRCODE_INSTALLED:
                    prefix = f"{run_id}" if run_id else ""
                    qr_filename = os.path.join(qr_code_dir, f"{prefix}grid{cell_id}nav_qr.png")
                    generate_qr_code(web_uri, qr_filename)

    print(f"\n已将导航链接和经纬度信息导出至: {output_filepath}")
    if QRCODE_INSTALLED:
        print(f"导航二维码已保存至 '{qr_code_dir}' 文件夹中。")
    return output_filepath

def verify_coordinate_conversion(grid_gdf, test_grid_id=0):
    """
    测试并打印指定网格ID的坐标转换全过程，以供验证。
    """
    print("\n" + "="*50)
    print("--- 坐标转换过程验证 ---")
    
    # 查找第一个核心作业网格进行测试
    core_grids = grid_gdf[grid_gdf['mbr_count'] > 0]
    if core_grids.empty:
        print("没有找到核心作业网格，无法进行坐标转换测试。")
        print("="*50 + "\n")
        return
        
    test_row = core_grids.iloc[0]
    test_grid_id = test_row.id
    center_point = test_row.center
    source_crs = grid_gdf.crs
    
    print(f"测试对象: 第一个核心作业网格 (网格ID {test_grid_id})")
    print(f"1. 原始投影坐标 (源坐标系: {source_crs.name})")
    print(f"   - X: {center_point.x:.6f}")
    print(f"   - Y: {center_point.y:.6f}")
    
    # 转换为 WGS-84
    lon_wgs, lat_wgs = transform_point_to_wgs84(center_point, source_crs)
    print(f"\n2. 转换为国际标准坐标 (WGS-84)")
    print(f"   - 经度 (Longitude): {lon_wgs:.6f}")
    print(f"   - 纬度 (Latitude):  {lat_wgs:.6f}")
    
    # 转换为 GCJ-02
    lon_gcj, lat_gcj = wgs84_to_gcj02(lon_wgs, lat_wgs)
    print(f"\n3. 转换为高德地图坐标 (GCJ-02 '火星坐标系')")
    print(f"   - 经度 (Longitude): {lon_gcj:.6f}")
    print(f"   - 纬度 (Latitude):  {lat_gcj:.6f}")
    
    print("\n请将第3步的GCJ-02坐标与高德地图API或坐标拾取工具中的坐标进行比对。")
    print("="*50 + "\n")

def generate_bow_path_for_mbr(mbr, source_crs, kmz_service):
    """
    为单个大型MBR生成弓形航线
    """
    # 获取原始边界
    minx, miny, maxx, maxy = mbr.bounds
    
    # 如果是地理坐标系，转换为UTM投影坐标系以正确计算尺寸
    if source_crs.is_geographic:
        # 获取中心点经度来确定UTM区带
        center_lon = mbr.centroid.x
        utm_zone = int((center_lon + 180) / 6) + 1
        # 对于北半球使用北带，南半球使用南带
        north_or_south = 'north' if mbr.centroid.y >= 0 else 'south'
        # 创建UTM投影坐标系
        utm_crs_str = f"+proj=utm +zone={utm_zone} +{north_or_south} +datum=WGS84 +units=m +no_defs"
        try:
            utm_crs = pyproj.CRS.from_string(utm_crs_str)
            print(f"      -> 转换为UTM投影坐标系: {utm_crs_str}")
            
            # 创建坐标转换器
            transformer = pyproj.Transformer.from_crs(source_crs, utm_crs, always_xy=True)
            
            # 转换边界点坐标
            minx_proj, miny_proj = transformer.transform(minx, miny)
            maxx_proj, maxy_proj = transformer.transform(maxx, maxy)
            
            # 使用转换后的坐标
            mbr_width_m = maxx_proj - minx_proj
            mbr_height_m = maxy_proj - miny_proj
        except Exception as e:
            print(f"      -> 警告: 坐标转换失败: {e}，使用粗略估算")
            # 失败时使用粗略估算
            mbr_width_m = (maxx - minx) * 111000  # 粗略估算：1度经度约111km
            mbr_height_m = (maxy - miny) * 111000  # 粗略估算：1度纬度约111km
    else:
        mbr_width_m = maxx - minx
        mbr_height_m = maxy - miny
    
    print(f"      -> 图斑尺寸: {mbr_width_m:.1f}m x {mbr_height_m:.1f}m")

    # 确定扫描方向（沿较长边）和覆盖宽度
    if mbr_width_m >= mbr_height_m:
        # 扫描方向为水平，飞行路线为垂直之字形
        # 定义扫描线的两个端点（在MBR宽度中点），添加轻微偏差避免完全水平
        mid_y = (miny + maxy) / 2
        p1_proj = Point(minx, mid_y)
        p2_proj = Point(maxx, mid_y + 0.0001)  # 添加轻微的纬度差异
        # 覆盖宽度为MBR的高度
        coverage_width_m = mbr_height_m
    else:
        # 扫描方向为垂直，飞行路线为水平之字形
        # 定义扫描线的两个端点（在MBR高度中点），添加轻微偏差避免完全垂直
        mid_x = (minx + maxx) / 2
        p1_proj = Point(mid_x, miny)
        p2_proj = Point(mid_x + 0.0001, maxy)  # 添加轻微的经度差异
        # 覆盖宽度为MBR的宽度
        coverage_width_m = mbr_width_m
        
    # 将定义扫描线的点转换为WGS84坐标
    lon1, lat1 = transform_point_to_wgs84(p1_proj, source_crs)
    lon2, lat2 = transform_point_to_wgs84(p2_proj, source_crs)
    
    # 计算图斑中相隔最远的两点的距离
    # 获取四个角点
    corners = [
        Point(minx, miny),  # 左下角
        Point(minx, maxy),  # 左上角
        Point(maxx, miny),  # 右下角
        Point(maxx, maxy)   # 右上角
    ]
    
    # 转换所有角点到WGS84坐标系
    corners_wgs84 = []
    for corner in corners:
        lon, lat = transform_point_to_wgs84(corner, source_crs)
        corners_wgs84.append((lon, lat))
    
    # 计算所有角点对之间的最大距离
    max_distance = 0
    for i in range(len(corners_wgs84)):
        for j in range(i+1, len(corners_wgs84)):
            lon1_corner, lat1_corner = corners_wgs84[i]
            lon2_corner, lat2_corner = corners_wgs84[j]
            dist = kmz_service.get_distance(lon1_corner, lat1_corner, lon2_corner, lat2_corner)
            max_distance = max(max_distance, dist)
    
    print(f"      -> 图斑最大对角线距离: {max_distance:.1f}米")
    
    # coordinate_processing的 'width' 参数是中心线到单边的距离
    # 使用最大距离的一半作为width参数，确保能完全覆盖图斑
    width_param = max_distance / 2
    print(f"      -> 动态计算width值: {width_param:.1f}米")
    
    # 调用KMZ生成服务中的函数来计算航点
    waypoints = kmz_service.coordinate_processing(lon1, lat1, lon2, lat2, width=width_param)
    return waypoints

def generate_kmz_for_grid(grid_row, all_polygons_gdf, kmz_service, run_id):
    """
    为单个网格生成一个完整的KMZ航线文件。
    
    Args:
        grid_row: 网格行数据
        all_polygons_gdf: 包含所有图斑的GeoDataFrame
        kmz_service: KMZ生成服务实例
        run_id: 运行ID，用于生成唯一的文件名
        
    Returns:
        生成的KMZ文件路径
    """
    cell_id = grid_row.id
    grid_center = grid_row.center
    grid_geom = grid_row.geometry
    
    # 1. 找到此网格内的所有图斑及其MBR
    polygons_in_grid = find_polygons_in_cell(all_polygons_gdf, grid_geom)
    if polygons_in_grid.empty:
        # This case should not be reached if called correctly on core grids
        return None

    # 2. 准备MBR信息并确定访问顺序
    mbr_info = []
    for _, row in polygons_in_grid.iterrows():
        mbr_geom = row['mbr']
        mbr_center = mbr_geom.centroid
        mbr_info.append({'geom': mbr_geom, 'center': mbr_center})

    # 要访问的点列表，从网格中心开始
    points_to_visit = [grid_center] + [info['center'] for info in mbr_info]
    
    # 使用最短路径算法排序
    ordered_points = find_shortest_path(points_to_visit)
    
    # 创建一个从点坐标到MBR几何体的映射，以便按顺序检索MBR
    center_to_mbr_map = {info['center'].coords[0]: info['geom'] for info in mbr_info}
    
    # 第一个点是网格中心，我们从第二个点开始处理MBR
    ordered_mbrs_to_visit = [center_to_mbr_map[p.coords[0]] for p in ordered_points[1:]]

    # 3. 按顺序为每个MBR生成航点
    grid_total_waypoints = []
    source_crs = all_polygons_gdf.crs
    
    print(f"  为网格 {cell_id} 中的 {len(ordered_mbrs_to_visit)} 个外包矩形生成航点...")
    print(f"  ---- 图斑尺寸详情 ----")

    # 确定合适的投影坐标系
    # 如果是地理坐标系，设置UTM投影坐标系
    if source_crs.is_geographic:
        # 获取中心点经度来确定UTM区带
        center_lon = grid_geom.centroid.x
        utm_zone = int((center_lon + 180) / 6) + 1
        # 对于北半球使用北带，南半球使用南带
        north_or_south = 'north' if grid_geom.centroid.y >= 0 else 'south'
        # 创建UTM投影坐标系
        utm_crs_str = f"+proj=utm +zone={utm_zone} +{north_or_south} +datum=WGS84 +units=m +no_defs"
        try:
            utm_crs = pyproj.CRS.from_string(utm_crs_str)
            print(f"  将地理坐标系转换为投影坐标系: {utm_crs_str}")
            
            # 创建坐标转换器
            transformer = pyproj.Transformer.from_crs(source_crs, utm_crs, always_xy=True)
        except Exception as e:
            print(f"  警告: 创建坐标转换器失败: {e}")
            transformer = None
    else:
        # 已经是投影坐标系，不需要转换
        utm_crs = source_crs
        transformer = None

    for i, mbr in enumerate(ordered_mbrs_to_visit):
        # 4. 分类MBR是大还是小
        minx, miny, maxx, maxy = mbr.bounds
        
        # 如果需要，将MBR边界点转换为投影坐标系再计算尺寸
        if source_crs.is_geographic and transformer:
            try:
                # 使用pyproj转换坐标
                minx_proj, miny_proj = transformer.transform(minx, miny)
                maxx_proj, maxy_proj = transformer.transform(maxx, maxy)
                
                # 使用转换后的坐标计算尺寸
                mbr_width = maxx_proj - minx_proj
                mbr_height = maxy_proj - miny_proj
            except Exception as e:
                print(f"    警告: 坐标转换失败: {e}")
                # 失败时使用粗略估算
                mbr_width = (maxx - minx) * 111000  # 粗略估算：1度经度约111km
                mbr_height = (maxy - miny) * 111000  # 粗略估算：1度纬度约111km
        else:
            # 如果不是地理坐标系或者转换器创建失败，使用粗略估算
            if source_crs.is_geographic:
                mbr_width = (maxx - minx) * 111000  # 粗略估算：1度经度约111km
                mbr_height = (maxy - miny) * 111000  # 粗略估算：1度纬度约111km
            else:
                mbr_width = maxx - minx
                mbr_height = maxy - miny
        
        # 添加详细的尺寸输出
        print(f"    MBR {i+1} 尺寸: {mbr_width:.1f}m x {mbr_height:.1f}m (最大边:{max(mbr_width, mbr_height):.1f}m, 最小边:{min(mbr_width, mbr_height):.1f}m)")
        
        # 获取无人机成像范围
        try:
            from .calculate_ground_coverage import calculate_ground_coverage
            params_120m = {
                'flight_height': 135,  # 飞行高度135米
                'image_width_px': 5280,  # 图像宽度5280像素
                'image_height_px': 3956,  # 图像高度3956像素
                'focal_length_equiv': 24,  # 等效焦距24mm
                'sensor_type': '4/3'  # 4/3英寸传感器
            }
            result_0 = calculate_ground_coverage(**params_120m)
            ground_width = result_0['ground_width_m']
            ground_height = result_0['ground_height_m']
            print(f"    【调试】飞行高度: {params_120m['flight_height']}米, 成像范围: {ground_width:.1f}m x {ground_height:.1f}m")
            print(f"    无人机成像范围: {ground_width:.1f}m x {ground_height:.1f}m")
            
            # 使用无人机成像范围来判断图斑大小
            # 如果图斑的宽度和高度都小于无人机成像范围，则为小图斑
            is_small = (mbr_width <= ground_width and mbr_height <= ground_height)
            print(f"    判断依据: 图斑尺寸({mbr_width:.1f}m x {mbr_height:.1f}m) {'<=' if is_small else '>'} 成像范围({ground_width:.1f}m x {ground_height:.1f}m)")
        except Exception as e:
            print(f"    警告: 获取无人机成像范围失败: {e}，使用默认判断条件")
            # 失败时使用原有判断条件
            is_small = (max(mbr_width, mbr_height) <= 140 and min(mbr_width, mbr_height) <= 100)
        
        if is_small:
            # 5a. 小图斑: 航点为其中心点
            center_proj = mbr.centroid
            lon, lat = transform_point_to_wgs84(center_proj, source_crs)
            grid_total_waypoints.append(f"{lon},{lat}")
            print(f"    - MBR {i+1}: 小图斑, 添加中心点。")
        else:
            # 5b. 大图斑: 生成弓形航线
            print(f"    - MBR {i+1}: 大图斑 (尺寸 {mbr_width:.1f}m x {mbr_height:.1f}m), 生成弓形航线...")
            bow_path_waypoints = generate_bow_path_for_mbr(mbr, source_crs, kmz_service)
            if bow_path_waypoints:
                grid_total_waypoints.extend(bow_path_waypoints)
                print(f"      -> 生成了 {len(bow_path_waypoints)} 个航点。")
            else:
                print(f"      -> 警告: 未能为该大图斑生成航点。")

    # 6. 如果有航点，则生成KMZ文件
    if not grid_total_waypoints:
        print(f"  网格 {cell_id} 未能生成任何有效航点，跳过KMZ文件。")
        return None

    route_name = f"Grid {cell_id} Route"
    kml_content = kmz_service.generate_kml(grid_total_waypoints, route_name)
    wpml_content = kmz_service.generate_wpml(grid_total_waypoints)
    
    # 文件名和路径，添加run_id前缀，避免使用下划线
    filename = f"{run_id}grid{cell_id}wayline.kmz"
    # 直接使用kmz_service内部的output_dir，在process_shp函数中设置
    kmz_path = os.path.join(kmz_service.output_dir, filename)
    
    # 调用保存和压缩方法
    kmz_service.save_and_zip_files(kml_content, wpml_content, filename)
    
    print(f"  成功为网格 {cell_id} 生成KMZ文件: {filename}")
    return kmz_path

def process_shp(shp_file_path, kmz_output_dir=None, grid_size_km=5, max_path_length=5000, run_id=None):
    """处理SHP文件，生成航线规划相关文件"""
    # 如果未提供运行ID，生成一个新的
    if run_id is None:
        run_id = f"shp{uuid.uuid4().hex[:8]}"
    
    print(f"开始处理SHP文件: {shp_file_path}, 运行ID: {run_id}")
    
    # --- 步骤 1: 读取和预处理SHP数据 ---
    gdf = read_shp_file(shp_file_path)
    print(f"成功读取 {len(gdf)} 个面要素")
    
    # 生成最小外包矩形
    gdf = generate_minimum_bounding_rectangles(gdf)
    print(f"已为 {len(gdf)} 个图斑生成最小外包矩形")
    
    # --- 步骤 2: 创建作业网格 ---
    grid_gdf = create_grid(gdf, cell_size_km=grid_size_km)
    
    # --- 步骤 3: 为每个核心网格生成KMZ航线文件 ---
    print("\n--- 开始生成KMZ航线文件 ---")
    
    # 设置KMZ输出目录
    if kmz_output_dir is None:
        # 如果未提供kmz_output_dir，使用当前目录
        kmz_output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kmz_output")
    os.makedirs(kmz_output_dir, exist_ok=True)
    
    kmz_service = KMZGeneratorService(output_dir=kmz_output_dir)
    
    # 为每个核心网格生成KMZ文件
    for _, row in grid_gdf.iterrows():
        if row['mbr_count'] > 0:
            print(f"\n处理核心网格 {row.id} (包含 {row['mbr_count']} 个外包矩形)...")
            kmz_path = generate_kmz_for_grid(row, gdf, kmz_service, run_id)
    
    print("\n--- KMZ航线文件生成完成 ---")
    
    # --- 步骤 4: 准备简化的访问路径用于可视化 ---
    all_paths = []
    for idx, row in grid_gdf.iterrows():
        cell = row.geometry
        cell_id = row.id
        mbr_count = row.mbr_count
        
        if mbr_count > 0:
            # 为网格内的图斑生成航线
            paths = generate_path_for_cell(gdf, cell, row.center, cell_id, max_path_length)
            if paths:
                all_paths.extend(paths)
    
    # 创建航线GeoDataFrame
    if all_paths:
        paths_gdf = gpd.GeoDataFrame({'geometry': all_paths}, crs=gdf.crs)
        paths_gdf['id'] = range(len(paths_gdf))
    else:
        print("警告: 未生成任何用于可视化的航线")
        paths_gdf = gpd.GeoDataFrame({'geometry': [], 'id': []}, crs=gdf.crs)
    
    # --- 步骤 5: 生成规划图 ---
    # 获取根目录路径
    app_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # 创建地图保存路径
    planning_map_path = os.path.join(app_root, "static", "results", "maps", f"{run_id}route_planning.png")
    planning_map_dir = os.path.dirname(planning_map_path)
    os.makedirs(planning_map_dir, exist_ok=True)
    
    print(f"\n--- 生成规划总览图 ---")
    
    try:
        fig, ax = plt.subplots(figsize=(12, 12))
        
        # 绘制SHP图斑及其MBR
        gdf.boundary.plot(ax=ax, color='red', linewidth=1, label='原始图斑边界')
        gdf['mbr'].boundary.plot(ax=ax, color='orange', linewidth=1, linestyle='--', label='最小外包矩形')
        
        # 绘制网格
        grid_gdf.boundary.plot(ax=ax, color='blue', linewidth=2, label='规划网格')
        
        # 绘制规划路径
        if not paths_gdf.empty:
            paths_gdf.plot(ax=ax, color='green', linewidth=1.5, label='简化规划路径')
            
        # 为网格添加ID标签
        for idx, row in grid_gdf.iterrows():
            if row.mbr_count > 0:  # 只为非空网格添加标签
                centroid = row.geometry.centroid
                ax.text(centroid.x, centroid.y, str(row.id),
                        fontsize=12, ha='center', va='center',
                        bbox=dict(facecolor='white', alpha=0.6, edgecolor='none', boxstyle='round,pad=0.3'))
        
        # 设置图例和标题
        ax.legend(loc='upper right')
        ax.set_title(f'图斑航线规划 (运行ID: {run_id})', fontsize=14)
        
        # 保存图像
        plt.savefig(planning_map_path, dpi=200, bbox_inches='tight')
        plt.close(fig)
        print(f"规划总览图已保存至: {planning_map_path}")
    except Exception as e:
        print(f"生成规划总览图时出错: {e}")
    
    # --- 步骤 6: 生成导航二维码 ---
    qr_output_dir = os.path.join(app_root, "static", "results", "qr_codes")
    os.makedirs(qr_output_dir, exist_ok=True)
    
    print(f"\n--- 生成导航二维码 ---")
    export_navigation_links(grid_gdf, qr_output_dir, run_id=run_id)
    
    return gdf, grid_gdf, paths_gdf

if __name__ == "__main__":
    import sys
    
    # 当直接运行时，在脚本旁边创建 'output' 文件夹
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
    DEFAULT_OUTPUT_DIR = os.path.join(SCRIPT_DIR, "output")

    # 方法1：通过命令行参数指定SHP文件路径
    if len(sys.argv) > 1:
        shp_file_arg = sys.argv[1]
        grid_size_arg = 5
        max_path_len_arg = 5000
        
        if len(sys.argv) > 2:
            grid_size_arg = float(sys.argv[2])
        
        if len(sys.argv) > 3:
            max_path_len_arg = float(sys.argv[3])
        
        process_shp(shp_file_arg, kmz_output_dir=DEFAULT_OUTPUT_DIR, grid_size_km=grid_size_arg, max_path_length=max_path_len_arg)
    else:
        # 方法2：在这里直接指定SHP文件路径
        shp_file_hardcoded = "D:/624/clip/Export_Output_2.shp"  # 修改为您自己的SHP文件路径
        if not os.path.exists(shp_file_hardcoded):
             print(f"错误: 硬编码的SHP文件路径不存在: {shp_file_hardcoded}")
             print("请通过命令行参数提供SHP文件路径, 或修改脚本中的 `shp_file_hardcoded` 变量。")
        else:
            grid_size_hardcoded = 5
            max_path_len_hardcoded = 5000
            
            process_shp(shp_file_hardcoded, kmz_output_dir=DEFAULT_OUTPUT_DIR, grid_size_km=grid_size_hardcoded, max_path_length=max_path_len_hardcoded)