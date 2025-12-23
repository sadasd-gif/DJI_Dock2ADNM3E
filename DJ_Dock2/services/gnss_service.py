import serial
import logging
import time
import json
import asyncio
from tornado.ioloop import IOLoop

logger = logging.getLogger('gnss_service')

class GNSSService:
    """GNSS服务，用于获取和解析GPS数据"""
    
    def __init__(self, config):
        self.config = config
        self.is_running = False
        self.serial_port = None
        self.port = 'COM3'  # 默认端口
        self.baudrate = 460800  # 默认波特率
        self.last_position = None
        self.callbacks = []
        self.simulation_mode = True  # 默认使用模拟模式
        self.base_longitude = 114.617  # 模拟数据基准经度
        self.base_latitude = 30.457    # 模拟数据基准纬度
        self.sim_step = 0.00005        # 模拟数据步长
    
    def register_callback(self, callback):
        """注册位置更新回调函数"""
        self.callbacks.append(callback)
    
    def unregister_callback(self, callback):
        """注销位置更新回调函数"""
        if callback in self.callbacks:
            self.callbacks.remove(callback)
    
    def notify_callbacks(self, data):
        """通知所有回调函数"""
        for callback in self.callbacks:
            try:
                callback(data)
            except Exception as e:
                logger.error(f"GNSS回调执行失败: {str(e)}")
    
    def convert_to_decimal(self, degrees, minutes):
        """将度分格式转换为十进制度格式"""
        return float(degrees) + (float(minutes) / 60)
    
    async def start(self, port=None, baudrate=None):
        """启动GNSS服务"""
        if self.is_running:
            logger.warning("GNSS服务已在运行中")
            return False
        
        try:
            # 设置端口和波特率（如果提供了参数）
            if port:
                self.port = port
            if baudrate:
                self.baudrate = baudrate
            
            # 如果是模拟模式，不需要打开串口
            if self.simulation_mode:
                logger.info(f"正在启动GNSS服务（模拟模式）")
                self.is_running = True
                # 在后台运行GNSS处理循环
                IOLoop.current().add_callback(self._gnss_loop)
                return True
            else:
                # 实际模式需要打开串口
                logger.info(f"正在启动GNSS服务，端口: {self.port}，波特率: {self.baudrate}")
                
                # 打开串口
                self.serial_port = serial.Serial(
                    self.port, 
                    self.baudrate, 
                    timeout=1
                )
                
                self.is_running = True
                
                # 在后台运行GNSS处理循环
                IOLoop.current().add_callback(self._gnss_loop)
                
                return True
        except Exception as e:
            logger.error(f"启动GNSS服务失败: {str(e)}")
            return False
    
    def stop(self):
        """停止GNSS服务"""
        logger.info("正在停止GNSS服务")
        self.is_running = False
        
        # 如果不是模拟模式，且串口已打开，则关闭串口
        if not self.simulation_mode and self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.close()
                logger.info("串口已关闭")
            except Exception as e:
                logger.error(f"关闭串口失败: {str(e)}")
        
        # 如果是模拟模式，直接返回成功        
        return True
    
    def is_active(self):
        """检查GNSS服务是否活跃"""
        return self.is_running
    
    def get_last_position(self):
        """获取最后一次接收到的位置"""
        return self.last_position
        
    def generate_simulation_data(self):
        """生成模拟位置数据"""
        import random
        import math
        
        # 如果没有上一次位置，使用基准位置
        if not self.last_position:
            # 随机初始化
            offset_lon = random.uniform(-0.001, 0.001)
            offset_lat = random.uniform(-0.001, 0.001)
            position = {
                'longitude': self.base_longitude + offset_lon,
                'latitude': self.base_latitude + offset_lat,
                'timestamp': time.time()
            }
        else:
            # 基于上一次位置生成略微移动的新位置
            # 使用随机方向的随机移动
            angle = random.uniform(0, 2 * math.pi)  # 随机方向
            
            # 计算移动
            delta_lon = self.sim_step * math.cos(angle)
            delta_lat = self.sim_step * math.sin(angle)
            
            position = {
                'longitude': self.last_position['longitude'] + delta_lon,
                'latitude': self.last_position['latitude'] + delta_lat,
                'timestamp': time.time()
            }
            
        # 记录生成的位置
        self.last_position = position
        logger.info(f"生成模拟位置: 经度={position['longitude']:.6f}, 纬度={position['latitude']:.6f}")
        
        return position
    
    def process_nmea_data(self, data):
        """处理NMEA格式的GPS数据"""
        if not data.startswith('$GPGGA'):
            return None
            
        try:
            parts = data.split(',')
            if len(parts) < 10:
                return None
                
            time_str = parts[1]
            lat = parts[2]
            lat_dir = parts[3]
            lon = parts[4]
            lon_dir = parts[5]
            
            if not lat or not lon:
                return None
                
            lat_degrees = lat[:2]
            lat_minutes = lat[2:]
            lon_degrees = lon[:3]
            lon_minutes = lon[3:]
            
            lat_decimal = self.convert_to_decimal(lat_degrees, lat_minutes)
            lon_decimal = self.convert_to_decimal(lon_degrees, lon_minutes)
            
            if lat_dir == 'S':
                lat_decimal = -lat_decimal
            if lon_dir == 'W':
                lon_decimal = -lon_decimal
                
            # 构造位置数据
            position_data = {
                'latitude': lat_decimal,
                'longitude': lon_decimal,
                'timestamp': time.time()
            }
            
            # 记录最后位置
            self.last_position = position_data
            
            return position_data
        except Exception as e:
            logger.error(f"解析GPS数据失败: {str(e)}")
            return None
    
    async def _gnss_loop(self):
        """GNSS数据采集和处理循环"""
        logger.info("启动GNSS数据处理循环")
        
        while self.is_running:
            try:
                # 检查是否使用模拟模式
                if self.simulation_mode:
                    # 生成模拟数据
                    position_data = self.generate_simulation_data()
                    
                    if position_data:
                        logger.debug(f"生成模拟位置数据: {position_data}")
                        # 通知回调
                        self.notify_callbacks(position_data)
                    
                    # 模拟数据生成间隔时间
                    await asyncio.sleep(3)  # 每3秒生成一次数据
                else:
                    # 实际GNSS设备数据读取
                    # 检查串口是否打开
                    if not self.serial_port or not self.serial_port.is_open:
                        # 添加串口恢复机制变量
                        if not hasattr(self, 'serial_retry_count'):
                            self.serial_retry_count = 0
                            self.serial_retry_max = 10  # 最大重试次数
                            self.serial_last_error = None
                        
                        # 计算重试延迟（指数退避策略）
                        retry_delay = min(30, 1 * (2 ** self.serial_retry_count))
                        
                        # 每3次重试记录一次详细日志，避免日志过多
                        if self.serial_retry_count % 3 == 0:
                            logger.error(f"串口未打开，第{self.serial_retry_count + 1}次尝试重新打开，等待{retry_delay}秒")
                        
                        try:
                            # 尝试打开串口
                            self.serial_port = serial.Serial(
                                self.port, 
                                self.baudrate, 
                                timeout=1
                            )
                            
                            # 如果成功，重置重试计数
                            logger.info(f"串口{self.port}连接成功")
                            self.serial_retry_count = 0
                            self.serial_last_error = None
                            
                            # 通知前端串口已连接
                            self.notify_callbacks({
                                "type": "status",
                                "status": "serial_connected",
                                "port": self.port,
                                "baudrate": self.baudrate,
                                "timestamp": time.time()
                            })
                            
                        except Exception as e:
                            error_msg = str(e)
                            # 只有当错误消息变化时才记录，避免重复日志
                            if error_msg != self.serial_last_error:
                                logger.error(f"重新打开串口失败: {error_msg}")
                                self.serial_last_error = error_msg
                                
                                # 通知前端串口错误
                                self.notify_callbacks({
                                    "type": "error",
                                    "error": "serial_error",
                                    "message": f"串口{self.port}连接失败: {error_msg}",
                                    "timestamp": time.time()
                                })
                            
                            # 增加重试计数
                            self.serial_retry_count += 1
                            
                            # 如果达到最大重试次数，考虑通知并暂停较长时间
                            if self.serial_retry_count >= self.serial_retry_max:
                                logger.warning(f"已达到最大重试次数({self.serial_retry_max})，将每60秒尝试一次")
                                
                                # 通知前端重试状态
                                self.notify_callbacks({
                                    "type": "status",
                                    "status": "retry_max_reached",
                                    "retry_count": self.serial_retry_count,
                                    "next_retry": 60,
                                    "timestamp": time.time()
                                })
                                
                                # 重置计数但使用更长的延迟
                                self.serial_retry_count = 0
                                await asyncio.sleep(60)
                            else:
                                # 使用计算的退避延迟
                                await asyncio.sleep(retry_delay)
                            
                            continue
                        
                    # 读取一行数据
                    line = self.serial_port.readline().decode('utf-8', errors='ignore').strip()
                    
                    if not line:
                        await asyncio.sleep(0.01)  # 短暂休眠以避免CPU使用率过高
                        continue
                        
                    # 处理NMEA数据
                    position_data = self.process_nmea_data(line)
                    
                    if position_data:
                        logger.debug(f"接收到位置数据: {position_data}")
                        # 通知回调
                        self.notify_callbacks(position_data)
                    
                    # 间隔时间
                    await asyncio.sleep(0.01)
            except Exception as e:
                logger.error(f"GNSS处理循环异常: {str(e)}")
                await asyncio.sleep(1)
        
        logger.info("GNSS处理循环已停止")