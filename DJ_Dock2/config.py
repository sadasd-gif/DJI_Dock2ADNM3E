import os
import json
import logging
import sys

logger = logging.getLogger('Config')

class Config:
    """
    配置类，用于管理应用程序配置
    """
    
    def __init__(self):
        """初始化配置"""
        # 基础配置
        self.PORT = 8080
        self.DEBUG = True
        
        # 临时文件目录
        self.TEMP_DIR = os.path.join(os.path.dirname(__file__), 'temp')
        
        # PostgreSQL数据库配置
        self.DB_HOST = 'localhost'
        self.DB_PORT = 5432
        self.DB_NAME = 'task_db'
        self.DB_USER = 'postgres'
        self.DB_PASSWORD = ''
        
        # 数据同步配置
        self.ENABLE_DB_SYNC = True  # 是否启用数据库同步
        self.SYNC_ON_STARTUP = True  # 启动时是否自动同步
        self.SYNC_INTERVAL_HOURS = 1  # 定时同步间隔（小时）
        
        # 目标主机配置 (无人机/机场所在主机)
        self.TARGET_HOST_IP = "192.168.8.6"  # 目标主机IP地址
        self.TARGET_HOST_PORT = 8080  # 目标主机端口
        self.TARGET_HOST_DRONE_DATA_PORT = 5555  # 无人机数据端口
        
        # 直播流配置
        self.WEBRTC_SERVER_IP = "localhost"  # WebRTC服务器IP (MediaMTX)
        self.WEBRTC_SERVER_PORT = 8889  # WebRTC服务器端口
        self.RTSP_SERVER_IP = "192.168.8.6"  # RTSP服务器IP (从192.168.8.6接收推流)
        self.RTSP_SERVER_PORT = 8554  # RTSP服务器端口
        
        # DJI API 配置
        self.PROJECT_UUID = ""
        self.DJI_API_USER_TOKEN = ""
        self.USER_TOKEN = ""  # 用于工作流服务
        
        # 代理配置
        self.USE_PROXY = False
        self.PROXY_HTTP = None  # 例如 "http://127.0.0.1:7890"
        self.PROXY_HTTPS = None  # 例如 "http://127.0.0.1:7890"
        
        # 阿里云OSS配置
        self.ALIYUN_ACCESS_KEY_ID = "LTAI5tGCEFxxxxxxxx"
        self.ALIYUN_ACCESS_KEY_SECRET = "D9hGsVxxxxxxxx"
        self.ALIYUN_ENDPOINT = "oss-cn-beijing.aliyuncs.com"
        self.ALIYUN_BUCKET_NAME = "dji-waylines"
        
        # API基础URL配置
        self.DRONE_API_BASE_URL = "http://localhost:8080"
        self.DJI_API_BASE_URL = "https://es-flight-api-cn.djigate.com"
        
        # 默认组织UUID和项目UUID
        self.ORG_UUID = "97c68f23-6f83-4093-8e0f-31e8be1de188"
        
        # 阿里云OSS上传配置
        self.ENABLE_OSS_UPLOAD = True
        
        # 默认用户ID（用于添加到项目）
        self.DEFAULT_USER_ID = "1853463205666635776"
        self.DEFAULT_USER_ROLE = "project-admin"
        
        # 航线上传完成通知配置
        self.ENABLE_WAYLINE_UPLOAD_NOTIFICATION = True
        
        # 阿里云OSS文件存储路径前缀
        self.OSS_WAYLINE_PREFIX = "waylines"
        
        # STS临时凭证配置
        self.USE_STS_CREDENTIALS = True
        
        # 加载配置文件
        self._load_config()
        
        # 确保临时目录存在
        os.makedirs(self.TEMP_DIR, exist_ok=True)
        
        # 打印当前配置
        self._print_config()
    
    def _load_config(self):
        """从配置文件加载配置"""
        config_file = os.path.join(os.path.dirname(__file__), 'config.json')
        try:
            if os.path.exists(config_file):
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    
                    # 更新基础配置
                    if 'PORT' in config:
                        self.PORT = config['PORT']
                    if 'DEBUG' in config:
                        self.DEBUG = config['DEBUG']
                    
                    # 更新DJI API配置
                    if 'PROJECT_UUID' in config:
                        self.PROJECT_UUID = config['PROJECT_UUID']
                    if 'DJI_API_USER_TOKEN' in config:
                        self.DJI_API_USER_TOKEN = config['DJI_API_USER_TOKEN']
                        self.USER_TOKEN = config['DJI_API_USER_TOKEN']  # 同时更新USER_TOKEN
                    
                    # 更新代理配置
                    if 'USE_PROXY' in config:
                        self.USE_PROXY = config['USE_PROXY']
                    if 'PROXY_HTTP' in config:
                        self.PROXY_HTTP = config['PROXY_HTTP']
                    if 'PROXY_HTTPS' in config:
                        self.PROXY_HTTPS = config['PROXY_HTTPS']
                    
                    # 更新阿里云OSS配置
                    if 'ALIYUN_ACCESS_KEY_ID' in config:
                        self.ALIYUN_ACCESS_KEY_ID = config['ALIYUN_ACCESS_KEY_ID']
                    if 'ALIYUN_ACCESS_KEY_SECRET' in config:
                        self.ALIYUN_ACCESS_KEY_SECRET = config['ALIYUN_ACCESS_KEY_SECRET']
                    if 'ALIYUN_ENDPOINT' in config:
                        self.ALIYUN_ENDPOINT = config['ALIYUN_ENDPOINT']
                    if 'ALIYUN_BUCKET_NAME' in config:
                        self.ALIYUN_BUCKET_NAME = config['ALIYUN_BUCKET_NAME']
                    
                    # 更新API基础URL配置
                    if 'DRONE_API_BASE_URL' in config:
                        self.DRONE_API_BASE_URL = config['DRONE_API_BASE_URL']
                    if 'DJI_API_BASE_URL' in config:
                        self.DJI_API_BASE_URL = config['DJI_API_BASE_URL']
                    
                    # 更新默认组织UUID和项目UUID
                    if 'ORG_UUID' in config:
                        self.ORG_UUID = config['ORG_UUID']
                    
                    # 更新阿里云OSS上传配置
                    if 'ENABLE_OSS_UPLOAD' in config:
                        self.ENABLE_OSS_UPLOAD = config['ENABLE_OSS_UPLOAD']
                    
                    # 更新默认用户ID和角色
                    if 'DEFAULT_USER_ID' in config:
                        self.DEFAULT_USER_ID = config['DEFAULT_USER_ID']
                    if 'DEFAULT_USER_ROLE' in config:
                        self.DEFAULT_USER_ROLE = config['DEFAULT_USER_ROLE']
                    
                    # 更新航线上传完成通知配置
                    if 'ENABLE_WAYLINE_UPLOAD_NOTIFICATION' in config:
                        self.ENABLE_WAYLINE_UPLOAD_NOTIFICATION = config['ENABLE_WAYLINE_UPLOAD_NOTIFICATION']
                    
                    # 更新阿里云OSS文件存储路径前缀
                    if 'OSS_WAYLINE_PREFIX' in config:
                        self.OSS_WAYLINE_PREFIX = config['OSS_WAYLINE_PREFIX']
                    
                    # 更新STS临时凭证配置
                    if 'USE_STS_CREDENTIALS' in config:
                        self.USE_STS_CREDENTIALS = config['USE_STS_CREDENTIALS']
                    
                    # 更新数据库配置
                    if 'database' in config:
                        db_config = config['database']
                        if 'host' in db_config:
                            self.DB_HOST = db_config['host']
                        if 'port' in db_config:
                            self.DB_PORT = db_config['port']
                        if 'database' in db_config:
                            self.DB_NAME = db_config['database']
                        if 'user' in db_config:
                            self.DB_USER = db_config['user']
                        if 'password' in db_config:
                            self.DB_PASSWORD = db_config['password']
                    
                    # 更新数据同步配置
                    if 'ENABLE_DB_SYNC' in config:
                        self.ENABLE_DB_SYNC = config['ENABLE_DB_SYNC']
                    if 'SYNC_ON_STARTUP' in config:
                        self.SYNC_ON_STARTUP = config['SYNC_ON_STARTUP']
                    if 'SYNC_INTERVAL_HOURS' in config:
                        self.SYNC_INTERVAL_HOURS = config['SYNC_INTERVAL_HOURS']
                    
                    # 更新目标主机配置
                    if 'TARGET_HOST_IP' in config:
                        self.TARGET_HOST_IP = config['TARGET_HOST_IP']
                    if 'TARGET_HOST_PORT' in config:
                        self.TARGET_HOST_PORT = config['TARGET_HOST_PORT']
                    if 'TARGET_HOST_DRONE_DATA_PORT' in config:
                        self.TARGET_HOST_DRONE_DATA_PORT = config['TARGET_HOST_DRONE_DATA_PORT']
                    
                    # 更新直播流配置
                    if 'WEBRTC_SERVER_IP' in config:
                        self.WEBRTC_SERVER_IP = config['WEBRTC_SERVER_IP']
                    if 'WEBRTC_SERVER_PORT' in config:
                        self.WEBRTC_SERVER_PORT = config['WEBRTC_SERVER_PORT']
                    if 'RTSP_SERVER_IP' in config:
                        self.RTSP_SERVER_IP = config['RTSP_SERVER_IP']
                    if 'RTSP_SERVER_PORT' in config:
                        self.RTSP_SERVER_PORT = config['RTSP_SERVER_PORT']
                    
                    logger.info(f"已从 {config_file} 加载配置")
            else:
                logger.warning(f"配置文件 {config_file} 不存在，使用默认配置")
                # 创建默认配置文件
                self._save_config()
        except Exception as e:
            logger.error(f"加载配置文件失败: {str(e)}")
    
    def _save_config(self):
        """保存配置到文件"""
        config_file = os.path.join(os.path.dirname(__file__), 'config.json')
        try:
            config = {
                'PORT': self.PORT,
                'DEBUG': self.DEBUG,
                'PROJECT_UUID': self.PROJECT_UUID,
                'DJI_API_USER_TOKEN': self.DJI_API_USER_TOKEN,
                'USE_PROXY': self.USE_PROXY,
                'PROXY_HTTP': self.PROXY_HTTP,
                'PROXY_HTTPS': self.PROXY_HTTPS,
                'ALIYUN_ACCESS_KEY_ID': self.ALIYUN_ACCESS_KEY_ID,
                'ALIYUN_ACCESS_KEY_SECRET': self.ALIYUN_ACCESS_KEY_SECRET,
                'ALIYUN_ENDPOINT': self.ALIYUN_ENDPOINT,
                'ALIYUN_BUCKET_NAME': self.ALIYUN_BUCKET_NAME,
                'DRONE_API_BASE_URL': self.DRONE_API_BASE_URL,
                'DJI_API_BASE_URL': self.DJI_API_BASE_URL,
                'ORG_UUID': self.ORG_UUID,
                'ENABLE_OSS_UPLOAD': self.ENABLE_OSS_UPLOAD,
                'DEFAULT_USER_ID': self.DEFAULT_USER_ID,
                'DEFAULT_USER_ROLE': self.DEFAULT_USER_ROLE,
                'ENABLE_WAYLINE_UPLOAD_NOTIFICATION': self.ENABLE_WAYLINE_UPLOAD_NOTIFICATION,
                'OSS_WAYLINE_PREFIX': self.OSS_WAYLINE_PREFIX,
                'USE_STS_CREDENTIALS': self.USE_STS_CREDENTIALS,
                'database': {
                    'host': self.DB_HOST,
                    'port': self.DB_PORT,
                    'database': self.DB_NAME,
                    'user': self.DB_USER,
                    'password': self.DB_PASSWORD
                },
                'ENABLE_DB_SYNC': self.ENABLE_DB_SYNC,
                'SYNC_ON_STARTUP': self.SYNC_ON_STARTUP,
                'SYNC_INTERVAL_HOURS': self.SYNC_INTERVAL_HOURS
            }
            with open(config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2)
            logger.info(f"已保存配置到 {config_file}")
        except Exception as e:
            logger.error(f"保存配置文件失败: {str(e)}")
    
    def _print_config(self):
        """打印当前配置"""
        logger.info("当前配置:")
        logger.info(f"PORT: {self.PORT}")
        logger.info(f"DEBUG: {self.DEBUG}")
        logger.info(f"PROJECT_UUID: {self.PROJECT_UUID}")
        token_preview = self.DJI_API_USER_TOKEN[:10] + '...' if self.DJI_API_USER_TOKEN else 'None'
        logger.info(f"DJI_API_USER_TOKEN: {token_preview}")
        logger.info(f"USER_TOKEN: {token_preview}")
        logger.info(f"USE_PROXY: {self.USE_PROXY}")
        logger.info(f"PROXY_HTTP: {self.PROXY_HTTP}")
        logger.info(f"PROXY_HTTPS: {self.PROXY_HTTPS}")
        logger.info(f"ALIYUN_ACCESS_KEY_ID: {self.ALIYUN_ACCESS_KEY_ID[:10]}...")
        logger.info(f"ALIYUN_ACCESS_KEY_SECRET: {self.ALIYUN_ACCESS_KEY_SECRET[:10]}...")
        logger.info(f"ALIYUN_ENDPOINT: {self.ALIYUN_ENDPOINT}")
        logger.info(f"ALIYUN_BUCKET_NAME: {self.ALIYUN_BUCKET_NAME}")
        logger.info(f"DRONE_API_BASE_URL: {self.DRONE_API_BASE_URL}")
        logger.info(f"DJI_API_BASE_URL: {self.DJI_API_BASE_URL}")
        logger.info(f"ORG_UUID: {self.ORG_UUID}")
        logger.info(f"ENABLE_OSS_UPLOAD: {self.ENABLE_OSS_UPLOAD}")
        logger.info(f"DEFAULT_USER_ID: {self.DEFAULT_USER_ID}")
        logger.info(f"DEFAULT_USER_ROLE: {self.DEFAULT_USER_ROLE}")
        logger.info(f"ENABLE_WAYLINE_UPLOAD_NOTIFICATION: {self.ENABLE_WAYLINE_UPLOAD_NOTIFICATION}")
        logger.info(f"OSS_WAYLINE_PREFIX: {self.OSS_WAYLINE_PREFIX}")
        logger.info(f"USE_STS_CREDENTIALS: {self.USE_STS_CREDENTIALS}")
        logger.info(f"DB_HOST: {self.DB_HOST}")
        logger.info(f"DB_PORT: {self.DB_PORT}")
        logger.info(f"DB_NAME: {self.DB_NAME}")
        logger.info(f"DB_USER: {self.DB_USER}")
        logger.info(f"ENABLE_DB_SYNC: {self.ENABLE_DB_SYNC}")
        logger.info(f"SYNC_ON_STARTUP: {self.SYNC_ON_STARTUP}")
        logger.info(f"SYNC_INTERVAL_HOURS: {self.SYNC_INTERVAL_HOURS}")