import math


def calculate_ground_coverage(flight_height, image_width_px, image_height_px,
                              focal_length_equiv=None, actual_focal_length=None,
                              sensor_type=None, sensor_width_mm=None, sensor_height_mm=None):
    """
    计算无人机航拍图像的实际地面覆盖尺寸

    参数:
    flight_height -- 飞行高度（米）
    image_width_px -- 图像宽度像素数
    image_height_px -- 图像高度像素数
    focal_length_equiv -- 等效焦距（毫米）[与35mm全画幅等效]
    actual_focal_length -- 实际焦距（毫米）
    sensor_type -- 传感器类型字符串（如'4/3', '1', 'APS-C'等）
    sensor_width_mm -- 传感器物理宽度（毫米）
    sensor_height_mm -- 传感器物理高度（毫米）

    返回:
    包含地面覆盖宽度、高度、GSD等信息的字典
    """
    # 预设传感器尺寸数据库（宽度, 高度，单位毫米）
    SENSOR_SIZES = {
        '1/2.3': (6.16, 4.62),  # 1/2.3英寸传感器
        '1': (13.2, 8.8),  # 1英寸传感器
        '4/3': (17.3, 13.0),  # 4/3英寸传感器
        'APS-C': (23.6, 15.6),  # APS-C传感器
        '35mm': (36, 24)  # 全画幅传感器
    }

    # 全画幅传感器对角线尺寸（毫米）
    FULL_FRAME_DIAGONAL = 43.3

    # 获取传感器物理尺寸
    if sensor_width_mm and sensor_height_mm:
        # 使用直接提供的传感器尺寸
        sensor_w = sensor_width_mm
        sensor_h = sensor_height_mm
    elif sensor_type in SENSOR_SIZES:
        # 从预设中获取传感器尺寸
        sensor_w, sensor_h = SENSOR_SIZES[sensor_type]
    else:
        raise ValueError("无法确定传感器尺寸！请提供有效的sensor_type或sensor_width_mm/sensor_height_mm")

    # 计算实际焦距
    if actual_focal_length:
        # 使用直接提供的实际焦距
        f_actual = actual_focal_length
    elif focal_length_equiv:
        # 根据等效焦距计算实际焦距
        # 计算当前传感器对角线尺寸
        sensor_diagonal = math.sqrt(sensor_w ** 2 + sensor_h ** 2)
        # 计算焦距转换系数
        f_actual = focal_length_equiv * (sensor_diagonal / FULL_FRAME_DIAGONAL)
    else:
        raise ValueError("无法确定焦距！请提供actual_focal_length或focal_length_equiv")

    # 计算实际地面覆盖尺寸（米）
    ground_width = (sensor_w * flight_height) / f_actual
    ground_height = (sensor_h * flight_height) / f_actual

    # 计算地面采样距离GSD（米/像素）
    gsd_w = (sensor_w * flight_height) / (f_actual * image_width_px)
    gsd_h = (sensor_h * flight_height) / (f_actual * image_height_px)

    # 返回计算结果
    return {
        'ground_width_m': round(ground_width, 2),
        'ground_height_m': round(ground_height, 2),
        'gsd_w_mpp': round(gsd_w, 5),  # 米/像素
        'gsd_h_mpp': round(gsd_h, 5),
        'actual_focal_length_mm': round(f_actual, 2)
    }


# 示例使用：DJI Matrice 3D 在100米高度拍摄
if __name__ == "__main__":
    # 输入参数
    params = {
        'flight_height': 100,  # 飞行高度100米
        'image_width_px': 5280,  # 图像宽度5280像素
        'image_height_px': 3956,  # 图像高度3956像素
        'focal_length_equiv': 24,  # 等效焦距24mm
        'sensor_type': '4/3'  # 4/3英寸传感器
    }

    # 计算地面覆盖
    result = calculate_ground_coverage(**params)

    # 打印结果
    print("=== 无人机航拍覆盖计算器 ===")
    print(f"飞行高度: {params['flight_height']} 米")
    print(f"传感器类型: {params['sensor_type']}")
    print(f"等效焦距: {params['focal_length_equiv']} mm")
    print(f"计算的实际焦距: {result['actual_focal_length_mm']} mm")
    print("\n计算结果:")
    print(f"地面覆盖宽度: {result['ground_width_m']} 米")
    print(f"地面覆盖高度: {result['ground_height_m']} 米")
    print(f"宽度方向GSD: {result['gsd_w_mpp']} 米/像素")
    print(f"高度方向GSD: {result['gsd_h_mpp']} 米/像素")
    print(f"覆盖区域面积: {round(result['ground_width_m'] * result['ground_height_m'], 2)} 平方米") 