import os
import logging
import requests
import json
import oss2  # 需要安装: pip install oss2
import uuid
import importlib.util

logger = logging.getLogger(__name__)

# 动态导入配置
def get_config():
    """动态导入配置"""
    try:
        spec = importlib.util.spec_from_file_location("config", 
                                                     os.path.join(os.path.dirname(os.path.dirname(__file__)), 
                                                                 "config.py"))
        config_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(config_module)
        return config_module.Config()
    except Exception as e:
        logger.error(f"导入配置失败: {str(e)}")
        return None

class StsToken:
    """阿里云STS临时凭证"""
    
    def __init__(self):
        self.endpoint = ""
        self.bucket = ""
        self.object_key_prefix = ""
        self.access_key_id = ""
        self.access_key_secret = ""
        self.security_token = ""

class UploadResult:
    """文件上传结果"""
    
    def __init__(self):
        self.success = False
        self.object_key = ""
        self.error_message = ""

class GetProjectStsTokenService:
    """获取项目STS临时凭证服务"""
    
    def get_project_sts_token(self, project_uuid, user_token):
        """
        获取阿里云OSS上传临时凭证
        
        Args:
            project_uuid: 项目UUID
            user_token: 用户Token
            
        Returns:
            StsToken: 临时凭证对象，失败返回None
        """
        base_url = "https://es-flight-api-cn.djigate.com"
        request_id = str(uuid.uuid4())  # 生成唯一请求ID
        
        try:
            logger.info(f"开始获取STS凭证，项目UUID: {project_uuid}")
            logger.info(f"请求ID: {request_id}")
            
            # 发送GET请求获取项目存储上传凭证
            headers = {
                "X-Request-Id": request_id,
                "X-Language": "zh",
                "X-Project-Uuid": project_uuid,
                "X-User-Token": user_token
            }
            
            logger.info(f"请求头: {headers}")
            
            response = requests.get(
                f"{base_url}/openapi/v0.1/project/sts-token", 
                headers=headers
            )
            
            # 输出响应信息
            logger.info(f"Response Status Code: {response.status_code}")
            logger.info(f"Response Headers: {response.headers}")
            logger.info(f"Response Body: {response.text}")
            
            # 检查响应状态
            if response.status_code != 200:
                logger.error(f"获取STS凭证失败，状态码: {response.status_code}")
                return self._get_mock_sts_token()  # 使用模拟凭证
            
            # 解析响应体，按照Java代码中的结构解析
            json_response = response.json()
            
            # 检查返回码
            code = json_response.get("code", 0)
            if code != 0 and code != 200:  # 成功的返回码可能是0或200
                error_message = json_response.get("message", "未知错误")
                logger.error(f"获取STS凭证失败，错误码: {code}, 错误信息: {error_message}")
                return self._get_mock_sts_token()  # 使用模拟凭证
            
            # 按照Java代码中的结构解析响应体
            data = json_response.get("data", {})
            if not data:
                logger.error("返回的数据为空")
                return self._get_mock_sts_token()  # 使用模拟凭证
                
            credentials = data.get("credentials", {})
            if not credentials:
                logger.error("返回的凭证为空")
                return self._get_mock_sts_token()  # 使用模拟凭证
            
            # 创建STS凭证对象，与Java代码保持一致
            sts_token = StsToken()
            sts_token.endpoint = data.get("endpoint", "")
            sts_token.bucket = data.get("bucket", "")
            sts_token.object_key_prefix = data.get("object_key_prefix", "")
            sts_token.access_key_id = credentials.get("access_key_id", "")
            sts_token.access_key_secret = credentials.get("access_key_secret", "")
            sts_token.security_token = credentials.get("security_token", "")
            
            # 输出获取到的STS凭证信息（注意敏感信息安全）
            logger.info(f"成功获取STS凭证:")
            logger.info(f"  - Endpoint: {sts_token.endpoint}")
            logger.info(f"  - Bucket: {sts_token.bucket}")
            logger.info(f"  - Object Key Prefix: {sts_token.object_key_prefix}")
            logger.info(f"  - Access Key ID: {sts_token.access_key_id[:4]}****")  # 只显示前4位
            logger.info(f"  - Security Token: {'已获取' if sts_token.security_token else '未获取'}")
            
            # 验证必要字段是否为空
            if not sts_token.endpoint or not sts_token.bucket or not sts_token.access_key_id:
                logger.error("STS凭证关键字段为空，无法进行上传")
                return self._get_mock_sts_token()  # 使用模拟凭证
            
            logger.info("成功获取STS凭证")
            return sts_token
            
        except Exception as e:
            logger.error(f"请求发生错误: {str(e)}", exc_info=True)
            return self._get_mock_sts_token()  # 使用模拟凭证
            
    def _get_mock_sts_token(self):
        """
        获取模拟STS凭证（用于测试）
        
        Returns:
            StsToken: 模拟的STS凭证对象
        """
        logger.warning("使用模拟STS凭证")
        config = get_config()
        if not config:
            logger.error("无法获取配置，模拟STS凭证创建失败")
            return None
            
        sts_token = StsToken()
        sts_token.endpoint = config.ALIYUN_OSS_ENDPOINT
        sts_token.bucket = config.ALIYUN_OSS_BUCKET
        
        # 使用配置中的OSS_WAYLINE_PREFIX作为对象前缀
        if hasattr(config, 'OSS_WAYLINE_PREFIX'):
            sts_token.object_key_prefix = config.OSS_WAYLINE_PREFIX
        else:
            sts_token.object_key_prefix = "waylines"  # 默认前缀
            
        sts_token.access_key_id = config.ALIYUN_ACCESS_KEY_ID
        sts_token.access_key_secret = config.ALIYUN_ACCESS_KEY_SECRET
        sts_token.security_token = ""  # 本地测试不需要安全令牌
        
        # 检查必要字段
        if not sts_token.endpoint or not sts_token.bucket or not sts_token.access_key_id:
            logger.error("模拟STS凭证关键字段为空，请检查配置")
            return None
            
        return sts_token

class AliyunOssUploader:
    """阿里云OSS文件上传器"""
    
    def upload_file(self, sts_token, file_path):
        """
        上传文件到阿里云OSS
        
        Args:
            sts_token: STS临时凭证
            file_path: 文件路径
            
        Returns:
            UploadResult: 上传结果
        """
        result = UploadResult()
        
        # 创建OSS客户端实例
        try:
            logger.info(f"准备上传文件: {file_path}")
            logger.info(f"使用的凭证类型: {'STS临时凭证' if sts_token.security_token else '永久访问凭证'}")
            
            if sts_token.security_token:
                # 使用STS临时凭证
                logger.info("使用STS临时凭证创建OSS客户端")
                auth = oss2.StsAuth(
                    sts_token.access_key_id,
                    sts_token.access_key_secret,
                    sts_token.security_token
                )
            else:
                # 使用永久访问凭证
                logger.info("使用永久访问凭证创建OSS客户端")
                auth = oss2.Auth(
                    sts_token.access_key_id,
                    sts_token.access_key_secret
                )
            
            logger.info(f"创建Bucket实例 - Endpoint: {sts_token.endpoint}, Bucket: {sts_token.bucket}")
            bucket = oss2.Bucket(auth, sts_token.endpoint, sts_token.bucket)
            
            # 检查文件是否存在
            if not os.path.isfile(file_path):
                logger.error(f"文件不存在: {file_path}")
                result.success = False
                result.error_message = f"文件不存在: {file_path}"
                return result
                
            # 获取文件大小
            file_size = os.path.getsize(file_path)
            logger.info(f"文件大小: {file_size} 字节")
            
            # 生成object_key - 完全按照Java代码的方式
            file_name = os.path.basename(file_path)
            object_key = f"{sts_token.object_key_prefix}/{file_name}"
            
            logger.info(f"生成的object_key: {object_key}")
            
            # 上传文件
            logger.info(f"开始上传文件 {file_path} 到 {sts_token.bucket}/{object_key}")
            
            # 上传文件
            bucket.put_object_from_file(object_key, file_path)
            
            result.success = True
            result.object_key = object_key
            logger.info(f"文件上传成功，object_key: {object_key}")
            
        except oss2.exceptions.ServerError as e:
            result.success = False
            result.error_message = f"OSS服务器错误: {str(e)}"
            logger.error(f"OSS服务器错误: {str(e)}", exc_info=True)
            
        except oss2.exceptions.ClientError as e:
            result.success = False
            result.error_message = f"OSS客户端错误: {str(e)}"
            logger.error(f"OSS客户端错误: {str(e)}", exc_info=True)
            
        except Exception as e:
            result.success = False
            result.error_message = f"文件上传失败: {str(e)}"
            logger.error(f"文件上传失败: {str(e)}", exc_info=True)
            
        return result

def upload_wayline_file(project_uuid, user_token, file_path):
    """
    上传航线文件到阿里云OSS
    
    Args:
        project_uuid: 项目UUID
        user_token: 用户Token
        file_path: 航线文件路径
        
    Returns:
        str: 上传成功返回object_key，失败返回None
    """
    # 检查参数
    if not project_uuid or not user_token or not file_path:
        logger.error("参数不完整，无法上传文件")
        if not project_uuid:
            logger.error("缺少项目UUID")
        if not user_token:
            logger.error("缺少用户Token")
        if not file_path:
            logger.error("缺少文件路径")
        return None
        
    # 检查文件是否存在
    if not os.path.isfile(file_path):
        logger.error(f"文件不存在: {file_path}")
        return None
        
    logger.info(f"准备上传航线文件: {file_path}")
    logger.info(f"项目UUID: {project_uuid}")
    
    # 获取配置
    config = get_config()
    use_sts = True
    if config and hasattr(config, 'USE_STS_CREDENTIALS'):
        use_sts = config.USE_STS_CREDENTIALS
    
    # 获取临时凭证
    sts_token = None
    if use_sts:
        logger.info("尝试获取STS临时凭证")
        sts_token_service = GetProjectStsTokenService()
        sts_token = sts_token_service.get_project_sts_token(project_uuid, user_token)
        
        if sts_token is None:
            logger.error(f"[项目 {project_uuid}] 获取临时凭证失败，将使用本地配置的永久凭证")
            # 使用本地配置的永久凭证
            sts_token = StsToken()
            if config:
                sts_token.endpoint = config.ALIYUN_OSS_ENDPOINT
                sts_token.bucket = config.ALIYUN_OSS_BUCKET
                sts_token.object_key_prefix = config.OSS_WAYLINE_PREFIX
                sts_token.access_key_id = config.ALIYUN_ACCESS_KEY_ID
                sts_token.access_key_secret = config.ALIYUN_ACCESS_KEY_SECRET
                sts_token.security_token = ""  # 永久凭证没有security_token
                logger.info("已加载本地配置的永久凭证")
            else:
                logger.error("无法获取配置，上传失败")
                return None
    else:
        logger.info("根据配置直接使用本地永久凭证")
        # 直接使用本地配置的永久凭证
        sts_token = StsToken()
        if config:
            sts_token.endpoint = config.ALIYUN_OSS_ENDPOINT
            sts_token.bucket = config.ALIYUN_OSS_BUCKET
            sts_token.object_key_prefix = config.OSS_WAYLINE_PREFIX
            sts_token.access_key_id = config.ALIYUN_ACCESS_KEY_ID
            sts_token.access_key_secret = config.ALIYUN_ACCESS_KEY_SECRET
            sts_token.security_token = ""  # 永久凭证没有security_token
            logger.info("已加载本地配置的永久凭证")
        else:
            logger.error("无法获取配置，上传失败")
            return None
    
    # 上传文件
    logger.info("开始上传文件")
    uploader = AliyunOssUploader()
    upload_result = uploader.upload_file(sts_token, file_path)
    
    if not upload_result.success:
        logger.error(f"[项目 {project_uuid}] 文件上传失败: {upload_result.error_message}")
        return None
    
    logger.info(f"[项目 {project_uuid}] 文件上传成功，object_key: {upload_result.object_key}")
    return upload_result.object_key 