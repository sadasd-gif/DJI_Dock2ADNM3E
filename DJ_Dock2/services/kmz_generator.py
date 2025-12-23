import os
import zipfile
import uuid
import tempfile
from datetime import datetime
import math
import re
from services.calculate_ground_coverage import calculate_ground_coverage
import json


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
                    cos2_sigma_m + B_val / 4 * (
                    cos_sigma * (-1 + 2 * cos2_sigma_m * cos2_sigma_m) - B_val / 6 * cos2_sigma_m * (
                    -3 + 4 * sin_sigma * sin_sigma) * (-3 + 4 * cos2_sigma_m * cos2_sigma_m)))
            sigma_p = sigma
            sigma = dist / (KMZGeneratorService.B * A_val) + delta_sigma

        tmp = sin_u1 * sin_sigma - cos_u1 * cos_sigma * cos_alpha1
        lat2 = math.atan2(sin_u1 * cos_sigma + cos_u1 * sin_sigma * cos_alpha1,
                          (1 - KMZGeneratorService.F) * math.sqrt(sin_alpha * sin_alpha + tmp * tmp))
        lamb = math.atan2(sin_sigma * sin_alpha1, cos_u1 * cos_sigma - sin_u1 * sin_sigma * cos_alpha1)
        C = KMZGeneratorService.F / 16 * cos_sq_alpha * (4 + KMZGeneratorService.F * (4 - 3 * cos_sq_alpha))
        L = lamb - (1 - C) * KMZGeneratorService.F * sin_alpha * (
                sigma + C * sin_sigma * (cos2_sigma_m + C * cos_sigma * (-1 + 2 * cos2_sigma_m * cos2_sigma_m)))

        lon2 = KMZGeneratorService.get_radian(lon) + L

        return KMZGeneratorService.get_degree(lon2), KMZGeneratorService.get_degree(lat2)

    @staticmethod
    def coordinate_processing(lng1, lat1, lng2, lat2, width=None, interval=10, high=200, direction=True):
        """返回处理后的航点坐标的集合"""
        # 确保起始点和终止点不在完全相同的水平或垂直线上
        if abs(lat1 - lat2) < 0.00001:  # 如果在同一水平线上
            lat2 += 0.0001  # 添加轻微的纬度差异
        if abs(lng1 - lng2) < 0.00001:  # 如果在同一垂直线上
            lng2 += 0.0001  # 添加轻微的经度差异
            
        # 计算水平和垂直距离
        horizontal_distance = abs(lng1 - lng2)
        vertical_distance = abs(lat1 - lat2)

        shp_width = KMZGeneratorService.get_distance(lng1, lat1, lng2, lat2)    #计算图斑东西两侧的距离
        
        # 如果未提供width参数，根据两点之间的距离动态计算
        if width is None:
            # 设置width为距离的一半
            width = shp_width / 2
            print(f"动态计算width参数: {width}米 (基于距离: {shp_width}米)")

        # 根据覆盖度计算interval
        params_0 = {
            'flight_height': 100,  # 飞行高度100米
            'image_width_px': 5280,  # 图像宽度5280像素
            'image_height_px': 3956,  # 图像高度3956像素
            'focal_length_equiv': 24,  # 等效焦距24mm
            'sensor_type': '4/3'  # 4/3英寸传感器
        }
        result_0 = calculate_ground_coverage(**params_0)

        # 判断图斑长宽是否小于无人机成像的实际长宽，如果小于的话，只需要拍一张照就行了
        if shp_width <= result_0['ground_width_m'] and (width * 2) <= result_0['ground_height_m'] :
            coordinate = KMZGeneratorService.computer_that_lon_lat(lng1,lat1,90,shp_width/2)
            coordinate_list = [coordinate]
            waypoints = [f"{lon},{lat}" for lon, lat in coordinate_list]
            return waypoints

        # 如果图斑东西距离小于南北距离
        if shp_width < width * 2:
            # 两点更接近垂线，生成水平的弓形航线
            direction = False
        else:
            # 两点更接近水平线，生成竖直的弓形航线
            direction = True

        # 两点间距离
        distance = KMZGeneratorService.get_distance(lng1, lat1, lng2, lat2)
        # 计算偏移角
        offset_angle = math.degrees(math.atan((lng1 - lng2) / (lat1 - lat2)))
        # 计算单边的航点数量
        division_num = 0
        one_coordinate_vo_list = []
        two_coordinate_vo_list = []
        coordinate_vos = []
        number = 0

        if direction:
            #根据覆盖度计算interval
            params_1 = {
                'flight_height': 100,  # 飞行高度100米
                'image_width_px': 5280,  # 图像宽度5280像素
                'image_height_px': 3956,  # 图像高度3956像素
                'focal_length_equiv': 24,  # 等效焦距24mm
                'sensor_type': '4/3'  # 4/3英寸传感器
            }
            result_1 = calculate_ground_coverage(**params_1)
            interval_1 = (1 - 0.7) * result_1['ground_height_m']   #计算实际的间隔,旁向重叠率

            #根据航向覆盖度
            chongdie_1 = (1 - 0.7) * result_1['ground_width_m']

            # 长边
            division_num = int(math.ceil((width * 2) / interval_1)) + 1
            one_coordinate_vo_list = []  # 上
            two_coordinate_vo_list = []  # 下
            middle_coordinate_vo_list_1 = []  # 保存中间的所有点
            coordinate_vos = []

            temp = division_num // 2
            # 处理点左边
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
                temp_list = one_coordinate_vo_list.copy()
                one_coordinate_vo_list = two_coordinate_vo_list.copy()
                two_coordinate_vo_list = temp_list
            # 点排序
            if offset_angle < 0:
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
            #根据覆盖度计算interval
            params = {
                'flight_height': 100,  # 飞行高度100米
                'image_width_px': 5280,  # 图像宽度5280像素
                'image_height_px': 3956,  # 图像高度3956像素
                'focal_length_equiv': 24,  # 等效焦距24mm
                'sensor_type': '4/3'  # 4/3英寸传感器
            }
            result = calculate_ground_coverage(**params)
            interval = (1 - 0.7) * result['ground_width_m']   #计算实际的间隔

            #根据航向覆盖度
            chongdie = (1 - 0.7) * result['ground_height_m']

            # 短边
            division_num = int(math.ceil(distance / interval)) + 1
            one_coordinate_vo_list = []  # 保存左侧的所有点
            two_coordinate_vo_list = []  # 保存右侧的所有点
            middle_coordinate_vo_list = [] # 保存中间的所有点
            coordinate_vos = []

            # 计算第一个点左边的坐标
            left_coordinate = KMZGeneratorService.computer_that_lon_lat(lng1, lat1, -90 + offset_angle, width)
            # 计算第一个点右边的坐标
            right_coordinate = KMZGeneratorService.computer_that_lon_lat(lng1, lat1, 90 + offset_angle, width)

            # 判断哪个点在上方
            if lat1 < lat2:  # A下B上
                # 计算出所有点并且进行左右分类
                for i in range(division_num):
                    # 左边
                    left_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate[0],
                                                                                   left_coordinate[1], 0 + offset_angle,
                                                                                   i * interval)
                    one_coordinate_vo_list.append(left_coordinate_vo)

                    # 中间的距离,xhr增加
                    middle_distance = width * 2
                    # 计算需要多少个坐标
                    number = round((middle_distance / chongdie) - 1)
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
                for i in range(division_num):
                    # 左边
                    left_coordinate_vo = KMZGeneratorService.computer_that_lon_lat(left_coordinate[0],
                                                                                   left_coordinate[1],
                                                                                   180 + offset_angle, i * interval)
                    one_coordinate_vo_list.append(left_coordinate_vo)

                    # 中间的距离,xhr增加
                    middle_distance = width * 2
                    # 计算需要多少个坐标
                    number = round((middle_distance / chongdie) - 1)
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
            flag = False
            for i in range(len(one_coordinate_vo_list)):
                if flag:
                    # 从右往左
                    coordinate_vos.append(two_coordinate_vo_list[i])
                    
                    if i % 2 != 0:
                        reversed_slice = middle_coordinate_vo_list[i * number : (i + 1) * number][::-1] #倒过来，即从北向南
                        for m in range(len(reversed_slice)):
                            coordinate_vos.append(reversed_slice[m])
                    
                    coordinate_vos.append(one_coordinate_vo_list[i])
                    flag = False
                else:
                    # 从左往右
                    coordinate_vos.append(one_coordinate_vo_list[i])
                    
                    if i % 2 == 0:
                        for m in range(number):
                            if i*number + m < len(middle_coordinate_vo_list):
                                coordinate_vos.append(middle_coordinate_vo_list[i*number + m])
                    
                    coordinate_vos.append(two_coordinate_vo_list[i])
                    flag = True

        waypoints = [f"{lon},{lat}" for lon, lat in coordinate_vos]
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
        kml += '      <wpml:globalRTHHeight>100</wpml:globalRTHHeight>\n'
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
        kml += '      <wpml:globalHeight>100.6</wpml:globalHeight>\n'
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
            kml += '      <Placemark>\n'
            kml += '        <Point>\n'
            kml += '          <coordinates>\n'
            kml += f'            {waypoint}\n'
            kml += '          </coordinates>\n'
            kml += '        </Point>\n'
            kml += f'        <wpml:index>{index}</wpml:index>\n'
            kml += '        <wpml:ellipsoidHeight>100.6</wpml:ellipsoidHeight>\n'
            kml += '        <wpml:height>100.6</wpml:height>\n'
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
            kml += '        <wpml:useGlobalHeight>1</wpml:useGlobalHeight>\n'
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
            kml += '              <wpml:aircraftHeading>0</wpml:aircraftHeading>\n'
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
            kml += '              <wpml:gimbalPitchRotateAngle>0</wpml:gimbalPitchRotateAngle>\n'
            kml += '              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>\n'
            kml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            kml += '              <wpml:gimbalYawRotateEnable>0</wpml:gimbalYawRotateEnable>\n'
            kml += '              <wpml:gimbalYawRotateAngle>0</wpml:gimbalYawRotateAngle>\n'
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
            # 新增 actionId 为 3 的动作
            kml += '          <wpml:action>\n'
            kml += '            <wpml:actionId>3</wpml:actionId>\n'
            kml += '            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>\n'
            kml += '            <wpml:actionActuatorFuncParam>\n'
            kml += '              <wpml:gimbalPitchRotateAngle>-88.005</wpml:gimbalPitchRotateAngle>\n'
            kml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            yaw_angle = 0.208 if index == 0 else 0
            kml += f'              <wpml:gimbalYawRotateAngle>{yaw_angle}</wpml:gimbalYawRotateAngle>\n'
            kml += '              <wpml:focusX>0</wpml:focusX>\n'
            kml += '              <wpml:focusY>0</wpml:focusY>\n'
            kml += '              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>\n'
            kml += '              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>\n'
            kml += '              <wpml:focalLength>24</wpml:focalLength>\n'
            kml += f'              <wpml:aircraftHeading>{yaw_angle}</wpml:aircraftHeading>\n'
            kml += '              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>\n'
            kml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            kml += '              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>\n'
            kml += '              <wpml:payloadLensIndex>visable</wpml:payloadLensIndex>\n'
            kml += '              <wpml:targetAngle>0</wpml:targetAngle>\n'
            action_uuid = str(uuid.uuid4()) if index == 0 else str(uuid.uuid4())
            kml += f'              <wpml:actionUUID>{action_uuid}</wpml:actionUUID>\n'
            kml += '              <wpml:imageWidth>0</wpml:imageWidth>\n'
            kml += '              <wpml:imageHeight>0</wpml:imageHeight>\n'
            kml += '              <wpml:AFPos>0</wpml:AFPos>\n'
            kml += '              <wpml:gimbalPort>0</wpml:gimbalPort>\n'
            kml += '              <wpml:orientedCameraType>80</wpml:orientedCameraType>\n'
            oriented_file_path = '86d8125b-c4f8-4564-ac4d-60864053ab0d' if index == 0 else 'b217f4ea-f02e-4370-9283-d60959124f7a'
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
            parts = wp.strip().split(',')
            if len(parts) != 2:
                raise ValueError(f"无效的经纬度格式: {wp}")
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
        wpml += '      <wpml:globalRTHHeight>100</wpml:globalRTHHeight>\n'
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
            wpml += '      <Placemark>\n'
            wpml += '        <Point>\n'
            wpml += '          <coordinates>\n'
            wpml += f'            {waypoint}\n'
            wpml += '          </coordinates>\n'
            wpml += '        </Point>\n'
            wpml += f'        <wpml:index>{index}</wpml:index>\n'
            wpml += '        <wpml:executeHeight>100.6</wpml:executeHeight>\n'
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
            wpml += '              <wpml:aircraftHeading>0</wpml:aircraftHeading>\n'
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
            wpml += '              <wpml:gimbalPitchRotateAngle>0</wpml:gimbalPitchRotateAngle>\n'
            wpml += '              <wpml:gimbalRollRotateEnable>0</wpml:gimbalRollRotateEnable>\n'
            wpml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            wpml += '              <wpml:gimbalYawRotateEnable>0</wpml:gimbalYawRotateEnable>\n'
            wpml += '              <wpml:gimbalYawRotateAngle>0</wpml:gimbalYawRotateAngle>\n'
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
            # 新增 actionId 为 3 的动作
            wpml += '          <wpml:action>\n'
            wpml += '            <wpml:actionId>3</wpml:actionId>\n'
            wpml += '            <wpml:actionActuatorFunc>orientedShoot</wpml:actionActuatorFunc>\n'
            wpml += '            <wpml:actionActuatorFuncParam>\n'
            wpml += '              <wpml:gimbalPitchRotateAngle>-88.005</wpml:gimbalPitchRotateAngle>\n'
            wpml += '              <wpml:gimbalRollRotateAngle>0</wpml:gimbalRollRotateAngle>\n'
            yaw_angle = 0.208 if index == 0 else 0
            wpml += f'              <wpml:gimbalYawRotateAngle>{yaw_angle}</wpml:gimbalYawRotateAngle>\n'
            wpml += '              <wpml:focusX>0</wpml:focusX>\n'
            wpml += '              <wpml:focusY>0</wpml:focusY>\n'
            wpml += '              <wpml:focusRegionWidth>0</wpml:focusRegionWidth>\n'
            wpml += '              <wpml:focusRegionHeight>0</wpml:focusRegionHeight>\n'
            wpml += '              <wpml:focalLength>24</wpml:focalLength>\n'
            wpml += f'              <wpml:aircraftHeading>{yaw_angle}</wpml:aircraftHeading>\n'
            wpml += '              <wpml:accurateFrameValid>0</wpml:accurateFrameValid>\n'
            wpml += '              <wpml:payloadPositionIndex>0</wpml:payloadPositionIndex>\n'
            wpml += '              <wpml:useGlobalPayloadLensIndex>1</wpml:useGlobalPayloadLensIndex>\n'
            wpml += '              <wpml:payloadLensIndex>visable</wpml:payloadLensIndex>\n'
            wpml += '              <wpml:targetAngle>0</wpml:targetAngle>\n'
            action_uuid = str(uuid.uuid4()) if index == 0 else str(uuid.uuid4())
            wpml += f'              <wpml:actionUUID>{action_uuid}</wpml:actionUUID>\n'
            wpml += '              <wpml:imageWidth>0</wpml:imageWidth>\n'
            wpml += '              <wpml:imageHeight>0</wpml:imageHeight>\n'
            wpml += '              <wpml:AFPos>0</wpml:AFPos>\n'
            wpml += '              <wpml:gimbalPort>0</wpml:gimbalPort>\n'
            wpml += '              <wpml:orientedCameraType>80</wpml:orientedCameraType>\n'
            oriented_file_path = '86d8125b-c4f8-4564-ac4d-60864053ab0d' if index == 0 else 'b217f4ea-f02e-4370-9283-d60959124f7a'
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
                project_temp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'temp')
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

    def generate_kmz(self, route_name, start_point, end_point, width=None):
        """生成KMZ文件

        Args:
            route_name: 航线名称
            start_point: 起点坐标 [经度, 纬度]
            end_point: 终点坐标 [经度, 纬度]
            width: 航线宽度参数，如果不提供则动态计算

        Returns:
            tuple: (KMZ文件路径, 文件名)
        """
        try:
            # 解析坐标，确保是 float 类型
            lng1 = float(start_point['longitude'])
            lat1 = float(start_point['latitude'])
            lng2 = float(end_point['longitude'])
            lat2 = float(end_point['latitude'])

            # 使用固定的英文名称和UUID，避免使用中文或特殊字符
            sanitized_route_name = "Wayline"

            # 如果未提供width，将在coordinate_processing中动态计算
            # width参数会传递给coordinate_processing函数

            # 将前端传入的经纬度转换为列表格式，适配新的航线生成逻辑
            start_point_list = [lng1, lat1]
            end_point_list = [lng2, lat2]

            # 生成航点 - 使用单图斑模式，但采用新的coordinate_processing函数
            waypoints = self.coordinate_processing(lng1, lat1, lng2, lat2, width)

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
            print(f"====== 开始解析KMZ文件: {kmz_filename} ======")
            found_kmz_path = None
            project_temp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'temp')
            input_uuid = kmz_filename
            if kmz_filename.endswith('.kmz'):
                input_uuid = kmz_filename[:-4]  # 移除.kmz后缀
                
            # 每次生成新的临时提取目录，确保不会干扰到之前的提取
            import shutil
            extract_id = uuid.uuid4().hex[:8]
            temp_extract_dir = os.path.join(self.output_dir, f'kmz_extract_temp_{extract_id}')
            
            # 清理之前可能存在的同名临时目录
            if os.path.exists(temp_extract_dir):
                shutil.rmtree(temp_extract_dir)
            
            print(f"正在为请求 {kmz_filename} 创建临时提取目录: {temp_extract_dir}")
            
            # 存储search_locations用于调试
            search_locations = []
            
            # 步骤1: 尝试在原始位置查找完整的KMZ文件路径
            kmz_path = os.path.join(self.output_dir, kmz_filename)
            if os.path.exists(kmz_path):
                found_kmz_path = kmz_path
                search_locations.append(f"在output_dir找到KMZ文件: {kmz_path}")
                print(search_locations[-1])
            
            # 步骤2: 尝试作为完整文件名在temp目录中查找
            if not found_kmz_path:
                temp_kmz_path = os.path.join(project_temp_dir, kmz_filename)
                if os.path.exists(temp_kmz_path):
                    found_kmz_path = temp_kmz_path
                    search_locations.append(f"在项目temp目录找到精确匹配的KMZ文件: {temp_kmz_path}")
                    print(search_locations[-1])

            # 步骤3: 在temp目录中查找所有kmz文件，检查文件名是否包含请求的ID
            if not found_kmz_path and os.path.exists(project_temp_dir):
                for filename in os.listdir(project_temp_dir):
                    if filename.endswith('.kmz') and input_uuid in filename:
                        found_kmz_path = os.path.join(project_temp_dir, filename)
                        search_locations.append(f"通过文件名匹配找到KMZ文件: {found_kmz_path}")
                        print(search_locations[-1])
                        break
            
            # 步骤4: 查找route_map.json中的映射
            route_map_file = os.path.join(project_temp_dir, 'route_map.json')
            if not found_kmz_path and os.path.exists(route_map_file):
                try:
                    with open(route_map_file, 'r', encoding='utf-8') as f:
                        route_map = json.load(f)
                    
                    search_locations.append(f"加载映射表: {route_map_file}")
                    print(search_locations[-1])
                    
                    # 查找ID对应的name
                    if input_uuid in route_map:
                        wayline_name = route_map[input_uuid]
                        search_locations.append(f"找到航线名称: ID {input_uuid} -> 名称 {wayline_name}")
                        print(search_locations[-1])
                        
                        # 直接拼接文件名
                        if not wayline_name.endswith('.kmz'):
                            kmz_filename = f"{wayline_name}.kmz"
                        else:
                            kmz_filename = wayline_name
                        
                        kmz_path = os.path.join(project_temp_dir, kmz_filename)
                        
                        # 检查文件是否存在
                        if os.path.exists(kmz_path):
                            found_kmz_path = kmz_path
                            search_locations.append(f"找到KMZ文件: {found_kmz_path}")
                            print(search_locations[-1])
                        else:
                            search_locations.append(f"KMZ文件不存在: {kmz_path}，尝试查找匹配的文件")
                            print(search_locations[-1])
                            
                            # 尝试查找包含航线名称的文件
                            for filename in os.listdir(project_temp_dir):
                                if filename.endswith('.kmz') and wayline_name in filename:
                                    matched_path = os.path.join(project_temp_dir, filename)
                                    found_kmz_path = matched_path
                                    search_locations.append(f"找到匹配的KMZ文件: {found_kmz_path}")
                                    print(search_locations[-1])
                                    break
                except Exception as e:
                    search_locations.append(f"读取映射表出错: {e}")
                    print(search_locations[-1])
            
            # 步骤5: 如果是grid格式，尝试提取grid ID并查找相关文件
            if not found_kmz_path and "grid" in input_uuid:
                try:
                    # 提取grid后面的数字部分
                    grid_parts = re.findall(r'grid(\d+)', input_uuid)
                    if grid_parts:
                        grid_id = grid_parts[0]
                        search_locations.append(f"提取到grid ID: {grid_id}")
                        print(search_locations[-1])
                        
                        # 在temp目录下查找包含此grid ID的文件
                        for filename in os.listdir(project_temp_dir):
                            if filename.endswith('.kmz') and f"grid{grid_id}" in filename:
                                found_kmz_path = os.path.join(project_temp_dir, filename)
                                search_locations.append(f"找到网格ID {grid_id}对应的KMZ文件: {found_kmz_path}")
                                print(search_locations[-1])
                                break
                except Exception as e:
                    search_locations.append(f"提取grid ID出错: {e}")
                    print(search_locations[-1])
            
            # 步骤6: 如果仍未找到，尝试在temp目录下找最新的KMZ文件作为最后的备选
            if not found_kmz_path and os.path.exists(project_temp_dir):
                kmz_files = [f for f in os.listdir(project_temp_dir) if f.endswith('.kmz')]
                if kmz_files:
                    # 按修改时间排序文件，取最新的
                    newest_file = max(kmz_files, key=lambda f: os.path.getmtime(os.path.join(project_temp_dir, f)))
                    found_kmz_path = os.path.join(project_temp_dir, newest_file)
                    search_locations.append(f"未找到匹配文件，使用最新的KMZ文件: {found_kmz_path}")
                    print(search_locations[-1])
            
            # 如果找不到KMZ文件，则抛出异常
            if not found_kmz_path:
                search_locations.append(f"所有查找方法都失败，未找到KMZ文件: {kmz_filename}")
                print(search_locations[-1])
                search_locations.append(f"项目temp目录内容:")
                print(search_locations[-1])
                
                if os.path.exists(project_temp_dir):
                    for f in os.listdir(project_temp_dir):
                        search_locations.append(f"  {f}")
                        print(search_locations[-1])
                else:
                    search_locations.append("  [项目temp目录不存在]")
                    print(search_locations[-1])
                
                # 记录所有查找步骤的日志，方便排查
                print("\n=== 文件查找历史 ===")
                for i, location in enumerate(search_locations):
                    print(f"{i+1}. {location}")
                print("=== 查找结束 ===\n")
                
                raise FileNotFoundError(f"找不到KMZ文件: {kmz_filename}")
            
            print(f"最终使用的KMZ文件路径: {found_kmz_path}")
            
            # 创建临时目录用于解压KMZ文件
            os.makedirs(temp_extract_dir, exist_ok=True)

            try:
                # 解压KMZ文件
                with zipfile.ZipFile(found_kmz_path, 'r') as zip_ref:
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
                
                # 保存航线ID到文件路径的映射
                try:
                    # 读取现有的映射数据
                    route_map_data = {"routeMappings": []}
                    if os.path.exists(route_map_file):
                        with open(route_map_file, 'r', encoding='utf-8') as f:
                            try:
                                route_map_data = json.load(f)
                            except json.JSONDecodeError:
                                print(f"映射文件格式错误，将创建新的映射表")
                                route_map_data = {"routeMappings": []}
                    
                    # 确保有routeMappings数组
                    if "routeMappings" not in route_map_data or not isinstance(route_map_data["routeMappings"], list):
                        route_map_data["routeMappings"] = []
                    
                    # 检查是否已存在该ID的映射
                    found = False
                    for i, mapping in enumerate(route_map_data["routeMappings"]):
                        if mapping.get("id") == input_uuid:
                            # 更新现有映射
                            route_map_data["routeMappings"][i] = {
                                "id": input_uuid,
                                "name": os.path.basename(found_kmz_path),
                                "filename": found_kmz_path
                            }
                            found = True
                            break
                    
                    # 如果不存在，添加新映射
                    if not found:
                        route_map_data["routeMappings"].append({
                            "id": input_uuid,
                            "name": os.path.basename(found_kmz_path),
                            "filename": found_kmz_path
                        })
                    
                    # 为了向后兼容，也保存旧格式的映射
                    route_map_data[input_uuid] = found_kmz_path
                    route_map_data[f"{input_uuid}_file"] = found_kmz_path
                    
                    # 保存到文件
                    with open(route_map_file, 'w', encoding='utf-8') as f:
                        json.dump(route_map_data, f, ensure_ascii=False, indent=2)
                    
                    print(f"更新了映射表: {route_map_file}")
                    print(f"添加/更新映射: {input_uuid} -> {found_kmz_path}")
                except Exception as e:
                    print(f"更新映射表出错: {e}")
                
                print(f"成功解析航线坐标，共 {len(waypoints)} 个航点")
                if len(waypoints) > 0:
                    print(f"第一个航点: 经度={waypoints[0]['longitude']}, 纬度={waypoints[0]['latitude']}")
                    print(f"最后一个航点: 经度={waypoints[-1]['longitude']}, 纬度={waypoints[-1]['latitude']}")
                
                return waypoints
            finally:
                # 清理临时目录
                if os.path.exists(temp_extract_dir):
                    shutil.rmtree(temp_extract_dir)

        except Exception as e:
            print(f"解析KMZ文件坐标时出错: {str(e)}")
            import traceback
            print(traceback.format_exc())
            raise e