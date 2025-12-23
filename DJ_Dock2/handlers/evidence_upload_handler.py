"""
举证成果上传处理器
结合用户提供的上传测试代码，实现文件上传到阿里云OSS和举证成果提交
支持从JFIF/JPEG图片EXIF信息中动态提取拍摄数据
"""

import json
import logging
import tornado.web
import tornado.ioloop
import os
import tempfile
import uuid
from datetime import datetime
import hashlib
import requests
import oss2
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import urllib3

# 禁用SSL警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class EvidenceUploadHandler(tornado.web.RequestHandler):
    def initialize(self, config):
        """初始化处理器"""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # 从配置文件读取阿里云OSS配置
        self.oss_config = self.config.get('EVIDENCE_OSS', {})
        
        # 国土调查系统配置
        self.evidence_config = {
            'token_url': 'https://hngtdcy.cn:4443/webapi/token',
            'submit_url': 'https://hngtdcy.cn:4443/webapi/HNZXJZ/SubmitCG',
            'credentials': {
                'username': '059148D3-8F11-1B4D-4F2C-08B9971E82EC',
                'password': 'fc07a82a20b3e0540534ccdcba9f5249',
                'grant_type': 'password',
                'client_id': 'web',
                'client_secret': 'e46232c20609435eba54b7576de935dd',
                'loginPT': 'WrjCC'
            }
        }

    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, Content-Type")
        self.set_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")

    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    async def post(self):
        """处理文件上传请求"""
        try:
            self.logger.info("收到举证成果上传请求")
            
            # 获取上传的文件
            if 'file' not in self.request.files:
                self.set_status(400)
                self.write({
                    'success': False,
                    'message': '未找到上传的文件'
                })
                return

            file_info = self.request.files['file'][0]
            file_data = file_info['body']
            file_name = file_info['filename']
            content_type = file_info['content_type']

            # 获取任务数据
            task_data_str = self.get_argument('task_data', '{}')
            try:
                task_data = json.loads(task_data_str)
            except json.JSONDecodeError:
                task_data = {}

            self.logger.info(f"上传文件: {file_name}, 大小: {len(file_data)} bytes")
            self.logger.info(f"任务数据: {task_data}")

            # 验证文件类型
            if not content_type.startswith('image/'):
                self.set_status(400)
                self.write({
                    'success': False,
                    'message': '只支持图片文件上传'
                })
                return

            # 创建临时文件
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_name)[1]) as temp_file:
                temp_file.write(file_data)
                temp_file_path = temp_file.name

            try:
                # 提取EXIF数据
                exif_data = self.extract_exif_data(temp_file_path)
                self.logger.info(f"EXIF数据提取完成: {exif_data}")

                # 计算文件哈希值
                file_hash = self.compute_sm3_hash(temp_file_path)
                self.logger.info(f"文件SM3哈希值: {file_hash}")

                # 上传文件到OSS
                file_url = await tornado.ioloop.IOLoop.current().run_in_executor(
                    None, self.upload_to_oss, temp_file_path, exif_data
                )

                if not file_url:
                    raise Exception("文件上传到OSS失败")

                self.logger.info(f"文件上传到OSS成功: {file_url}")

                # 获取访问令牌
                access_token = await tornado.ioloop.IOLoop.current().run_in_executor(
                    None, self.get_access_token
                )

                if not access_token:
                    raise Exception("获取访问令牌失败")

                # 提交举证成果
                submit_result = await tornado.ioloop.IOLoop.current().run_in_executor(
                    None, self.submit_evidence, access_token, temp_file_path, file_url, task_data, exif_data
                )

                # 检查提交结果，只有成功才返回200状态码
                if submit_result.get('success', False):
                    # 提交成功
                    self.write({
                        'success': True,
                        'message': '举证成果上传成功',
                        'data': {
                            'file_url': file_url,
                            'file_hash': file_hash,
                            'submit_result': submit_result
                        }
                    })
                else:
                    # 提交失败，返回400状态码
                    self.set_status(400)
                    self.write({
                        'success': False,
                        'message': f"举证成果提交失败: {submit_result.get('message', '未知错误')}",
                        'error_code': submit_result.get('code'),
                        'error_details': submit_result.get('error_details'),
                        'data': {
                            'file_url': file_url,
                            'file_hash': file_hash,
                            'submit_result': submit_result
                        }
                    })

            finally:
                # 清理临时文件
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)

        except Exception as e:
            self.logger.error(f"举证成果上传失败: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                'success': False,
                'message': f'上传失败: {str(e)}'
            })

    def extract_exif_data(self, file_path):
        """从图片中提取EXIF数据（支持JFIF和MPO格式）"""
        try:
            with Image.open(file_path) as img:
                # 获取基本图片信息
                width, height = img.size
                img_format = img.format.lower() if img.format else 'jpg'
                
                # 初始化返回数据
                exif_data = {
                    'width': width,
                    'height': height,
                    'format': img_format,
                    'longitude': None,
                    'latitude': None,
                    'altitude': None,
                    'datetime': None,
                    'focal_length': None,
                    'orientation': None,
                    'camera_make': None,
                    'camera_model': None
                }
                
                self.logger.info(f"图片格式: {img.format}, 尺寸: {width}x{height}")
                
                # 提取EXIF数据 - 先尝试标准方法
                exifdata = img.getexif()
                if exifdata is not None:
                    for tag_id, value in exifdata.items():
                        tag = TAGS.get(tag_id, tag_id)
                        
                        if tag == 'DateTime':
                            exif_data['datetime'] = value
                        elif tag == 'FocalLength':
                            exif_data['focal_length'] = float(value) if isinstance(value, (int, float)) else None
                        elif tag == 'Orientation':
                            exif_data['orientation'] = value
                        elif tag == 'Make':
                            exif_data['camera_make'] = value
                        elif tag == 'Model':
                            exif_data['camera_model'] = value
                        elif tag == 'GPSInfo':
                            # 处理GPS信息
                            gps_data = self._extract_gps_data(value)
                            exif_data.update(gps_data)
                
                # 对于MPO格式，尝试使用_getexif方法获取GPS数据
                if (not exif_data['longitude'] or not exif_data['latitude']) and img_format == 'mpo':
                    self.logger.info("标准EXIF方法未获取到GPS，尝试MPO专用方法")
                    try:
                        exif_dict = img._getexif()
                        if exif_dict:
                            self.logger.info(f"_getexif返回的原始数据: {exif_dict}")
                            # 查找可能的GPS相关键值
                            gps_keys = {k: v for k, v in exif_dict.items() if k in [1, 2, 3, 4, 6, 18]}
                            self.logger.info(f"找到的GPS相关键值: {gps_keys}")
                            gps_data = self._extract_mpo_gps_data(exif_dict)
                            exif_data.update(gps_data)
                    except Exception as e:
                        self.logger.warning(f"MPO GPS提取失败: {str(e)}")
                
                self.logger.info(f"提取EXIF数据: {exif_data}")
                return exif_data
                
        except Exception as e:
            self.logger.warning(f"提取EXIF数据失败: {str(e)}")
            # 返回基本信息
            try:
                with Image.open(file_path) as img:
                    width, height = img.size
                    return {
                        'width': width,
                        'height': height,
                        'format': img.format.lower() if img.format else 'jpg',
                        'longitude': None,
                        'latitude': None,
                        'altitude': None,
                        'datetime': None,
                        'focal_length': None,
                        'orientation': None,
                        'camera_make': None,
                        'camera_model': None
                    }
            except:
                return {}

    def _extract_gps_data(self, gps_info):
        """提取GPS数据（支持多种格式）"""
        gps_data = {'longitude': None, 'latitude': None, 'altitude': None}
        
        try:
            # 处理不同类型的GPS信息
            if isinstance(gps_info, dict):
                # 标准EXIF GPS格式
                for key, value in gps_info.items():
                    decoded_key = GPSTAGS.get(key, key)
                    
                    if decoded_key == 'GPSLatitude':
                        lat = self._convert_to_degrees(value)
                        lat_ref = gps_info.get(1)  # GPSLatitudeRef
                        if lat and lat_ref:
                            gps_data['latitude'] = lat if lat_ref == 'N' else -lat
                            
                    elif decoded_key == 'GPSLongitude':
                        lon = self._convert_to_degrees(value)
                        lon_ref = gps_info.get(3)  # GPSLongitudeRef
                        if lon and lon_ref:
                            gps_data['longitude'] = lon if lon_ref == 'E' else -lon
                            
                    elif decoded_key == 'GPSAltitude':
                        altitude = float(value) if isinstance(value, (int, float)) else None
                        gps_data['altitude'] = altitude
            
            elif isinstance(gps_info, int):
                # MPO格式可能返回偏移量，暂时无法直接解析
                self.logger.info(f"检测到MPO格式GPS偏移量: {gps_info}，暂时无法解析具体坐标")
                # 可以在这里添加更复杂的MPO GPS解析逻辑
                
            else:
                self.logger.warning(f"未知的GPS数据格式: {type(gps_info)}")
                    
        except Exception as e:
            self.logger.warning(f"GPS数据提取失败: {str(e)}")
            
        return gps_data

    def _extract_mpo_gps_data(self, exif_dict):
        """提取MPO格式的GPS数据"""
        gps_data = {'longitude': None, 'latitude': None, 'altitude': None}
        
        try:
            # MPO格式的GPS数据嵌套在GPSInfo字典中（键34853）
            gps_info = exif_dict.get(34853)  # GPSInfo标签
            
            if not gps_info or not isinstance(gps_info, dict):
                self.logger.warning("MPO格式未找到GPS信息字典")
                return gps_data
            
            self.logger.info(f"找到MPO GPS信息字典: {gps_info}")
            
            # GPS数据字典中的标准字段：
            # 1: 'N'/'S' - 纬度标识
            # 2: (度, 分, 秒) - 纬度
            # 3: 'E'/'W' - 经度标识  
            # 4: (度, 分, 秒) - 经度
            # 6: 高度值
            
            lat_ref = gps_info.get(1)      # GPSLatitudeRef
            lat_dms = gps_info.get(2)      # GPSLatitude
            lon_ref = gps_info.get(3)      # GPSLongitudeRef
            lon_dms = gps_info.get(4)      # GPSLongitude  
            altitude = gps_info.get(6)     # GPSAltitude
            
            self.logger.info(f"MPO GPS原始数据: lat_ref={lat_ref}, lat_dms={lat_dms}, lon_ref={lon_ref}, lon_dms={lon_dms}, alt={altitude}")
            
            # 转换纬度
            if lat_dms and isinstance(lat_dms, tuple) and len(lat_dms) >= 3:
                lat_decimal = self._dms_to_decimal(lat_dms)
                if lat_decimal and lat_ref:
                    gps_data['latitude'] = lat_decimal if lat_ref == 'N' else -lat_decimal
                    self.logger.info(f"解析纬度: {lat_dms} {lat_ref} = {gps_data['latitude']:.7f}")
            
            # 转换经度  
            if lon_dms and isinstance(lon_dms, tuple) and len(lon_dms) >= 3:
                lon_decimal = self._dms_to_decimal(lon_dms)
                if lon_decimal and lon_ref:
                    gps_data['longitude'] = lon_decimal if lon_ref == 'E' else -lon_decimal
                    self.logger.info(f"解析经度: {lon_dms} {lon_ref} = {gps_data['longitude']:.7f}")
            
            # 转换高度
            if altitude and isinstance(altitude, (int, float)):
                gps_data['altitude'] = float(altitude)
                self.logger.info(f"解析高度: {altitude} 米")
            else:
                self.logger.debug(f"高度数据类型: {type(altitude)}, 值: {altitude}")
                
        except Exception as e:
            self.logger.warning(f"MPO GPS数据解析失败: {str(e)}")
            
        return gps_data

    def _dms_to_decimal(self, dms_tuple):
        """将度分秒格式转换为十进制度"""
        try:
            if len(dms_tuple) >= 3:
                degrees = float(dms_tuple[0])
                minutes = float(dms_tuple[1]) 
                seconds = float(dms_tuple[2])
                decimal = degrees + minutes/60.0 + seconds/3600.0
                return decimal
            return None
        except:
            return None

    def _calculate_35mm_equivalent(self, actual_focal_length):
        """计算35mm等效焦距"""
        try:
            if isinstance(actual_focal_length, (int, float)) and actual_focal_length > 0:
                # DJI M3D的传感器尺寸约为13.2x8.8mm，裁剪系数约为2.6
                # 35mm等效焦距 = 实际焦距 × 裁剪系数
                crop_factor = 2.6  # DJI M3D的裁剪系数
                equivalent_focal_length = int(actual_focal_length * crop_factor)
                self.logger.info(f"焦距转换: {actual_focal_length}mm实际 → {equivalent_focal_length}mm等效")
                return equivalent_focal_length
            return 35  # 默认值
        except:
            return 35

    def _convert_to_degrees(self, value):
        """将GPS坐标从度分秒转换为十进制度"""
        try:
            if isinstance(value, (list, tuple)) and len(value) >= 3:
                degrees = float(value[0])
                minutes = float(value[1])
                seconds = float(value[2])
                return degrees + (minutes / 60.0) + (seconds / 3600.0)
            return None
        except:
            return None

    def compute_sm3_hash(self, file_path):
        """计算文件的SM3哈希值"""
        try:
            from gmssl import sm3
            
            with open(file_path, 'rb') as f:
                file_data = f.read()
            
            byte_list = list(file_data)
            return sm3.sm3_hash(byte_list)
            
        except ImportError:
            # 如果没有gmssl库，使用MD5作为替代
            self.logger.warning("gmssl库未安装，使用MD5哈希替代")
            with open(file_path, 'rb') as f:
                return hashlib.md5(f.read()).hexdigest()

    def upload_to_oss(self, file_path, exif_data):
        """上传文件到阿里云OSS"""
        try:
            # 使用已提取的EXIF数据
            width = exif_data.get('width', 2048)
            height = exif_data.get('height', 1365)
            img_format = exif_data.get('format', 'jpg')

            # 生成文件名: 宽度x高度.格式
            file_name = f"{width}x{height}.{img_format}"
            object_name = f"images/{file_name}"

            # 读取文件内容
            with open(file_path, 'rb') as f:
                file_content = f.read()

            # 创建OSS认证对象
            auth = oss2.Auth(self.oss_config['access_key_id'], self.oss_config['access_key_secret'])
            bucket = oss2.Bucket(auth, f"https://{self.oss_config['endpoint']}", self.oss_config['bucket_name'])

            self.logger.info(f"上传图片到OSS: {object_name} ({width}x{height} {img_format.upper()})")

            # 上传文件内容
            result = bucket.put_object(object_name, file_content)

            if result.status == 200:
                # 生成可访问的URL
                file_url = f"https://{self.oss_config['bucket_name']}.{self.oss_config['endpoint']}/{object_name}"
                self.logger.info(f"OSS上传成功! URL: {file_url}")
                return file_url
            else:
                self.logger.error(f"OSS上传失败，状态码: {result.status}")
                return None

        except Exception as e:
            self.logger.error(f"OSS上传过程中出错: {str(e)}")
            return None

    def get_access_token(self):
        """获取访问令牌"""
        try:
            headers = {'Content-Type': 'application/x-www-form-urlencoded'}
            
            response = requests.post(
                self.evidence_config['token_url'], 
                data=self.evidence_config['credentials'], 
                headers=headers,
                verify=False  # 忽略SSL证书验证
            )
            response.raise_for_status()
            
            result = response.json()
            access_token = result.get('access_token')
            
            if access_token:
                self.logger.info("获取访问令牌成功")
                return access_token
            else:
                self.logger.error("响应中未找到access_token")
                return None
                
        except Exception as e:
            self.logger.error(f"获取访问令牌失败: {str(e)}")
            return None

    def submit_evidence(self, access_token, file_path, file_url, task_data, exif_data):
        """提交举证成果"""
        try:
            file_hash = self.compute_sm3_hash(file_path)
            
            # 从EXIF数据中获取拍摄信息，如果没有则使用默认值
            longitude = exif_data.get('longitude')
            latitude = exif_data.get('latitude')
            altitude = exif_data.get('altitude')
            focal_length = exif_data.get('focal_length')
            datetime_str = exif_data.get('datetime')
            
            # 处理拍摄时间
            if datetime_str:
                try:
                    # 尝试解析EXIF中的时间格式: "YYYY:MM:DD HH:MM:SS"
                    dt = datetime.strptime(datetime_str, "%Y:%m:%d %H:%M:%S")
                    formatted_datetime = dt.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    formatted_datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            else:
                formatted_datetime = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 处理焦距（35mm等效焦距）
            if focal_length:
                # 如果有焦距信息，使用实际值，否则使用默认值
                focal_length_35mm = int(focal_length)
            else:
                focal_length_35mm = 35  # 默认35mm焦距
            
            # 处理坐标，如果没有GPS信息则使用任务数据中的坐标或默认坐标
            if not longitude or not latitude:
                self.logger.warning("图片中没有GPS信息，使用默认坐标")
                longitude = task_data.get('longitude', 112.4109289)
                latitude = task_data.get('latitude', 27.9232148)
            
            # 处理高度信息
            relative_height = 100.0  # 默认相对高度
            absolute_height = altitude if altitude else 150.0  # 绝对高度
            
            # 从任务数据中获取关键字段
            # XZQDM: 行政区代码 (如 "430103")
            xzqdm = task_data.get('xzqdm', '430103')
            
            # TBBH: 图斑编号 - 优先使用业务图斑编码(spot_code/jcbh)，而非内部ID(tbbsm)
            tbbh = task_data.get('spot_code', task_data.get('tbbsm', 'DEFAULT_TBBH'))
            
            # PSRY: 拍摄人员 (如 "梁训嘉")
            psry = task_data.get('operators', task_data.get('operator', '系统用户'))
            
            self.logger.info(f"任务数据字段提取: XZQDM={xzqdm}, TBBH={tbbh}, PSRY={psry}")
            
            # 构建提交数据（字段名使用小写，与测试代码保持一致）
            data = {
                "key": "35BFC58BA3890B1A7C07378DED972999",
                "xzqdm": xzqdm,  # 行政区代码
                "tbbh": tbbh,    # 图斑编号
                "Jsondata": [
                    {
                        "xzqdm": xzqdm,                           # 行政区代码 (如 430103) - 使用小写以匹配测试代码
                        "fjmode": 7,                             # 无人机照片
                        "longitude": round(float(longitude), 7),  # 保留7位小数
                        "latitude": round(float(latitude), 7),   # 保留7位小数
                        "psjd": int(round(task_data.get('aircraft_heading', task_data.get('yaw', 0)))),       # 飞机朝向角度 (int32, [0,360]) - 正北0°
                        "pshgj": int(task_data.get('gimbal_roll', task_data.get('roll', 0))),               # 云台横滚角 (int32, [-180,180])
                        "psfyj": int(round(task_data.get('gimbal_pitch', task_data.get('pitch', -89)))),    # 云台俯仰角 (int32, [-90,0]) - 几乎垂直朝下
                        "xdgd": round(task_data.get('flight_height', 135), 2),                       # 飞行高度 (KMZ精确值: 135米)
                        "jdgd": round(absolute_height, 2),                                           # 拍摄绝对高度
                        "psjj": int(task_data.get('focal_length_35mm', 62)),                        # 35mm等效焦距 (int32, mm)
                        "fjyskd": int(exif_data.get('width', 2048)),   # 附件原始宽度 (int32)
                        "fjysgd": int(exif_data.get('height', 1365)), # 附件原始高度 (int32)
                        "psry": psry,                            # 拍摄人员 (如 梁训嘉)
                        "pssj": formatted_datetime,               # 拍摄时间
                        "fjhxz": file_hash,                       # 附件哈希值
                        "url": file_url                           # 附件云存储路径
                    }
                ]
            }
            
            self.logger.info(f"构建的提交数据: {json.dumps(data, ensure_ascii=False, indent=2)}")

            headers = {
                "Authorization": f"bearer {access_token}",
                "Content-Type": "application/json"
            }

            self.logger.info("正在提交举证成果...")
            response = requests.post(
                self.evidence_config['submit_url'], 
                json=data, 
                headers=headers,
                verify=False  # 忽略SSL证书验证
            )
            response.raise_for_status()

            result = response.json()
            self.logger.info(f"举证成果提交响应: {result}")
            
            # 根据接口文档，code=200表示成功，其他值表示失败
            if result.get('code') == 200:
                self.logger.info("举证成果提交成功")
                return {
                    'success': True,
                    'message': '提交成功',
                    'data': result.get('data', {})
                }
            else:
                error_msg = result.get('error') or result.get('message') or '提交失败'
                self.logger.warning(f"举证成果提交失败: code={result.get('code')}, error={error_msg}")
                return {
                    'success': False,
                    'message': error_msg,
                    'code': result.get('code'),
                    'error_details': result
                }

        except Exception as e:
            self.logger.error(f"提交举证成果失败: {str(e)}")
            return {
                'success': False,
                'message': f'提交失败: {str(e)}'
            }