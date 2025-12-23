import os
import zipfile
import uuid
import tempfile
from datetime import datetime
import math
import re
from .calculate_ground_coverage import calculate_ground_coverage


class KMZGeneratorService:
    # 地球半径（这里取的是平均半径）
    EARTH_RADIUS = 6.371229 * 1e6

    # 长半径a=6378137
    A = 6378137
    # 短半径b=6356752.3142
    B = 6356752.3142
    # 扁率f=1/298.2572236
    F = 1 / 298.2572236

    def __init__(self, output_dir=None):
        """初始化服务

        Args:
            output_dir: 生成的KMZ文件保存目录，默认为系统临时目录
        """
        self.output_dir = output_dir or tempfile.gettempdir()
        os.makedirs(self.output_dir, exist_ok=True)

    @staticmethod
    def get_radian(degree):
        """角度转弧度"""
        return degree * math.pi / 180.0

    @staticmethod
    def get_degree(radian):
        """弧度转角度"""
        return radian * 180 / math.pi

    @staticmethod
    def get_distance(lng1, lat1, lng2, lat2):
        """依据经纬度计算两点之间的距离"""
        rad_lat1 = KMZGeneratorService.get_radian(lat1)
        rad_lat2 = KMZGeneratorService.get_radian(lat2)
        a = rad_lat1 - rad_lat2  # 两点纬度差
        b = KMZGeneratorService.get_radian(lng1) - KMZGeneratorService.get_radian(lng2)  # 两点的经度差
        s = 2 * math.asin(math.sqrt(math.pow(math.sin(a / 2), 2) + math.cos(rad_lat1)
                                    * math.cos(rad_lat2) * math.pow(math.sin(b / 2), 2)))
        s = s * KMZGeneratorService.EARTH_RADIUS
        return s

    @staticmethod
    def computer_that_lon_lat(lon, lat, brng, dist):
        """通过一个点坐标计算另一点经纬度"""
        alpha1 = KMZGeneratorService.get_radian(brng)
        sin_alpha1 = math.sin(alpha1)
        cos_alpha1 = math.cos(alpha1)

        tan_u1 = (1 - KMZGeneratorService.F) * math.tan(KMZGeneratorService.get_radian(lat))
        cos_u1 = 1 / math.sqrt((1 + tan_u1 * tan_u1))
        sin_u1 = tan_u1 * cos_u1
        sigma1 = math.atan2(tan_u1, cos_alpha1)
        sin_alpha = cos_u1 * sin_alpha1
        cos_sq_alpha = 1 - sin_alpha * sin_alpha
        u_sq = cos_sq_alpha * (
                    KMZGeneratorService.A * KMZGeneratorService.A - KMZGeneratorService.B * KMZGeneratorService.B) / (
                           KMZGeneratorService.B * KMZGeneratorService.B)
        A_val = 1 + u_sq / 16384 * (4096 + u_sq * (-768 + u_sq * (320 - 175 * u_sq)))
        B_val = u_sq / 1024 * (256 + u_sq * (-128 + u_sq * (74 - 47 * u_sq)))

        cos2_sigma_m = 0
        sin_sigma = 0
        cos_sigma = 0
        sigma = dist / (KMZGeneratorService.B * A_val)
        sigma_p = 2 * math.pi
        while abs(sigma - sigma_p) > 1e-12:
            cos2_sigma_m = math.cos(2 * sigma1 + sigma)
            sin_sigma = math.sin(sigma)
            cos_sigma = math.cos(sigma)
            delta_sigma = B_val * sin_sigma * (
                        cos2_sigma_m + B_val / 4 * (cos_sigma * (-1 + 2 * cos2_sigma_m * cos2_sigma_m)
                                                    - B_val / 6 * cos2_sigma_m * (-3 + 4 * sin_sigma * sin_sigma) * (
                                                                -3 + 4 * cos2_sigma_m * cos2_sigma_m)))
            sigma_p = sigma
            sigma = dist / (KMZGeneratorService.B * A_val) + delta_sigma

        tmp = sin_u1 * sin_sigma - cos_u1 * cos_sigma * cos_alpha1
        lat2 = math.atan2(sin_u1 * cos_sigma + cos_u1 * sin_sigma * cos_alpha1,
                          (1 - KMZGeneratorService.F) * math.sqrt(sin_alpha * sin_alpha + tmp * tmp))
        lambda_val = math.atan2(sin_sigma * sin_alpha1, cos_u1 * cos_sigma - sin_u1 * sin_sigma * cos_alpha1)
        C = KMZGeneratorService.F / 16 * cos_sq_alpha * (4 + KMZGeneratorService.F * (4 - 3 * cos_sq_alpha))
        L = lambda_val - (1 - C) * KMZGeneratorService.F * sin_alpha * (
                    sigma + C * sin_sigma * (cos2_sigma_m + C * cos_sigma * (-1 + 2 * cos2_sigma_m * cos2_sigma_m)))
        # final bearing
        rev_az = math.atan2(sin_alpha, -tmp)

        coordinates = [lon + KMZGeneratorService.get_degree(L), KMZGeneratorService.get_degree(lat2)]
        return coordinates

    @staticmethod
    def coordinate_processing(lng1, lat1, lng2, lat2, width=None, interval=10, high=200, direction=True):
        """返回处理后的航点坐标的集合"""
        print(f"\n==== 开始处理图斑 ====")
        print(f"起点坐标: [{lng1}, {lat1}]")
        print(f"终点坐标: [{lng2}, {lat2}]")
        
        # 计算水平和垂直距离
        horizontal_distance = abs(lng1 - lng2)
        vertical_distance = abs(lat1 - lat2)
        print(f"水平距离: {horizontal_distance}")
        print(f"垂直距离: {vertical_distance}")

        shp_width = KMZGeneratorService.get_distance(lng1, lat1, lng2, lat2)    #计算图斑东西两侧的距离
        print(f"图斑宽度(两点间距离): {shp_width:.2f}米")
        
        # 将width设置为距离的二分之一（如果未指定）
        if width is None:
            width = shp_width / 2
            print(f"未指定width参数，自动计算为距离的一半: {width:.2f}米")
        else:
            print(f"指定的width参数: {width:.2f}米")

        # 根据覆盖度计算interval
        params_0 = {
            'flight_height': 135,  # 飞行高度120米
            'image_width_px': 5280,  # 图像宽度5280像素
            'image_height_px': 3956,  # 图像高度3956像素
            'focal_length_equiv': 24,  # 等效焦距24mm
            'sensor_type': '4/3'  # 4/3英寸传感器
        }
        result_0 = calculate_ground_coverage(**params_0)
        print(f"无人机成像宽度: {result_0['ground_width_m']:.2f}米")
        print(f"无人机成像高度: {result_0['ground_height_m']:.2f}米")

        # 判断图斑长宽是否小于无人机成像的实际长宽，如果小于的话，只需要拍一张照就行了
        # 使用图斑的实际宽度和估算的高度(width*2)与无人机成像范围比较
        if shp_width <= result_0['ground_width_m'] and (width * 2) <= result_0['ground_height_m']:
            print(f"【小图斑处理】图斑尺寸较小，使用单点航线")
            print(f"判断依据: 图斑宽度({shp_width:.2f}米) <= 成像宽度({result_0['ground_width_m']:.2f}米) 且 图斑高度({width * 2:.2f}米) <= 成像高度({result_0['ground_height_m']:.2f}米)")
            coordinate = KMZGeneratorService.computer_that_lon_lat(lng1,lat1,90,shp_width/2)
            coordinate_list = [coordinate]
            waypoints = [f"{lon},{lat}" for lon, lat in coordinate_list]
            print(f"生成单点航线: {waypoints}")
            return waypoints


        # 如果图斑东西距离小于南北距离
        if shp_width < width * 2:
            # 两点更接近垂线，生成水平的弓形航线
            direction = False
            print(f"【大图斑处理】生成水平弓形航线")
            print(f"判断条件: 图斑宽度({shp_width:.2f}米) < 南北距离({width * 2:.2f}米)")
        else:
            # 两点更接近水平线，生成竖直的弓形航线
            direction = True
            print(f"【大图斑处理】生成竖直弓形航线")
            print(f"判断条件: 图斑宽度({shp_width:.2f}米) >= 南北距离({width * 2:.2f}米)")

        # 两点间距离
        distance = KMZGeneratorService.get_distance(lng1, lat1, lng2, lat2)
        # 计算偏移角
        offset_angle = math.degrees(math.atan((lng1 - lng2) / (lat1 - lat2)))
        print(f"两点间距离: {distance:.2f}米")
        print(f"偏移角: {offset_angle:.2f}度")
        
        # 计算单边的航点数量
        division_num = 0
        one_coordinate_vo_list = []
        two_coordinate_vo_list = []
        coordinate_vos = []
        number = 0

        if direction:
            print(f"处理竖直弓形航线...")
            #根据覆盖度计算interval
            params_1 = {
                'flight_height': 135,  # 飞行高度100米
                'image_width_px': 5280,  # 图像宽度5280像素
                'image_height_px': 3956,  # 图像高度3956像素
                'focal_length_equiv': 24,  # 等效焦距24mm
                'sensor_type': '4/3'  # 4/3英寸传感器
            }
            result_1 = calculate_ground_coverage(**params_1)
            interval_1 = (1 - 0.7) * result_1['ground_height_m']   #计算实际的间隔,旁向重叠率
            print(f"计算旁向间隔: {interval_1:.2f}米 (重叠率70%)")

            #根据航向覆盖度
            chongdie_1 = (1 - 0.7) * result_1['ground_width_m']
            print(f"计算航向间隔: {chongdie_1:.2f}米 (重叠率70%)")

            # 长边
            division_num = int(math.ceil((width * 2) / interval_1)) + 1
            print(f"计算航点数量: {division_num} (宽度:{width*2:.2f}米 / 间隔:{interval_1:.2f}米 + 1)")
            
            one_coordinate_vo_list = []  # 上
            two_coordinate_vo_list = []  # 下
            middle_coordinate_vo_list_1 = []  # 保存中间的所有点
            coordinate_vos = []

            temp = division_num // 2
            print(f"单边航点数量: {temp}")
            
            # 处理点左边
            print(f"生成左侧航点...")
            for i in range(temp, -1, -1):
                # 上面左边
                left_coordinate = KMZGeneratorService.computer_that_lon_lat(lng2, lat2, -90 + offset_angle,
                                                                            i * interval_1)
                one_coordinate_vo_list.append(left_coordinate)

                if offset_angle > 0:
                    offset_angle_2 = -offset_angle
                else:
                    offset_angle_2 = offset_angle

                # 中间的距离,xhr增加
                middle_distance = shp_width
                # 计算需要多少个坐标
                number = round((middle_distance / chongdie_1) - 1)
                print(f"  左侧点{i}: 中间点数量={number} (距离:{middle_distance:.2f}米 / 间隔:{chongdie_1:.2f}米 - 1)")
                
                for j in range(1, number + 1):
                    middle_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate[0],
                                                                                     left_coordinate[1],
                                                                                     0 + offset_angle_2,
                                                                                     j * chongdie_1)
                    middle_coordinate_vo_list_1.append(middle_coordinate_vo)


                # 下面左边
                right_coordinate = KMZGeneratorService.computer_that_lon_lat(lng1, lat1, -90 + offset_angle,
                                                                             i * interval_1)
                two_coordinate_vo_list.append(right_coordinate)
            
            # 处理点右边
            print(f"生成右侧航点...")
            for i in range(1, temp + 1):
                # 上
                left_coordinate = KMZGeneratorService.computer_that_lon_lat(lng2, lat2, 90 + offset_angle, i * interval_1)
                one_coordinate_vo_list.append(left_coordinate)

                if offset_angle > 0:
                    offset_angle_2 = -offset_angle
                else:
                    offset_angle_2 = offset_angle

                # 中间的距离,xhr增加
                middle_distance = shp_width
                # 计算需要多少个坐标
                number = round((middle_distance / chongdie_1) - 1)
                print(f"  右侧点{i}: 中间点数量={number} (距离:{middle_distance:.2f}米 / 间隔:{chongdie_1:.2f}米 - 1)")
                
                for j in range(1, number + 1):
                    middle_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate[0],
                                                                                     left_coordinate[1],
                                                                                     0 + offset_angle_2,
                                                                                     j * chongdie_1)
                    middle_coordinate_vo_list_1.append(middle_coordinate_vo)


                # 下
                right_coordinate = KMZGeneratorService.computer_that_lon_lat(lng1, lat1, 90 + offset_angle,
                                                                             i * interval_1)
                two_coordinate_vo_list.append(right_coordinate)
            
            # 如果A点在上面则交换两个集合的数据
            if lat1 > lat2:
                print(f"A点在上方，交换上下航点列表")
                temp_list = one_coordinate_vo_list.copy()
                one_coordinate_vo_list = two_coordinate_vo_list.copy()
                two_coordinate_vo_list = temp_list
            
            # 点排序
            print(f"开始Z字形排序航点...")
            if offset_angle < 0:
                print(f"  偏移角为负，使用特定排序方式")
                flag = False
                for i in range(len(one_coordinate_vo_list)):
                    if flag:
                        # 从下往上
                        coordinate_vos.append(two_coordinate_vo_list[i])

                        if i % 2 != 0:
                            for m in range(number):
                                coordinate_vos.append(middle_coordinate_vo_list_1[i * number + m])


                        coordinate_vos.append(one_coordinate_vo_list[i])
                        flag = False
                    else:
                        # 从上往下
                        coordinate_vos.append(one_coordinate_vo_list[i])

                        if i % 2 == 0:
                            reversed_slice = middle_coordinate_vo_list_1[i * number : (i + 1) * number][::-1] #倒过来，即从左向右
                            for m in range(number):
                                coordinate_vos.append(reversed_slice[m])

                        coordinate_vos.append(two_coordinate_vo_list[i])
                        flag = True
            else:
                print(f"  偏移角为正，使用特定排序方式")
                flag = False
                for i in range(len(one_coordinate_vo_list)):
                    if flag:
                        # 从下往上
                        coordinate_vos.append(two_coordinate_vo_list[i])

                        if i % 2 != 0:
                            reversed_slice = middle_coordinate_vo_list_1[i * number: (i + 1) * number][
                                             ::-1]  # 倒过来，即从左向右
                            for m in range(number):
                                coordinate_vos.append(reversed_slice[m])

                        coordinate_vos.append(one_coordinate_vo_list[i])
                        flag = False
                    else:
                        # 从上往下
                        coordinate_vos.append(one_coordinate_vo_list[i])

                        if i % 2 == 0:
                            for m in range(number):
                                coordinate_vos.append(middle_coordinate_vo_list_1[i * number + m])

                        coordinate_vos.append(two_coordinate_vo_list[i])
                        flag = True
        else:
            print(f"处理水平弓形航线...")
            #根据覆盖度计算interval
            params = {
                'flight_height': 135,  # 飞行高度100米
                'image_width_px': 5280,  # 图像宽度5280像素
                'image_height_px': 3956,  # 图像高度3956像素
                'focal_length_equiv': 24,  # 等效焦距24mm
                'sensor_type': '4/3'  # 4/3英寸传感器
            }
            result = calculate_ground_coverage(**params)
            interval = (1 - 0.7) * result['ground_width_m']   #计算实际的间隔
            print(f"计算旁向间隔: {interval:.2f}米 (重叠率70%)")

            #根据航向覆盖度
            chongdie = (1 - 0.7) * result['ground_height_m']
            print(f"计算航向间隔: {chongdie:.2f}米 (重叠率70%)")

            # 短边
            division_num = int(math.ceil(distance / interval)) + 1
            print(f"计算航点数量: {division_num} (距离:{distance:.2f}米 / 间隔:{interval:.2f}米 + 1)")
            
            one_coordinate_vo_list = []  # 保存左侧的所有点
            two_coordinate_vo_list = []  # 保存右侧的所有点
            middle_coordinate_vo_list = [] # 保存中间的所有点
            coordinate_vos = []

            # 计算第一个点左边的坐标
            left_coordinate = KMZGeneratorService.computer_that_lon_lat(lng1, lat1, -90 + offset_angle, width)
            print(f"左侧起点: [{left_coordinate[0]}, {left_coordinate[1]}]")
            
            # 计算第一个点右边的坐标
            right_coordinate = KMZGeneratorService.computer_that_lon_lat(lng1, lat1, 90 + offset_angle, width)
            print(f"右侧起点: [{right_coordinate[0]}, {right_coordinate[1]}]")

            # 判断哪个点在上方
            if lat1 < lat2:  # A下B上
                print(f"A点在下方，B点在上方")
                # 计算出所有点并且进行左右分类
                for i in range(division_num):
                    # 左边
                    left_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate[0],
                                                                                   left_coordinate[1], 0 + offset_angle,
                                                                                   i * interval)
                    one_coordinate_vo_list.append(left_coordinate_vo)


                    #中间的距离,xhr增加
                    middle_distance = width * 2
                    #计算需要多少个坐标
                    number = round((middle_distance / chongdie) - 1)
                    print(f"  点{i}: 中间点数量={number} (距离:{middle_distance:.2f}米 / 间隔:{chongdie:.2f}米 - 1)")
                    
                    for j in range(1, number+1):
                        middle_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate_vo[0],
                                                                                       left_coordinate_vo[1], 90 + offset_angle,
                                                                                       j * chongdie)
                        middle_coordinate_vo_list.append(middle_coordinate_vo)


                    # 右边
                    right_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(right_coordinate[0],
                                                                                    right_coordinate[1],
                                                                                    0 + offset_angle, i * interval)
                    two_coordinate_vo_list.append(right_coordinate_vo)


            else:  # A上B下
                print(f"A点在上方，B点在下方")
                for i in range(division_num):
                    # 左边
                    left_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate[0],
                                                                                   left_coordinate[1],
                                                                                   180 + offset_angle, i * interval)
                    one_coordinate_vo_list.append(left_coordinate_vo)


                    #中间的距离,xhr增加
                    middle_distance = width * 2
                    #计算需要多少个坐标
                    number = round((middle_distance / chongdie) - 1)
                    print(f"  点{i}: 中间点数量={number} (距离:{middle_distance:.2f}米 / 间隔:{chongdie:.2f}米 - 1)")
                    
                    for j in range(1, number+1):
                        middle_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate_vo[0],
                                                                                       left_coordinate_vo[1], 90 + offset_angle,
                                                                                       j * chongdie)
                        middle_coordinate_vo_list.append(middle_coordinate_vo)


                    # 右边
                    right_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(right_coordinate[0],
                                                                                    right_coordinate[1],
                                                                                    180 + offset_angle, i * interval)
                    two_coordinate_vo_list.append(right_coordinate_vo)
            
            # 点排序
            print(f"开始Z字形排序航点...")
            flag = False
            for i in range(len(one_coordinate_vo_list)):
                if flag:
                    # 从右往左
                    coordinate_vos.append(two_coordinate_vo_list[i])

                    if i % 2 != 0:
                        reversed_slice = middle_coordinate_vo_list[i * number : (i + 1) * number][::-1] #倒过来，即从北向南
                        for m in range(number):
                            coordinate_vos.append(reversed_slice[m])


                    coordinate_vos.append(one_coordinate_vo_list[i])
                    flag = False
                else:
                    # 从左往右
                    coordinate_vos.append(one_coordinate_vo_list[i])

                    if i % 2 == 0:
                        for m in range(number):
                            coordinate_vos.append(middle_coordinate_vo_list[i*number + m])


                    coordinate_vos.append(two_coordinate_vo_list[i])
                    flag = True

        waypoints = [f"{lon},{lat}" for lon, lat in coordinate_vos]
        print(f"生成航点总数: {len(waypoints)}")
        print(f"==== 图斑处理完成 ====\n")
        return waypoints

    @staticmethod
    def haversine_distance(lon1, lat1, lon2, lat2):
        """计算两个经纬度点之间的球面距离（Haversine公式）"""
        R = 6371000  # 地球半径（米）
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c

    @staticmethod
    def calculate_heading_to_center(waypoint_lon, waypoint_lat, center_lon, center_lat):
        """
        计算从航点到图斑中心的朝向角度
        参考DP3.py的算法：从当前点指向中心点
        
        Args:
            waypoint_lon: 航点经度
            waypoint_lat: 航点纬度
            center_lon: 图斑中心经度
            center_lat: 图斑中心纬度
            
        Returns:
            float: 朝向角度（度），正北为0度，正东为90度，正南为180/-180度，正西为-90度
        """
        # 计算从航点到中心的向量
        dx = center_lon - waypoint_lon
        dy = center_lat - waypoint_lat
        
        # 计算角度（从正东方向起算，逆时针为正）
        angle_rad = math.atan2(dy, dx)
        angle_deg = math.degrees(angle_rad)
        
        # 转换为航向角度：正北为0度，顺时针为正
        # atan2返回的角度：正东为0度，逆时针为正
        # 需要转换为：正北为0度，顺时针为正
        # 公式：heading = 90 - angle_deg
        heading = 90 - angle_deg
        
        # 规范化到-180到180度范围
        if heading > 180:
            heading -= 360
        elif heading < -180:
            heading += 360
            
        return heading

    @staticmethod
    def generate_kml(waypoints, route_name="DefaultRoute"):
        # 生成template.kml内容
        kml = '<?xml version="1.0" encoding="UTF-8"?>\n'
        kml += '<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:wpml="http://www.dji.com/wpmz/1.0.2">\n'
        kml += '  <Document>\n'
        kml += f'    <name>{route_name}</name>\n'
        kml += '    <wpml:author>18288588848</wpml:author>\n'
        kml += f'    <wpml:createTime>{int(datetime.now().timestamp() * 1000)}</wpml:createTime>\n'
        kml += f'    <wpml:updateTime>{int(datetime.now().timestamp() * 1000)}</wpml:updateTime>\n'
        kml += '    <wpml:missionConfig>\n'
        kml += '      <wpml:flyToWaylineMode>safely</wpml:flyToWaylineMode>\n'
        kml += '      <wpml:finishAction>goHome</wpml:finishAction>\n'
        kml += '      <wpml:exitOnRCLost>goContinue</wpml:exitOnRCLost>\n'
        kml += '      <wpml:executeRCLostAction>goBack</wpml:executeRCLostAction>\n'
        kml += '      <wpml:takeOffSecurityHeight>20</wpml:takeOffSecurityHeight>\n'
        kml += '      <wpml:takeOffRefPoint>30.461494,114.616387,12.172894</wpml:takeOffRefPoint>\n'
        kml += '      <wpml:takeOffRefPointAGLHeight>0</wpml:takeOffRefPointAGLHeight>\n'
        kml += '      <wpml:globalTransitionalSpeed>15</wpml:globalTransitionalSpeed>\n'
        kml += '      <wpml:globalRTHHeight>135</wpml:globalRTHHeight>\n'
        kml += '      <wpml:droneInfo>\n'
        kml += '        <wpml:droneEnumValue>91</wpml:droneEnumValue>\n'
        kml += '        <wpml:droneSubEnumValue>0</wpml:droneSubEnumValue>\n'
        kml += '      </wpml:droneInfo>\n'
        kml += '      <wpml:waylineAvoidLimitAreaMode>0</wpml:waylineAvoidLimitAreaMode>\n'
        kml += '      <wpml:payloadInfo>\n'
        kml += '        <wpml:payloadEnumValue>80</wpml:payloadEnumValue>\n'
        kml += '        <wpml:payloadSubEnumValue>0</wpml:payloadSubEnumValue>\n'
        kml += '        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
        kml += '      </wpml:payloadInfo>\n'
        kml += '    </wpml:missionConfig>\n'
        kml += '    <Folder>\n'
        kml += '      <wpml:templateType>waypoint</wpml:templateType>\n'
        kml += '      <wpml:templateId>0</wpml:templateId>\n'
        kml += '      <wpml:waylineCoordinateSysParam>\n'
        kml += '        <wpml:coordinateMode>WGS84</wpml:coordinateMode>\n'
        kml += '        <wpml:heightMode>relativeToStartPoint</wpml:heightMode>\n'
        kml += '      </wpml:waylineCoordinateSysParam>\n'
        kml += '      <wpml:autoFlightSpeed>10</wpml:autoFlightSpeed>\n'
        kml += '      <wpml:globalHeight>135</wpml:globalHeight>\n'
        kml += '      <wpml:caliFlightEnable>0</wpml:caliFlightEnable>\n'
        kml += '      <wpml:gimbalPitchMode>manual</wpml:gimbalPitchMode>\n'
        kml += '      <wpml:globalWaypointHeadingParam>\n'
        kml += '        <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>\n'
        kml += '        <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>\n'
        kml += '        <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>\n'
        kml += '        <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>\n'
        kml += '        <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>\n'
        kml += '      </wpml:globalWaypointHeadingParam>\n'
        kml += '      <wpml:globalWaypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:globalWaypointTurnMode>\n'
        kml += '      <wpml:globalUseStraightLine>1</wpml:globalUseStraightLine>\n'

        for index, waypoint in enumerate(waypoints):
            print(f"\n🔍 [generate_kml] 处理航点 {index}")
            print(f"   waypoint类型: {type(waypoint)}")
            print(f"   waypoint值: {waypoint}")
            
            # 解析航点数据：支持字符串格式和字典格式
            if isinstance(waypoint, dict):
                waypoint_coords = waypoint.get('coords', waypoint)
                center_coords = waypoint.get('center', None)
                custom_heading = waypoint.get('customHeading', None)
                print(f"   字典格式 - coords: {waypoint_coords}, center: {center_coords}, customHeading: {custom_heading}")
            else:
                waypoint_coords = waypoint
                center_coords = None
                custom_heading = None
                print(f"   字符串格式 - coords: {waypoint_coords}")
            
            # 计算朝向角度：优先使用customHeading，其次使用图斑中心计算
            heading_angle = 0
            if custom_heading is not None:
                # 使用用户自定义的角度
                heading_angle = float(custom_heading)
                print(f"   ✅ 使用自定义角度: {heading_angle}°")
            elif center_coords:
                # 解析航点坐标
                wp_parts = waypoint_coords.strip().split(',')
                wp_lon, wp_lat = float(wp_parts[0]), float(wp_parts[1])
                center_lon, center_lat = center_coords
                print(f"   📍 计算朝向: 航点({wp_lon:.6f}, {wp_lat:.6f}) -> 中心({center_lon:.6f}, {center_lat:.6f})")
                
                # 计算朝向图斑中心的角度
                heading_angle = KMZGeneratorService.calculate_heading_to_center(
                    wp_lon, wp_lat, center_lon, center_lat
                )
                print(f"   ✅ 计算得到角度: {heading_angle:.3f}°")
            else:
                print(f"   ⚠️ 没有center也没有customHeading，使用默认角度0°")
            
            print(f"   最终heading_angle: {heading_angle:.3f}°")
            
            kml += '      <Placemark>\n'
            kml += '        <Point>\n'
            kml += '          <coordinates>\n'
            kml += f'            {waypoint_coords}\n'
            kml += '          </coordinates>\n'
            kml += '        </Point>\n'
            kml += f'        <wpml:index>{index}</wpml:index>\n'
            kml += '        <wpml:ellipsoidHeight>135</wpml:ellipsoidHeight>\n'
            kml += '        <wpml:height>135</wpml:height>\n'
            kml += '        <wpml:waypointSpeed>10</wpml:waypointSpeed>\n'
            kml += '        <wpml:waypointHeadingParam>\n'
            kml += '          <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>\n'
            kml += '          <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>\n'
            kml += '          <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>\n'
            kml += '          <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>\n'
            kml += '          <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>\n'
            kml += '        </wpml:waypointHeadingParam>\n'
            kml += '        <wpml:waypointTurnParam>\n'
            kml += '          <wpml:waypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:waypointTurnMode>\n'
            kml += '          <wpml:waypointTurnDampingDist>0.2</wpml:waypointTurnDampingDist>\n'
            kml += '        </wpml:waypointTurnParam>\n'
            kml += '        <wpml:useGlobalHeight>0</wpml:useGlobalHeight>\n'
            kml += '        <wpml:useGlobalSpeed>1</wpml:useGlobalSpeed>\n'
            kml += '        <wpml:useGlobalHeadingParam>1</wpml:useGlobalHeadingParam>\n'
            kml += '        <wpml:useGlobalTurnParam>1</wpml:useGlobalTurnParam>\n'
            kml += '        <wpml:useStraightLine>1</wpml:useStraightLine>\n'
            kml += '        <wpml:actionGroup>\n'
            kml += f'          <wpml:actionGroupId>{index}</wpml:actionGroupId>\n'
            kml += f'          <wpml:actionGroupStartIndex>{index}</wpml:actionGroupStartIndex>\n'
            kml += f'          <wpml:actionGroupEndIndex>{index}</wpml:actionGroupEndIndex>\n'
            kml += '          <wpml:actionGroupMode>sequence</wpml:actionGroupMode>\n'
            kml += '          <wpml:actionTrigger>\n'
            kml += '            <wpml:actionTriggerType>reachPoint</wpml:actionTriggerType>\n'
            kml += '          </wpml:actionTrigger>\n'
            kml += '          <wpml:action>\n'
            kml += '            <wpml:actionId>0</wpml:actionId>\n'
            kml += '            <wpml:actionActuatorFunc>rotateYaw</wpml:actionActuatorFunc>\n'
            kml += '            <wpml:actionActuatorFuncParam>\n'
            kml += f'              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>\n'
            kml += '              <wpml:aircraftPathMode>counterClockwise</wpml:aircraftPathMode>\n'
            kml += '            </wpml:actionActuatorFuncParam>\n'
            kml += '          </wpml:action>\n'
            kml += '          <wpml:action>\n'
            kml += '            <wpml:actionId>1</wpml:actionId>\n'
            kml += '            <wpml:actionActuatorFunc>gimbalRotate</wpml:actionActuatorFunc>\n'
            kml += '            <wpml:actionActuatorFuncParam>\n'
            kml += '              <wpml:gimbalHeadingYawBase>north</wpml:gimbalHeadingYawBase>\n'
            kml += '              <wpml:gimbalRotateMode>absoluteAngle</wpml:gimbalRotateMode>\n'
            kml += '              <wpml:gimbalPitchRotateEnable>1</wpml:gimbalPitchRotateEnable>\n'
            # Handle both string and dict waypoints
            pitch_angle = waypoint.get("pitchAngle", -45) if isinstance(waypoint, dict) else -45
            kml += f'              <wpml:gimbalPitchRotateAngle>{pitch_angle}</wpml:gimbalPitchRotateAngle>\n'
            kml += '              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>\n'
            kml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            kml += '              <wpml:gimbalYawRotateEnable>1</wpml:gimbalYawRotateEnable>\n'
            kml += f'              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>\n'
            kml += '              <wpml:gimbalRotateTimeEnable>0</wpml:gimbalRotateTimeEnable>\n'
            kml += '              <wpml:gimbalRotateTime>0</wpml:gimbalRotateTime>\n'
            kml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            kml += '            </wpml:actionActuatorFuncParam>\n'
            kml += '          </wpml:action>\n'
            kml += '          <wpml:action>\n'
            kml += '            <wpml:actionId>2</wpml:actionId>\n'
            kml += '            <wpml:actionActuatorFunc>zoom</wpml:actionActuatorFunc>\n'
            kml += '            <wpml:actionActuatorFuncParam>\n'
            kml += '              <wpml:focalLength>24</wpml:focalLength>\n'
            kml += '              <wpml:isUseFocalFactor>0</wpml:isUseFocalFactor>\n'
            kml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            kml += '            </wpml:actionActuatorFuncParam>\n'
            kml += '          </wpml:action>\n'
            # 新增 actionId 为 3 的动作 - orientedShoot（定向拍照）
            kml += '          <wpml:action>\n'
            kml += '            <wpml:actionId>3</wpml:actionId>\n'
            kml += '            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>\n'
            kml += '            <wpml:actionActuatorFuncParam>\n'
            kml += '              <wpml:gimbalPitchRotateAngle>-45.000</wpml:gimbalPitchRotateAngle>\n'
            kml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            kml += f'              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>\n'
            kml += '              <wpml:focusX>0</wpml:focusX>\n'
            kml += '              <wpml:focusY>0</wpml:focusY>\n'
            kml += '              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>\n'
            kml += '              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>\n'
            kml += '              <wpml:focalLength>24</wpml:focalLength>\n'
            kml += f'              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>\n'
            kml += '              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>\n'
            kml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            kml += '              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>\n'
            kml += '              <wpml:payloadLensIndex>visable</wpml:payloadLensIndex>\n'
            kml += '              <wpml:targetAngle>0</wpml:targetAngle>\n'
            action_uuid = str(uuid.uuid4())
            kml += f'              <wpml:actionUUID>{action_uuid}</wpml:actionUUID>\n'
            kml += '              <wpml:imageWidth>0</wpml:imageWidth>\n'
            kml += '              <wpml:imageHeight>0</wpml:imageHeight>\n'
            kml += '              <wpml:AFPos>0</wpml:AFPos>\n'
            kml += '              <wpml:gimbalPort>0</wpml:gimbalPort>\n'
            kml += '              <wpml:orientedCameraType>80</wpml:orientedCameraType>\n'
            oriented_file_path = str(uuid.uuid4())
            kml += f'              <wpml:orientedFilePath>{oriented_file_path}</wpml:orientedFilePath>\n'
            kml += '              <wpml:orientedFileMD5/>\n'
            kml += '              <wpml:orientedFileSize>0</wpml:orientedFileSize>\n'
            kml += '              <wpml:orientedPhotoMode>normalPhoto</wpml:orientedPhotoMode>\n'
            kml += '            </wpml:actionActuatorFuncParam>\n'
            kml += '          </wpml:action>\n'
            kml += '        </wpml:actionGroup>\n'
            kml += '        <wpml:isRisky>0</wpml:isRisky>\n'
            kml += '      </Placemark>\n'

        kml += '      <wpml:payloadParam>\n'
        kml += '        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
        kml += '        <wpml:focusMode>firstPoint</wpml:focusMode>\n'
        kml += '        <wpml:meteringMode>average</wpml:meteringMode>\n'
        kml += '        <wpml:returnMode>singleReturnFirst</wpml:returnMode>\n'
        kml += '        <wpml:samplingRate>240000</wpml:samplingRate>\n'
        kml += '        <wpml:scanningMode>repetitive</wpml:scanningMode>\n'
        kml += '        <wpml:imageFormat>visable</wpml:imageFormat>\n'
        kml += '      </wpml:payloadParam>\n'
        kml += '    </Folder>\n'
        kml += '  </Document>\n'
        kml += '</kml>'
        return kml

    @staticmethod
    def generate_wpml(waypoints):
        # 生成waylines.wpml内容
        total_distance = 0.0
        coords = []
        for wp in waypoints:
            # 解析航点数据：支持字符串格式和字典格式
            if isinstance(wp, dict):
                waypoint_coords = wp.get('coords', wp)
            else:
                waypoint_coords = wp
            
            parts = waypoint_coords.strip().split(',')
            if len(parts) != 2:
                raise ValueError(f"无效的经纬度格式: {waypoint_coords}")
            lon, lat = map(float, parts)
            coords.append((lon, lat))
        for i in range(len(coords) - 1):
            lon1, lat1 = coords[i]
            lon2, lat2 = coords[i + 1]
            total_distance += KMZGeneratorService.haversine_distance(lon1, lat1, lon2, lat2)

        takeoff_time = 10.0
        landing_time = 5.0
        flight_time = total_distance / 10.0
        total_duration = takeoff_time + flight_time + landing_time

        wpml = '<?xml version="1.0" encoding="UTF-8"?>\n'
        wpml += '<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:wpml="http://www.dji.com/wpmz/1.0.2">\n'
        wpml += '  <Document>\n'
        wpml += '    <wpml:missionConfig>\n'
        wpml += '      <wpml:flyToWaylineMode>safely</wpml:flyToWaylineMode>\n'
        wpml += '      <wpml:finishAction>goHome</wpml:finishAction>\n'
        wpml += '      <wpml:exitOnRCLost>goContinue</wpml:exitOnRCLost>\n'
        wpml += '      <wpml:executeRCLostAction>goBack</wpml:executeRCLostAction>\n'
        wpml += '      <wpml:takeOffSecurityHeight>20</wpml:takeOffSecurityHeight>\n'
        wpml += '      <wpml:globalTransitionalSpeed>15</wpml:globalTransitionalSpeed>\n'
        wpml += '      <wpml:globalRTHHeight>135</wpml:globalRTHHeight>\n'
        wpml += '      <wpml:droneInfo>\n'
        wpml += '        <wpml:droneEnumValue>91</wpml:droneEnumValue>\n'
        wpml += '        <wpml:droneSubEnumValue>0</wpml:droneSubEnumValue>\n'
        wpml += '      </wpml:droneInfo>\n'
        wpml += '      <wpml:waylineAvoidLimitAreaMode>0</wpml:waylineAvoidLimitAreaMode>\n'
        wpml += '      <wpml:payloadInfo>\n'
        wpml += '        <wpml:payloadEnumValue>80</wpml:payloadEnumValue>\n'
        wpml += '        <wpml:payloadSubEnumValue>0</wpml:payloadSubEnumValue>\n'
        wpml += '        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
        wpml += '      </wpml:payloadInfo>\n'
        wpml += '    </wpml:missionConfig>\n'
        wpml += '    <Folder>\n'
        wpml += '      <wpml:templateId>0</wpml:templateId>\n'
        wpml += '      <wpml:executeHeightMode>relativeToStartPoint</wpml:executeHeightMode>\n'
        wpml += '      <wpml:waylineId>0</wpml:waylineId>\n'
        wpml += f'      <wpml:distance>{total_distance:.12f}</wpml:distance>\n'
        wpml += f'      <wpml:duration>{total_duration:.12f}</wpml:duration>\n'
        wpml += '      <wpml:autoFlightSpeed>10</wpml:autoFlightSpeed>\n'

        # 生成航点
        for index, waypoint in enumerate(waypoints):
            # 解析航点数据：支持字符串格式和字典格式
            if isinstance(waypoint, dict):
                waypoint_coords = waypoint.get('coords', waypoint)
                center_coords = waypoint.get('center', None)
                custom_heading = waypoint.get('customHeading', None)
            else:
                waypoint_coords = waypoint
                center_coords = None
                custom_heading = None
            
            # 计算朝向角度：优先使用customHeading，其次使用图斑中心计算
            heading_angle = 0
            if custom_heading is not None:
                # 使用用户自定义的角度
                heading_angle = float(custom_heading)
            elif center_coords:
                # 解析航点坐标
                wp_parts = waypoint_coords.strip().split(',')
                wp_lon, wp_lat = float(wp_parts[0]), float(wp_parts[1])
                center_lon, center_lat = center_coords
                
                # 计算朝向图斑中心的角度
                heading_angle = KMZGeneratorService.calculate_heading_to_center(
                    wp_lon, wp_lat, center_lon, center_lat
                )
            
            wpml += '      <Placemark>\n'
            wpml += '        <Point>\n'
            wpml += '          <coordinates>\n'
            wpml += f'            {waypoint_coords}\n'
            wpml += '          </coordinates>\n'
            wpml += '        </Point>\n'
            wpml += f'        <wpml:index>{index}</wpml:index>\n'
            wpml += '        <wpml:executeHeight>135</wpml:executeHeight>\n'
            wpml += '        <wpml:waypointSpeed>10</wpml:waypointSpeed>\n'
            wpml += '        <wpml:waypointHeadingParam>\n'
            wpml += '          <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>\n'
            wpml += '          <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>\n'
            wpml += '          <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>\n'
            wpml += '          <wpml:waypointHeadingAngleEnable>0</wpml:waypointHeadingAngleEnable>\n'
            wpml += '          <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>\n'
            wpml += '          <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>\n'
            wpml += '        </wpml:waypointHeadingParam>\n'
            wpml += '        <wpml:waypointTurnParam>\n'
            wpml += '          <wpml:waypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:waypointTurnMode>\n'
            wpml += '          <wpml:waypointTurnDampingDist>0</wpml:waypointTurnDampingDist>\n'
            wpml += '        </wpml:waypointTurnParam>\n'
            wpml += '        <wpml:useStraightLine>1</wpml:useStraightLine>\n'
            wpml += '        <wpml:actionGroup>\n'
            wpml += f'          <wpml:actionGroupId>{index}</wpml:actionGroupId>\n'
            wpml += f'          <wpml:actionGroupStartIndex>{index}</wpml:actionGroupStartIndex>\n'
            wpml += f'          <wpml:actionGroupEndIndex>{index}</wpml:actionGroupEndIndex>\n'
            wpml += '          <wpml:actionGroupMode>sequence</wpml:actionGroupMode>\n'
            wpml += '          <wpml:actionTrigger>\n'
            wpml += '            <wpml:actionTriggerType>reachPoint</wpml:actionTriggerType>\n'
            wpml += '          </wpml:actionTrigger>\n'
            wpml += '          <wpml:action>\n'
            wpml += '            <wpml:actionId>0</wpml:actionId>\n'
            wpml += '            <wpml:actionActuatorFunc>rotateYaw</wpml:actionActuatorFunc>\n'
            wpml += '            <wpml:actionActuatorFuncParam>\n'
            wpml += f'              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>\n'
            wpml += '              <wpml:aircraftPathMode>counterClockwise</wpml:aircraftPathMode>\n'
            wpml += '            </wpml:actionActuatorFuncParam>\n'
            wpml += '          </wpml:action>\n'
            wpml += '          <wpml:action>\n'
            wpml += '            <wpml:actionId>1</wpml:actionId>\n'
            wpml += '            <wpml:actionActuatorFunc>gimbalRotate</wpml:actionActuatorFunc>\n'
            wpml += '            <wpml:actionActuatorFuncParam>\n'
            wpml += '              <wpml:gimbalHeadingYawBase>north</wpml:gimbalHeadingYawBase>\n'
            wpml += '              <wpml:gimbalRotateMode>absoluteAngle</wpml:gimbalRotateMode>\n'
            wpml += '              <wpml:gimbalPitchRotateEnable>1</wpml:gimbalPitchRotateEnable>\n'
            # Handle both string and dict waypoints
            pitch_angle = waypoint.get("pitchAngle", -45) if isinstance(waypoint, dict) else -45
            wpml += f'              <wpml:gimbalPitchRotateAngle>{pitch_angle}</wpml:gimbalPitchRotateAngle>\n'
            wpml += '              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>\n'
            wpml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            wpml += '              <wpml:gimbalYawRotateEnable>1</wpml:gimbalYawRotateEnable>\n'
            wpml += f'              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>\n'
            wpml += '              <wpml:gimbalRotateTimeEnable>0</wpml:gimbalRotateTimeEnable>\n'
            wpml += '              <wpml:gimbalRotateTime>0</wpml:gimbalRotateTime>\n'
            wpml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            wpml += '            </wpml:actionActuatorFuncParam>\n'
            wpml += '          </wpml:action>\n'
            wpml += '          <wpml:action>\n'
            wpml += '            <wpml:actionId>2</wpml:actionId>\n'
            wpml += '            <wpml:actionActuatorFunc>zoom</wpml:actionActuatorFunc>\n'
            wpml += '            <wpml:actionActuatorFuncParam>\n'
            wpml += '              <wpml:focalLength>24</wpml:focalLength>\n'
            wpml += '              <wpml:isUseFocalFactor>0</wpml:isUseFocalFactor>\n'
            wpml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            wpml += '            </wpml:actionActuatorFuncParam>\n'
            wpml += '          </wpml:action>\n'
            # 新增 actionId 为 3 的动作 - orientedShoot（定向拍照）
            wpml += '          <wpml:action>\n'
            wpml += '            <wpml:actionId>3</wpml:actionId>\n'
            wpml += '            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>\n'
            wpml += '            <wpml:actionActuatorFuncParam>\n'
            wpml += '              <wpml:gimbalPitchRotateAngle>-45.000</wpml:gimbalPitchRotateAngle>\n'
            wpml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            wpml += f'              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>\n'
            wpml += '              <wpml:focusX>0</wpml:focusX>\n'
            wpml += '              <wpml:focusY>0</wpml:focusY>\n'
            wpml += '              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>\n'
            wpml += '              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>\n'
            wpml += '              <wpml:focalLength>24</wpml:focalLength>\n'
            wpml += f'              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>\n'
            wpml += '              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>\n'
            wpml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            wpml += '              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>\n'
            wpml += '              <wpml:targetAngle>0</wpml:targetAngle>\n'
            action_uuid = str(uuid.uuid4())
            wpml += f'              <wpml:actionUUID>{action_uuid}</wpml:actionUUID>\n'
            wpml += '              <wpml:imageWidth>0</wpml:imageWidth>\n'
            wpml += '              <wpml:imageHeight>0</wpml:imageHeight>\n'
            wpml += '              <wpml:AFPos>0</wpml:AFPos>\n'
            wpml += '              <wpml:gimbalPort>0</wpml:gimbalPort>\n'
            wpml += '              <wpml:orientedCameraType>80</wpml:orientedCameraType>\n'
            oriented_file_path = str(uuid.uuid4())
            wpml += f'              <wpml:orientedFilePath>{oriented_file_path}</wpml:orientedFilePath>\n'
            wpml += '              <wpml:orientedFileMD5/>\n'
            wpml += '              <wpml:orientedFileSize>0</wpml:orientedFileSize>\n'
            wpml += '              <wpml:orientedPhotoMode>normalPhoto</wpml:orientedPhotoMode>\n'
            wpml += '            </wpml:actionActuatorFuncParam>\n'
            wpml += '          </wpml:action>\n'
            wpml += '        </wpml:actionGroup>\n'
            wpml += '        <wpml:waypointGimbalHeadingParam>\n'
            wpml += '          <wpml:waypointGimbalPitchAngle>0</wpml:waypointGimbalPitchAngle>\n'
            wpml += '          <wpml:waypointGimbalYawAngle>0</wpml:waypointGimbalYawAngle>\n'
            wpml += '        </wpml:waypointGimbalHeadingParam>\n'
            wpml += '        <wpml:isRisky>0</wpml:isRisky>\n'
            wpml += '        <wpml:waypointWorkType>0</wpml:waypointWorkType>\n'
            wpml += '      </Placemark>\n'

        wpml += '    </Folder>\n'
        wpml += '  </Document>\n'
        wpml += '</kml>'
        return wpml

    def save_and_zip_files(self, kml_content, wpml_content, kmz_filename='testphoto.kmz'):
        # 使用指定的输出目录或临时目录
        output_dir = self.output_dir

        # 创建临时文件夹
        temp_dir = os.path.join(output_dir, 'wpmz_temp')
        os.makedirs(temp_dir, exist_ok=True)

        try:
            # 创建wpmz文件夹 - 这是DJI要求的正确结构
            wpmz_dir = os.path.join(temp_dir, 'wpmz')
            os.makedirs(wpmz_dir, exist_ok=True)

            # 保存template.kml 到 wpmz文件夹内
            kml_path = os.path.join(wpmz_dir, 'template.kml')
            with open(kml_path, 'w', encoding='utf-8') as f:
                f.write(kml_content)

            # 保存waylines.wpml 到 wpmz文件夹内
            wpml_path = os.path.join(wpmz_dir, 'waylines.wpml')
            with open(wpml_path, 'w', encoding='utf-8') as f:
                f.write(wpml_content)

            # 压缩成KMZ
            kmz_path = os.path.join(output_dir, kmz_filename)
            with zipfile.ZipFile(kmz_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for root, dirs, files in os.walk(temp_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        # 计算相对路径，保留wpmz文件夹结构
                        arcname = os.path.relpath(file_path, temp_dir)
                        zipf.write(file_path, arcname)

            # 将KMZ文件复制到项目根目录的temp目录
            try:
                # 获取项目根目录下的temp目录路径
                project_temp_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'temp')
                # 确保temp目录存在
                os.makedirs(project_temp_dir, exist_ok=True)
                # 复制KMZ文件到temp目录
                import shutil
                project_kmz_path = os.path.join(project_temp_dir, kmz_filename)
                shutil.copy2(kmz_path, project_kmz_path)
                print(f"KMZ文件副本已保存到项目temp目录：{project_kmz_path}")
            except Exception as e:
                # 如果复制过程出错，只记录日志，不影响原有功能
                print(f"复制KMZ文件到项目temp目录时出错: {str(e)}")

            print(f"KMZ文件已生成：{kmz_path}")
            return kmz_path
        finally:
            # 清理临时文件夹
            for root, dirs, files in os.walk(temp_dir, topdown=False):
                for file in files:
                    os.remove(os.path.join(root, file))
                for dir in dirs:
                    os.rmdir(os.path.join(root, dir))
            os.rmdir(temp_dir)

    def generate_kmz(self, route_name, *args):
        """生成KMZ文件

        Args:
            route_name: 航线名称
            *args: 可以是(start_point, end_point)或point_pairs

        Returns:
            tuple: (KMZ文件路径, 文件名)
        """
        try:
            # 检查参数类型，判断是单点对还是多点对
            if len(args) == 2 and isinstance(args[0], dict) and isinstance(args[1], dict):
                # 传统方式调用，使用单点对
                start_point = args[0]
                end_point = args[1]
                
                # 解析坐标，确保是 float 类型
                lng1 = float(start_point['longitude'])
                lat1 = float(start_point['latitude'])
                lng2 = float(end_point['longitude'])
                lat2 = float(end_point['latitude'])

                # 使用固定的英文名称和UUID，避免使用中文或特殊字符
                sanitized_route_name = "Wayline"

                # 将前端传入的经纬度转换为列表格式，适配新的航线生成逻辑
                start_point_list = [lng1, lat1]
                end_point_list = [lng2, lat2]

                # 生成航点 - 使用单图斑模式，采用新的coordinate_processing函数
                # 不传递width参数，让方法使用默认的width计算逻辑
                waypoints = self.coordinate_processing(lng1, lat1, lng2, lat2)

                if not waypoints:
                    raise ValueError("未能生成有效航点")

                # 生成KML和WPML内容
                kml_content = self.generate_kml(waypoints, sanitized_route_name)
                wpml_content = self.generate_wpml(waypoints)

                # 保存文件并压缩为KMZ
                # 使用纯英文字母和数字的文件名，避免任何特殊字符
                filename = f"wayline{uuid.uuid4().hex[:8]}.kmz"
                kmz_path = self.save_and_zip_files(kml_content, wpml_content, filename)

                return kmz_path, filename
            else:
                # 新方式调用，使用多点对
                return self.generate_kmz_multi(route_name, *args)

        except Exception as e:
            # 记录错误日志（如果有日志系统）
            print(f"生成KMZ文件时出错: {str(e)}")
            raise e

    def generate_kmz_multi(self, route_name, *point_pairs):
        """生成KMZ文件，支持多组坐标点

        Args:
            route_name: 航线名称
            point_pairs: 可变参数，接收多个坐标对列表
                    格式示例: ([lng1,lat1], [lng2,lat2], width), ([lng3,lat3], [lng4,lat4], width), ...

        Returns:
            tuple: (KMZ文件路径, 文件名)
        """
        try:
            # 验证输入有效性
            if not point_pairs:
                raise ValueError("至少需要提供一组坐标对")

            waypoints = []

            # 处理每组坐标对
            for pair in point_pairs:
                # 验证坐标对格式
                if len(pair) != 3 or not isinstance(pair[0], (list, tuple)) or not isinstance(pair[1], (list, tuple)):
                    raise ValueError(f"无效的坐标对格式: {pair}，应为 ([lng,lat], [lng,lat], width)")

                start = pair[0]
                end = pair[1]
                width = pair[2]

                # 解析起点坐标
                lng1 = float(start[0])
                lat1 = float(start[1])

                # 解析终点坐标
                lng2 = float(end[0])
                lat2 = float(end[1])

                # 生成当前线段的航点并添加到总列表
                segment_waypoints = self.coordinate_processing(lng1, lat1, lng2, lat2, width)
                waypoints.extend(segment_waypoints)

            # 使用固定的英文名称和UUID
            sanitized_route_name = "Wayline"

            if not waypoints:
                raise ValueError("未能生成有效航点")

            # 生成KML和WPML内容
            kml_content = self.generate_kml(waypoints, sanitized_route_name)
            wpml_content = self.generate_wpml(waypoints)

            # 保存文件并压缩为KMZ
            # 使用纯英文字母和数字的文件名，避免任何特殊字符
            filename = f"wayline{uuid.uuid4().hex[:8]}.kmz"
            kmz_path = self.save_and_zip_files(kml_content, wpml_content, filename)

            return kmz_path, filename

        except Exception as e:
            # 记录错误日志（如果有日志系统）
            print(f"生成KMZ文件时出错: {str(e)}")
            raise e

    def parse_kmz_coordinates(self, kmz_filename):
        """解析KMZ文件中的航点坐标

        Args:
            kmz_filename: KMZ文件名或航线ID

        Returns:
            list: 航点坐标列表，每个坐标为[经度, 纬度]格式
        """
        try:
            # 构建KMZ文件路径
            kmz_path = os.path.join(self.output_dir, kmz_filename)
            
            # 如果直接使用文件名找不到文件，尝试在项目temp目录查找
            if not os.path.exists(kmz_path):
                project_temp_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'temp')
                
                # 首先尝试直接查找完整文件名
                kmz_path = os.path.join(project_temp_dir, kmz_filename)
                
                # 如果还是找不到，可能是UUID格式的ID，尝试查找以'wayline'开头的文件
                if not os.path.exists(kmz_path) and not kmz_filename.startswith('wayline'):
                    # 列出temp目录下所有文件
                    if os.path.exists(project_temp_dir):
                        for filename in os.listdir(project_temp_dir):
                            if filename.startswith('wayline') and filename.endswith('.kmz'):
                                kmz_path = os.path.join(project_temp_dir, filename)
                                print(f"找到KMZ文件: {kmz_path}")
                                break
                
                # 如果仍然找不到，则抛出异常
                if not os.path.exists(kmz_path):
                    raise FileNotFoundError(f"找不到KMZ文件: {kmz_filename}")

            # 创建临时目录用于解压KMZ文件
            temp_extract_dir = os.path.join(self.output_dir, 'kmz_extract_temp')
            os.makedirs(temp_extract_dir, exist_ok=True)

            try:
                # 解压KMZ文件
                with zipfile.ZipFile(kmz_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_extract_dir)

                # 查找template.kml文件
                kml_path = os.path.join(temp_extract_dir, 'wpmz', 'template.kml')
                if not os.path.exists(kml_path):
                    raise FileNotFoundError(f"在KMZ文件中找不到template.kml")

                # 读取KML文件内容
                with open(kml_path, 'r', encoding='utf-8') as f:
                    kml_content = f.read()

                # 使用正则表达式提取坐标
                import re
                coordinates_pattern = r'<coordinates>\s*([\d\.,]+)\s*</coordinates>'
                coordinates_matches = re.findall(coordinates_pattern, kml_content)

                # 解析坐标
                waypoints = []
                for coord_str in coordinates_matches:
                    coord_str = coord_str.strip()
                    if coord_str:
                        parts = coord_str.split(',')
                        if len(parts) >= 2:
                            lon = float(parts[0])
                            lat = float(parts[1])
                            waypoints.append({"longitude": lon, "latitude": lat})

                return waypoints
            finally:
                # 清理临时目录
                import shutil
                if os.path.exists(temp_extract_dir):
                    shutil.rmtree(temp_extract_dir)

        except Exception as e:
            print(f"解析KMZ文件坐标时出错: {str(e)}")
            raise e 

    async def generate_manual_route_kmz(self, route_data, filename, drone_model='M3D'):
        """生成手动航线KMZ文件
        
        Args:
            route_data: 航线数据，包含name和waypoints
            filename: 输出文件名
            drone_model: 无人机型号，'M3D'或'M3E'
            
        Returns:
            str: KMZ文件路径
        """
        try:
            waypoints = []
            
            # 转换航点数据格式
            for i, waypoint in enumerate(route_data['waypoints']):
                print(f"\n🔍 [generate_manual_route_kmz] 处理航点 {i}")
                print(f"   原始waypoint字段: {list(waypoint.keys())}")
                print(f"   'center' in waypoint: {'center' in waypoint}")
                if 'center' in waypoint:
                    print(f"   waypoint['center']: {waypoint.get('center')}")
                print(f"   'customHeading' in waypoint: {'customHeading' in waypoint}")
                if 'customHeading' in waypoint:
                    print(f"   waypoint['customHeading']: {waypoint.get('customHeading')}")
                
                wp = {
                    'longitude': float(waypoint['longitude']),
                    'latitude': float(waypoint['latitude']),
                    'altitude': float(waypoint.get('altitude', 100)),
                    'speed': float(waypoint.get('speed', 5)),
                    'hoverTime': int(waypoint.get('hoverTime', 0)),
                    'height': float(waypoint.get('height', 100)),  # 新增：用户设定的高度
                    'pitchAngle': float(waypoint.get('pitchAngle', -45)),  # 新增：用户设定的俯仰角
                    'index': i
                }
                
                # 保留图斑中心信息和自定义朝向角度
                if 'center' in waypoint and waypoint['center']:
                    wp['center'] = waypoint['center']
                    print(f"   ✅ 保留center字段: {waypoint['center']}")
                else:
                    print(f"   ❌ 没有center字段或center为空")
                
                if 'customHeading' in waypoint and waypoint['customHeading'] is not None:
                    wp['customHeading'] = float(waypoint['customHeading'])
                    print(f"   ✅ 保留customHeading字段: {waypoint['customHeading']}")
                else:
                    print(f"   ❌ 没有customHeading字段或customHeading为None")
                
                print(f"   转换后wp字段: {list(wp.keys())}")
                waypoints.append(wp)
            
            if not waypoints:
                raise ValueError("航点数据不能为空")
            
            # 生成KML和WPML内容，传入无人机型号
            kml_content = self.generate_manual_kml(waypoints, route_data['name'], drone_model)
            wpml_content = self.generate_manual_wpml(waypoints, drone_model)
            
            # 保存文件并压缩为KMZ
            kmz_path = self.save_and_zip_files(kml_content, wpml_content, filename)
            
            return kmz_path
            
        except Exception as e:
            print(f"生成手动航线KMZ文件时出错: {str(e)}")
            raise e

    def generate_manual_kml(self, waypoints, route_name, drone_model='M3D'):
        """为手动航线生成KML内容"""
        current_time = str(int(datetime.now().timestamp() * 1000))
        takeoff_point = f"{waypoints[0]['latitude']},{waypoints[0]['longitude']},{waypoints[0]['altitude']}"
        
        # 根据无人机型号设置不同的参数
        if drone_model == 'M3E':
            drone_enum_value = 77
            payload_enum_value = 66
        else:  # M3D 或其他默认为M3D
            drone_enum_value = 91
            payload_enum_value = 80
        
        if drone_model == 'M3E':
            # M3E格式：使用1.0.6版本，包含完整字段以确保司空2兼容性
            kml_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:wpml="http://www.dji.com/wpmz/1.0.6">
  <Document>
    <wpml:author>18288588848</wpml:author>
    <wpml:createTime>{current_time}</wpml:createTime>
    <wpml:updateTime>{current_time}</wpml:updateTime>
    <wpml:missionConfig>
      <wpml:flyToWaylineMode>safely</wpml:flyToWaylineMode>
      <wpml:finishAction>goHome</wpml:finishAction>
      <wpml:exitOnRCLost>goContinue</wpml:exitOnRCLost>
      <wpml:executeRCLostAction>goBack</wpml:executeRCLostAction>
      <wpml:takeOffSecurityHeight>20</wpml:takeOffSecurityHeight>
      <wpml:takeOffRefPoint>{takeoff_point}</wpml:takeOffRefPoint>
      <wpml:takeOffRefPointAGLHeight>0</wpml:takeOffRefPointAGLHeight>
      <wpml:globalTransitionalSpeed>15</wpml:globalTransitionalSpeed>
      <wpml:globalRTHHeight>100</wpml:globalRTHHeight>
      <wpml:droneInfo>
        <wpml:droneEnumValue>{drone_enum_value}</wpml:droneEnumValue>
        <wpml:droneSubEnumValue>0</wpml:droneSubEnumValue>
      </wpml:droneInfo>
      <wpml:waylineAvoidLimitAreaMode>0</wpml:waylineAvoidLimitAreaMode>
      <wpml:payloadInfo>
        <wpml:payloadEnumValue>{payload_enum_value}</wpml:payloadEnumValue>
        <wpml:payloadSubEnumValue>0</wpml:payloadSubEnumValue>
        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
      </wpml:payloadInfo>
    </wpml:missionConfig>
    <Folder>
      <wpml:templateType>waypoint</wpml:templateType>
      <wpml:templateId>0</wpml:templateId>
      <wpml:waylineCoordinateSysParam>
        <wpml:coordinateMode>WGS84</wpml:coordinateMode>
        <wpml:heightMode>relativeToStartPoint</wpml:heightMode>
      </wpml:waylineCoordinateSysParam>
      <wpml:autoFlightSpeed>{waypoints[0]['speed']}</wpml:autoFlightSpeed>
      <wpml:globalHeight>{waypoints[0].get('height', 100)}</wpml:globalHeight>
      <wpml:caliFlightEnable>0</wpml:caliFlightEnable>
      <wpml:gimbalPitchMode>manual</wpml:gimbalPitchMode>
      <wpml:globalWaypointHeadingParam>
        <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
        <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
        <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
        <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
        <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
      </wpml:globalWaypointHeadingParam>
      <wpml:globalWaypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:globalWaypointTurnMode>
      <wpml:globalUseStraightLine>1</wpml:globalUseStraightLine>'''
        else:
            # M3D格式：使用1.0.6版本，完整的KML格式
            kml_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:wpml="http://www.dji.com/wpmz/1.0.6">
  <Document>
    <wpml:author>18288588848</wpml:author>
    <wpml:createTime>{current_time}</wpml:createTime>
    <wpml:updateTime>{current_time}</wpml:updateTime>
    <wpml:missionConfig>
      <wpml:flyToWaylineMode>safely</wpml:flyToWaylineMode>
      <wpml:finishAction>goHome</wpml:finishAction>
      <wpml:exitOnRCLost>goContinue</wpml:exitOnRCLost>
      <wpml:executeRCLostAction>goBack</wpml:executeRCLostAction>
      <wpml:takeOffSecurityHeight>20</wpml:takeOffSecurityHeight>
      <wpml:takeOffRefPoint>{takeoff_point}</wpml:takeOffRefPoint>
      <wpml:takeOffRefPointAGLHeight>0</wpml:takeOffRefPointAGLHeight>
      <wpml:globalTransitionalSpeed>15</wpml:globalTransitionalSpeed>
      <wpml:globalRTHHeight>{waypoints[0]['altitude']}</wpml:globalRTHHeight>
      <wpml:droneInfo>
        <wpml:droneEnumValue>{drone_enum_value}</wpml:droneEnumValue>
        <wpml:droneSubEnumValue>0</wpml:droneSubEnumValue>
      </wpml:droneInfo>
      <wpml:waylineAvoidLimitAreaMode>0</wpml:waylineAvoidLimitAreaMode>
      <wpml:payloadInfo>
        <wpml:payloadEnumValue>{payload_enum_value}</wpml:payloadEnumValue>
        <wpml:payloadSubEnumValue>0</wpml:payloadSubEnumValue>
        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
      </wpml:payloadInfo>
    </wpml:missionConfig>
    <Folder>
      <wpml:templateType>waypoint</wpml:templateType>
      <wpml:templateId>0</wpml:templateId>
      <wpml:waylineCoordinateSysParam>
        <wpml:coordinateMode>WGS84</wpml:coordinateMode>
        <wpml:heightMode>relativeToStartPoint</wpml:heightMode>
      </wpml:waylineCoordinateSysParam>
      <wpml:autoFlightSpeed>{waypoints[0]['speed']}</wpml:autoFlightSpeed>
      <wpml:globalHeight>{waypoints[0]['altitude']}</wpml:globalHeight>
      <wpml:caliFlightEnable>0</wpml:caliFlightEnable>
      <wpml:gimbalPitchMode>manual</wpml:gimbalPitchMode>
      <wpml:globalWaypointHeadingParam>
        <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
        <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
        <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
        <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
        <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
      </wpml:globalWaypointHeadingParam>
      <wpml:globalWaypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:globalWaypointTurnMode>
      <wpml:globalUseStraightLine>1</wpml:globalUseStraightLine>'''
        
        # 添加每个航点
        for i, waypoint in enumerate(waypoints):
            # 确保坐标格式与模板一致，保留足够的精度
            longitude = f"{float(waypoint['longitude']):.9f}"
            latitude = f"{float(waypoint['latitude']):.9f}"
            
            # 计算朝向角度：优先使用customHeading，其次使用图斑中心计算
            heading_angle = 0
            
            print(f"\n🔍 [KML生成] 处理航点 {i}: 坐标({longitude}, {latitude})")
            print(f"   waypoint字段: {list(waypoint.keys())}")
            print(f"   'customHeading' in waypoint: {'customHeading' in waypoint}")
            if 'customHeading' in waypoint:
                print(f"   waypoint['customHeading']: {waypoint.get('customHeading')}")
            print(f"   'center' in waypoint: {'center' in waypoint}")
            if 'center' in waypoint:
                print(f"   waypoint['center']: {waypoint.get('center')}")
            
            if 'customHeading' in waypoint and waypoint['customHeading'] is not None:
                # 使用用户自定义的角度
                heading_angle = float(waypoint['customHeading'])
                print(f"   ✅ 使用自定义角度: {heading_angle}°")
            elif 'center' in waypoint and waypoint['center']:
                # 计算朝向图斑中心的角度
                center = waypoint['center']
                print(f"   📍 开始计算朝向图斑中心的角度")
                print(f"   center类型: {type(center)}, center值: {center}")
                
                # 支持字典格式 {'lng': xxx, 'lat': xxx} 和元组格式 (lng, lat)
                if isinstance(center, dict):
                    center_lon = center.get('lng') or center.get('longitude') or center[0]
                    center_lat = center.get('lat') or center.get('latitude') or center[1]
                    print(f"   解析字典格式center: lon={center_lon}, lat={center_lat}")
                else:
                    center_lon, center_lat = center
                    print(f"   解析元组格式center: lon={center_lon}, lat={center_lat}")
                
                heading_angle = self.calculate_heading_to_center(
                    float(waypoint['longitude']), float(waypoint['latitude']),
                    center_lon, center_lat
                )
                print(f"   ✅ 计算得到朝向角度: {heading_angle:.3f}°")
            else:
                print(f"   ⚠️ 没有customHeading也没有center，使用默认角度0°")
            
            print(f"   最终heading_angle: {heading_angle:.3f}°")
            
            if drone_model == 'M3E':
                # M3E格式的航点：包含完整字段以确保司空2兼容性
                # 使用用户设定的高度参数
                user_height = waypoint.get('height', 100)
                # 获取用户设定的俯仰角，范围-90到0
                user_pitch_angle = waypoint.get('pitchAngle', -90)
                kml_content += f'''
      <Placemark>
        <Point>
          <coordinates>
            {longitude},{latitude}
          </coordinates>
        </Point>
        <wpml:index>{i}</wpml:index>
        <wpml:ellipsoidHeight>{user_height}</wpml:ellipsoidHeight>
        <wpml:height>{user_height}</wpml:height>
        <wpml:waypointSpeed>{waypoint['speed']}</wpml:waypointSpeed>
        <wpml:waypointHeadingParam>
          <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
          <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
          <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
          <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
          <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
        </wpml:waypointHeadingParam>
        <wpml:waypointTurnParam>
          <wpml:waypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:waypointTurnMode>
          <wpml:waypointTurnDampingDist>0.2</wpml:waypointTurnDampingDist>
        </wpml:waypointTurnParam>
        <wpml:useGlobalHeight>0</wpml:useGlobalHeight>
        <wpml:useGlobalSpeed>1</wpml:useGlobalSpeed>
        <wpml:useGlobalHeadingParam>1</wpml:useGlobalHeadingParam>
        <wpml:useGlobalTurnParam>1</wpml:useGlobalTurnParam>
        <wpml:useStraightLine>1</wpml:useStraightLine>
        <wpml:actionGroup>
          <wpml:actionGroupId>{i}</wpml:actionGroupId>
          <wpml:actionGroupStartIndex>{i}</wpml:actionGroupStartIndex>
          <wpml:actionGroupEndIndex>{i}</wpml:actionGroupEndIndex>
          <wpml:actionGroupMode>sequence</wpml:actionGroupMode>
          <wpml:actionTrigger>
            <wpml:actionTriggerType>reachPoint</wpml:actionTriggerType>
          </wpml:actionTrigger>
          <wpml:action>
            <wpml:actionId>0</wpml:actionId>
            <wpml:actionActuatorFunc>rotateYaw</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:aircraftPathMode>counterClockwise</wpml:aircraftPathMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>1</wpml:actionId>
            <wpml:actionActuatorFunc>gimbalRotate</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalHeadingYawBase>north</wpml:gimbalHeadingYawBase>
              <wpml:gimbalRotateMode>absoluteAngle</wpml:gimbalRotateMode>
              <wpml:gimbalPitchRotateEnable>1</wpml:gimbalPitchRotateEnable>
              <wpml:gimbalPitchRotateAngle>{waypoint.get("pitchAngle", -45)}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateEnable>1</wpml:gimbalYawRotateEnable>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:gimbalRotateTimeEnable>0</wpml:gimbalRotateTimeEnable>
              <wpml:gimbalRotateTime>0</wpml:gimbalRotateTime>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>2</wpml:actionId>
            <wpml:actionActuatorFunc>zoom</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>3</wpml:actionId>
            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalPitchRotateAngle>{user_pitch_angle}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:focusX>0</wpml:focusX>
              <wpml:focusY>0</wpml:focusY>
              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>
              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>
              <wpml:targetAngle>0</wpml:targetAngle>
              <wpml:actionUUID>{str(uuid.uuid4())}</wpml:actionUUID>
              <wpml:imageWidth>0</wpml:imageWidth>
              <wpml:imageHeight>0</wpml:imageHeight>
              <wpml:AFPos>0</wpml:AFPos>
              <wpml:gimbalPort>0</wpml:gimbalPort>
              <wpml:orientedCameraType>66</wpml:orientedCameraType>
              <wpml:orientedFilePath>{str(uuid.uuid4())}</wpml:orientedFilePath>
              <wpml:orientedFileMD5/>
              <wpml:orientedFileSize>0</wpml:orientedFileSize>
              <wpml:orientedPhotoMode>normalPhoto</wpml:orientedPhotoMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>4</wpml:actionId>
            <wpml:actionActuatorFunc>hover</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:hoverTime>{waypoint['hoverTime']}</wpml:hoverTime>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
        </wpml:actionGroup>
        <wpml:isRisky>0</wpml:isRisky>
      </Placemark>'''
            else:
                # M3D格式的航点：完整版本
                # 使用用户设定的高度参数
                user_height = waypoint.get('height', 100)
                kml_content += f'''
      <Placemark>
        <Point>
          <coordinates>
            {longitude},{latitude}
          </coordinates>
        </Point>
        <wpml:index>{i}</wpml:index>
        <wpml:ellipsoidHeight>{user_height}</wpml:ellipsoidHeight>
        <wpml:height>{user_height}</wpml:height>
        <wpml:waypointSpeed>{waypoint['speed']}</wpml:waypointSpeed>
        <wpml:waypointHeadingParam>
          <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
          <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
          <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
          <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
          <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
        </wpml:waypointHeadingParam>
        <wpml:waypointTurnParam>
          <wpml:waypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:waypointTurnMode>
          <wpml:waypointTurnDampingDist>0.2</wpml:waypointTurnDampingDist>
        </wpml:waypointTurnParam>
        <wpml:useGlobalHeight>0</wpml:useGlobalHeight>
        <wpml:useGlobalSpeed>1</wpml:useGlobalSpeed>
        <wpml:useGlobalHeadingParam>1</wpml:useGlobalHeadingParam>
        <wpml:useGlobalTurnParam>1</wpml:useGlobalTurnParam>
        <wpml:useStraightLine>1</wpml:useStraightLine>
        <wpml:actionGroup>
          <wpml:actionGroupId>{i}</wpml:actionGroupId>
          <wpml:actionGroupStartIndex>{i}</wpml:actionGroupStartIndex>
          <wpml:actionGroupEndIndex>{i}</wpml:actionGroupEndIndex>
          <wpml:actionGroupMode>sequence</wpml:actionGroupMode>
          <wpml:actionTrigger>
            <wpml:actionTriggerType>reachPoint</wpml:actionTriggerType>
          </wpml:actionTrigger>
          <wpml:action>
            <wpml:actionId>0</wpml:actionId>
            <wpml:actionActuatorFunc>rotateYaw</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:aircraftPathMode>counterClockwise</wpml:aircraftPathMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>1</wpml:actionId>
            <wpml:actionActuatorFunc>gimbalRotate</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalHeadingYawBase>north</wpml:gimbalHeadingYawBase>
              <wpml:gimbalRotateMode>absoluteAngle</wpml:gimbalRotateMode>
              <wpml:gimbalPitchRotateEnable>1</wpml:gimbalPitchRotateEnable>
              <wpml:gimbalPitchRotateAngle>{waypoint.get("pitchAngle", -45)}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateEnable>1</wpml:gimbalYawRotateEnable>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:gimbalRotateTimeEnable>0</wpml:gimbalRotateTimeEnable>
              <wpml:gimbalRotateTime>0</wpml:gimbalRotateTime>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>2</wpml:actionId>
            <wpml:actionActuatorFunc>zoom</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:isUseFocalFactor>0</wpml:isUseFocalFactor>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>3</wpml:actionId>
            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalPitchRotateAngle>{waypoint.get("pitchAngle", -45)}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:focusX>0</wpml:focusX>
              <wpml:focusY>0</wpml:focusY>
              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>
              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>
              <wpml:targetAngle>0</wpml:targetAngle>
              <wpml:actionUUID>{uuid.uuid4()}</wpml:actionUUID>
              <wpml:imageWidth>0</wpml:imageWidth>
              <wpml:imageHeight>0</wpml:imageHeight>
              <wpml:AFPos>0</wpml:AFPos>
              <wpml:gimbalPort>0</wpml:gimbalPort>
              <wpml:orientedCameraType>{payload_enum_value}</wpml:orientedCameraType>
              <wpml:orientedFilePath>{uuid.uuid4()}</wpml:orientedFilePath>
              <wpml:orientedFileMD5/>
              <wpml:orientedFileSize>0</wpml:orientedFileSize>
              <wpml:orientedPhotoMode>normalPhoto</wpml:orientedPhotoMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>4</wpml:actionId>
            <wpml:actionActuatorFunc>hover</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:hoverTime>{waypoint['hoverTime']}</wpml:hoverTime>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
        </wpml:actionGroup>
        <wpml:isRisky>0</wpml:isRisky>
      </Placemark>'''
        
        kml_content += '''
      <wpml:payloadParam>
        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
        <wpml:focusMode>firstPoint</wpml:focusMode>
        <wpml:meteringMode>average</wpml:meteringMode>
        <wpml:returnMode>singleReturnStrongest</wpml:returnMode>
        <wpml:samplingRate>240000</wpml:samplingRate>
        <wpml:scanningMode>repetitive</wpml:scanningMode>
        <wpml:photoSize/>
      </wpml:payloadParam>
    </Folder>
  </Document>
</kml>'''
        
        return kml_content

    def generate_manual_wpml(self, waypoints, drone_model='M3D'):
        """为手动航线生成WPML内容"""
        current_time = str(int(datetime.now().timestamp() * 1000))
        takeoff_point = f"{waypoints[0]['latitude']},{waypoints[0]['longitude']},{waypoints[0]['altitude']}"
        
        # 根据无人机型号设置不同的参数
        if drone_model == 'M3E':
            drone_enum_value = 77
            payload_enum_value = 66
        else:  # M3D 或其他默认为M3D
            drone_enum_value = 91
            payload_enum_value = 80
        
        # 计算航线总距离和时长
        total_distance = 0.0
        for i in range(len(waypoints) - 1):
            wp1 = waypoints[i]
            wp2 = waypoints[i + 1]
            distance = self.haversine_distance(
                wp1['longitude'], wp1['latitude'],
                wp2['longitude'], wp2['latitude']
            )
            total_distance += distance
        
        # 计算总时长：起飞时间 + 飞行时间 + 悬停时间 + 降落时间
        takeoff_time = 10.0
        landing_time = 5.0
        avg_speed = sum(wp['speed'] for wp in waypoints) / len(waypoints)
        flight_time = total_distance / avg_speed if avg_speed > 0 else 0
        hover_time = sum(wp['hoverTime'] for wp in waypoints)
        total_duration = takeoff_time + flight_time + hover_time + landing_time
        
        # 根据无人机型号生成不同格式的WPML
        if drone_model == 'M3E':
            # M3E格式：使用1.0.6版本，不包含某些字段
            wpml_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:wpml="http://www.dji.com/wpmz/1.0.6">
  <Document>
    <wpml:missionConfig>
      <wpml:flyToWaylineMode>safely</wpml:flyToWaylineMode>
      <wpml:finishAction>goHome</wpml:finishAction>
      <wpml:exitOnRCLost>goContinue</wpml:exitOnRCLost>
      <wpml:executeRCLostAction>goBack</wpml:executeRCLostAction>
      <wpml:takeOffSecurityHeight>20</wpml:takeOffSecurityHeight>
      <wpml:globalTransitionalSpeed>15</wpml:globalTransitionalSpeed>
      <wpml:globalRTHHeight>100</wpml:globalRTHHeight>
      <wpml:droneInfo>
        <wpml:droneEnumValue>{drone_enum_value}</wpml:droneEnumValue>
        <wpml:droneSubEnumValue>0</wpml:droneSubEnumValue>
      </wpml:droneInfo>
      <wpml:waylineAvoidLimitAreaMode>0</wpml:waylineAvoidLimitAreaMode>
      <wpml:payloadInfo>
        <wpml:payloadEnumValue>{payload_enum_value}</wpml:payloadEnumValue>
        <wpml:payloadSubEnumValue>0</wpml:payloadSubEnumValue>
        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
      </wpml:payloadInfo>
    </wpml:missionConfig>
    <Folder>
      <wpml:templateId>0</wpml:templateId>
      <wpml:executeHeightMode>relativeToStartPoint</wpml:executeHeightMode>
      <wpml:waylineId>0</wpml:waylineId>
      <wpml:distance>{total_distance:.12f}</wpml:distance>
      <wpml:duration>{total_duration:.12f}</wpml:duration>
      <wpml:autoFlightSpeed>{waypoints[0]['speed']}</wpml:autoFlightSpeed>'''
        else:
            # M3D格式：使用1.0.2版本，包含完整字段
            wpml_content = f'''<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:wpml="http://www.dji.com/wpmz/1.0.2">
  <Document>
    <wpml:author>18288588848</wpml:author>
    <wpml:createTime>{current_time}</wpml:createTime>
    <wpml:updateTime>{current_time}</wpml:updateTime>
    <wpml:missionConfig>
      <wpml:flyToWaylineMode>safely</wpml:flyToWaylineMode>
      <wpml:finishAction>goHome</wpml:finishAction>
      <wpml:exitOnRCLost>goContinue</wpml:exitOnRCLost>
      <wpml:executeRCLostAction>goBack</wpml:executeRCLostAction>
      <wpml:takeOffSecurityHeight>20</wpml:takeOffSecurityHeight>
      <wpml:takeOffRefPoint>{takeoff_point}</wpml:takeOffRefPoint>
      <wpml:takeOffRefPointAGLHeight>0</wpml:takeOffRefPointAGLHeight>
      <wpml:globalTransitionalSpeed>15</wpml:globalTransitionalSpeed>
      <wpml:globalRTHHeight>{waypoints[0]['altitude']}</wpml:globalRTHHeight>
      <wpml:droneInfo>
        <wpml:droneEnumValue>{drone_enum_value}</wpml:droneEnumValue>
        <wpml:droneSubEnumValue>0</wpml:droneSubEnumValue>
      </wpml:droneInfo>
      <wpml:waylineAvoidLimitAreaMode>0</wpml:waylineAvoidLimitAreaMode>
      <wpml:payloadInfo>
        <wpml:payloadEnumValue>{payload_enum_value}</wpml:payloadEnumValue>
        <wpml:payloadSubEnumValue>0</wpml:payloadSubEnumValue>
        <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
      </wpml:payloadInfo>
    </wpml:missionConfig>
    <Folder>
      <wpml:templateType>waypoint</wpml:templateType>
      <wpml:templateId>0</wpml:templateId>
      <wpml:waylineCoordinateSysParam>
        <wpml:coordinateMode>WGS84</wpml:coordinateMode>
        <wpml:heightMode>relativeToStartPoint</wpml:heightMode>
      </wpml:waylineCoordinateSysParam>
      <wpml:autoFlightSpeed>{waypoints[0]['speed']}</wpml:autoFlightSpeed>
      <wpml:globalHeight>{waypoints[0]['altitude']}</wpml:globalHeight>
      <wpml:caliFlightEnable>0</wpml:caliFlightEnable>
      <wpml:gimbalPitchMode>manual</wpml:gimbalPitchMode>
      <wpml:globalWaypointHeadingParam>
        <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
        <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
        <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
        <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
        <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
      </wpml:globalWaypointHeadingParam>
      <wpml:globalWaypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:globalWaypointTurnMode>
      <wpml:globalUseStraightLine>1</wpml:globalUseStraightLine>'''
        
        # 添加每个航点
        for i, waypoint in enumerate(waypoints):
            # 确保坐标格式与模板一致，保留足够的精度
            longitude = f"{float(waypoint['longitude']):.9f}"
            latitude = f"{float(waypoint['latitude']):.9f}"
            
            # 计算朝向角度：优先使用customHeading，其次使用图斑中心计算
            heading_angle = 0
            
            print(f"\n🔍 [WPML生成] 处理航点 {i}: 坐标({longitude}, {latitude})")
            print(f"   waypoint字段: {list(waypoint.keys())}")
            print(f"   'customHeading' in waypoint: {'customHeading' in waypoint}")
            if 'customHeading' in waypoint:
                print(f"   waypoint['customHeading']: {waypoint.get('customHeading')}")
            print(f"   'center' in waypoint: {'center' in waypoint}")
            if 'center' in waypoint:
                print(f"   waypoint['center']: {waypoint.get('center')}")
            
            if 'customHeading' in waypoint and waypoint['customHeading'] is not None:
                # 使用用户自定义的角度
                heading_angle = float(waypoint['customHeading'])
                print(f"   ✅ 使用自定义角度: {heading_angle}°")
            elif 'center' in waypoint and waypoint['center']:
                # 计算朝向图斑中心的角度
                center = waypoint['center']
                print(f"   📍 开始计算朝向图斑中心的角度")
                print(f"   center类型: {type(center)}, center值: {center}")
                
                # 支持字典格式 {'lng': xxx, 'lat': xxx} 和元组格式 (lng, lat)
                if isinstance(center, dict):
                    center_lon = center.get('lng') or center.get('longitude') or center[0]
                    center_lat = center.get('lat') or center.get('latitude') or center[1]
                    print(f"   解析字典格式center: lon={center_lon}, lat={center_lat}")
                else:
                    center_lon, center_lat = center
                    print(f"   解析元组格式center: lon={center_lon}, lat={center_lat}")
                
                heading_angle = self.calculate_heading_to_center(
                    float(waypoint['longitude']), float(waypoint['latitude']),
                    center_lon, center_lat
                )
                print(f"   ✅ 计算得到朝向角度: {heading_angle:.3f}°")
            else:
                print(f"   ⚠️ 没有customHeading也没有center，使用默认角度0°")
            
            print(f"   最终heading_angle: {heading_angle:.3f}°")
            
            # 计算高度参数
            # 对于M3E，使用用户设定的高度和俯仰角
            if drone_model == 'M3E':
                # M3E使用executeHeight，直接使用用户设定的高度
                execute_height = waypoint.get('height', 100)
                # 使用用户设定的俯仰角
                pitch_angle = waypoint.get('pitchAngle', -45)
            else:
                # M3D使用用户设定的高度和俯仰角
                execute_height = waypoint.get('height', 100)
                pitch_angle = waypoint.get('pitchAngle', -45)
            
            if drone_model == 'M3E':
                # M3E格式的航点 - 只使用executeHeight字段
                wpml_content += f'''
      <Placemark>
        <Point>
          <coordinates>
            {longitude},{latitude}
          </coordinates>
        </Point>
        <wpml:index>{i}</wpml:index>
        <wpml:executeHeight>{execute_height}</wpml:executeHeight>
        <wpml:waypointSpeed>{waypoint['speed']}</wpml:waypointSpeed>
        <wpml:waypointHeadingParam>
          <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
          <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
          <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
          <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
          <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
        </wpml:waypointHeadingParam>
        <wpml:waypointHeadingAngleEnable>0</wpml:waypointHeadingAngleEnable>
        <wpml:waypointTurnParam>
          <wpml:waypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:waypointTurnMode>
          <wpml:waypointTurnDampingDist>0</wpml:waypointTurnDampingDist>
        </wpml:waypointTurnParam>
        <wpml:useStraightLine>1</wpml:useStraightLine>
        <wpml:actionGroup>
          <wpml:actionGroupId>{i}</wpml:actionGroupId>
          <wpml:actionGroupStartIndex>{i}</wpml:actionGroupStartIndex>
          <wpml:actionGroupEndIndex>{i}</wpml:actionGroupEndIndex>
          <wpml:actionGroupMode>sequence</wpml:actionGroupMode>
          <wpml:actionTrigger>
            <wpml:actionTriggerType>reachPoint</wpml:actionTriggerType>
          </wpml:actionTrigger>
          <wpml:action>
            <wpml:actionId>0</wpml:actionId>
            <wpml:actionActuatorFunc>rotateYaw</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:aircraftPathMode>counterClockwise</wpml:aircraftPathMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>1</wpml:actionId>
            <wpml:actionActuatorFunc>gimbalRotate</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalHeadingYawBase>north</wpml:gimbalHeadingYawBase>
              <wpml:gimbalRotateMode>absoluteAngle</wpml:gimbalRotateMode>
              <wpml:gimbalPitchRotateEnable>1</wpml:gimbalPitchRotateEnable>
              <wpml:gimbalPitchRotateAngle>{pitch_angle}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateEnable>1</wpml:gimbalYawRotateEnable>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:gimbalRotateTimeEnable>0</wpml:gimbalRotateTimeEnable>
              <wpml:gimbalRotateTime>0</wpml:gimbalRotateTime>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>2</wpml:actionId>
            <wpml:actionActuatorFunc>zoom</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:isUseFocalFactor>0</wpml:isUseFocalFactor>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>3</wpml:actionId>
            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalPitchRotateAngle>{pitch_angle}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:focusX>0</wpml:focusX>
              <wpml:focusY>0</wpml:focusY>
              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>
              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>
              <wpml:targetAngle>0</wpml:targetAngle>
              <wpml:actionUUID>{uuid.uuid4()}</wpml:actionUUID>
              <wpml:imageWidth>0</wpml:imageWidth>
              <wpml:imageHeight>0</wpml:imageHeight>
              <wpml:AFPos>0</wpml:AFPos>
              <wpml:gimbalPort>0</wpml:gimbalPort>
              <wpml:orientedCameraType>{payload_enum_value}</wpml:orientedCameraType>
              <wpml:orientedFilePath>{uuid.uuid4()}</wpml:orientedFilePath>
              <wpml:orientedFileMD5/>
              <wpml:orientedFileSize>0</wpml:orientedFileSize>
              <wpml:orientedPhotoMode>normalPhoto</wpml:orientedPhotoMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>4</wpml:actionId>
            <wpml:actionActuatorFunc>hover</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:hoverTime>{waypoint['hoverTime']}</wpml:hoverTime>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
        </wpml:actionGroup>
      </Placemark>'''
            else:
                # M3D格式的航点
                wpml_content += f'''
      <Placemark>
        <Point>
          <coordinates>
            {longitude},{latitude}
          </coordinates>
        </Point>
        <wpml:index>{i}</wpml:index>
        <wpml:executeHeight>{execute_height}</wpml:executeHeight>
        <wpml:waypointSpeed>{waypoint['speed']}</wpml:waypointSpeed>
        <wpml:waypointHeadingParam>
          <wpml:waypointHeadingMode>followWayline</wpml:waypointHeadingMode>
          <wpml:waypointHeadingAngle>0</wpml:waypointHeadingAngle>
          <wpml:waypointPoiPoint>0.000000,0.000000,0.000000</wpml:waypointPoiPoint>
          <wpml:waypointHeadingPathMode>followBadArc</wpml:waypointHeadingPathMode>
          <wpml:waypointHeadingPoiIndex>0</wpml:waypointHeadingPoiIndex>
        </wpml:waypointHeadingParam>
        <wpml:waypointHeadingAngleEnable>0</wpml:waypointHeadingAngleEnable>
        <wpml:waypointTurnParam>
          <wpml:waypointTurnMode>toPointAndStopWithDiscontinuityCurvature</wpml:waypointTurnMode>
          <wpml:waypointTurnDampingDist>0</wpml:waypointTurnDampingDist>
        </wpml:waypointTurnParam>
        <wpml:useStraightLine>1</wpml:useStraightLine>
        <wpml:actionGroup>
          <wpml:actionGroupId>{i}</wpml:actionGroupId>
          <wpml:actionGroupStartIndex>{i}</wpml:actionGroupStartIndex>
          <wpml:actionGroupEndIndex>{i}</wpml:actionGroupEndIndex>
          <wpml:actionGroupMode>sequence</wpml:actionGroupMode>
          <wpml:actionTrigger>
            <wpml:actionTriggerType>reachPoint</wpml:actionTriggerType>
          </wpml:actionTrigger>
          <wpml:action>
            <wpml:actionId>0</wpml:actionId>
            <wpml:actionActuatorFunc>rotateYaw</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:aircraftPathMode>counterClockwise</wpml:aircraftPathMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>1</wpml:actionId>
            <wpml:actionActuatorFunc>gimbalRotate</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalHeadingYawBase>north</wpml:gimbalHeadingYawBase>
              <wpml:gimbalRotateMode>absoluteAngle</wpml:gimbalRotateMode>
              <wpml:gimbalPitchRotateEnable>1</wpml:gimbalPitchRotateEnable>
              <wpml:gimbalPitchRotateAngle>{pitch_angle}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateEnable>1</wpml:gimbalYawRotateEnable>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:gimbalRotateTimeEnable>0</wpml:gimbalRotateTimeEnable>
              <wpml:gimbalRotateTime>0</wpml:gimbalRotateTime>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>2</wpml:actionId>
            <wpml:actionActuatorFunc>zoom</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:isUseFocalFactor>0</wpml:isUseFocalFactor>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>3</wpml:actionId>
            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:gimbalPitchRotateAngle>{pitch_angle}</wpml:gimbalPitchRotateAngle>
              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>
              <wpml:gimbalYawRotateAngle>{heading_angle:.3f}</wpml:gimbalYawRotateAngle>
              <wpml:focusX>0</wpml:focusX>
              <wpml:focusY>0</wpml:focusY>
              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>
              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>
              <wpml:focalLength>24</wpml:focalLength>
              <wpml:aircraftHeading>{heading_angle:.3f}</wpml:aircraftHeading>
              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>
              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>
              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>
              <wpml:targetAngle>0</wpml:targetAngle>
              <wpml:actionUUID>{uuid.uuid4()}</wpml:actionUUID>
              <wpml:imageWidth>0</wpml:imageWidth>
              <wpml:imageHeight>0</wpml:imageHeight>
              <wpml:AFPos>0</wpml:AFPos>
              <wpml:gimbalPort>0</wpml:gimbalPort>
              <wpml:orientedCameraType>{payload_enum_value}</wpml:orientedCameraType>
              <wpml:orientedFilePath>{uuid.uuid4()}</wpml:orientedFilePath>
              <wpml:orientedFileMD5/>
              <wpml:orientedFileSize>0</wpml:orientedFileSize>
              <wpml:orientedPhotoMode>normalPhoto</wpml:orientedPhotoMode>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
          <wpml:action>
            <wpml:actionId>4</wpml:actionId>
            <wpml:actionActuatorFunc>hover</wpml:actionActuatorFunc>
            <wpml:actionActuatorFuncParam>
              <wpml:hoverTime>{waypoint['hoverTime']}</wpml:hoverTime>
            </wpml:actionActuatorFuncParam>
          </wpml:action>
        </wpml:actionGroup>
        <wpml:waypointGimbalHeadingParam>
          <wpml:waypointGimbalPitchAngle>0</wpml:waypointGimbalPitchAngle>
          <wpml:waypointGimbalYawAngle>0</wpml:waypointGimbalYawAngle>
        </wpml:waypointGimbalHeadingParam>
        <wpml:isRisky>0</wpml:isRisky>
        <wpml:waypointWorkType>0</wpml:waypointWorkType>
      </Placemark>'''
        
        wpml_content += '''
    </Folder>
  </Document>
</kml>'''
        
        return wpml_content