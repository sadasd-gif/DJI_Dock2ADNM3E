import logging
import os
import uuid
import oss2
import json


class WaylineFileUploadService:
    """
    航线文件上传服务，专门处理航线文件的上传，与Java代码保持一致
    """
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('services.aliyun_oss_service')

    def upload_wayline_file(self, project_uuid, org_uuid, user_token, file_path):
        """
        上传航线文件到阿里云OSS
        
        Args:
            project_uuid: 项目UUID
            org_uuid: 组织UUID
            user_token: 用户Token
            file_path: 文件路径
            
        Returns:
            str: 上传成功后的object_key，失败则返回None
        """
        try:
            self.logger.info(f"开始上传航线文件: {file_path}")
            
            # 验证参数
            if not project_uuid:
                self.logger.error("项目UUID为空，无法上传航线文件")
                return None
                
            if not org_uuid:
                self.logger.error("组织UUID为空，无法上传航线文件")
                return None
                
            if not user_token:
                self.logger.error("用户Token为空，无法上传航线文件")
                return None
                
            if not os.path.isfile(file_path):
                self.logger.error(f"文件不存在: {file_path}")
                return None
                
            # 从配置中获取存储凭证
            access_key_id = self.config.ALIYUN_ACCESS_KEY_ID
            access_key_secret = self.config.ALIYUN_ACCESS_KEY_SECRET
            bucket_name = self.config.ALIYUN_BUCKET_NAME
            endpoint = self.config.ALIYUN_ENDPOINT
            
            # 验证凭证是否存在
            if not access_key_id or not access_key_secret or not bucket_name or not endpoint:
                self.logger.error("阿里云存储凭证配置不完整")
                return None
                
            # 创建阿里云OSS认证对象
            auth = oss2.Auth(access_key_id, access_key_secret)
            
            # 创建存储桶对象
            bucket = oss2.Bucket(auth, endpoint, bucket_name)
            
            # 生成唯一文件标识符
            unique_id = str(uuid.uuid4())
            
            # 构建object_key
            # 严格按照Java代码中的格式: org_uuid/project_uuid/unique_id/filename
            file_name = os.path.basename(file_path)
            object_key = f"{org_uuid}/{project_uuid}/{unique_id}/{file_name}"
            
            self.logger.info(f"生成的object_key: {object_key}")
            
            # 上传文件
            self.logger.info(f"开始上传文件 {file_path} 到 {bucket_name}/{object_key}")
            
            try:
                # 执行上传
                bucket.put_object_from_file(object_key, file_path)
                
                self.logger.info(f"文件上传成功，object_key: {object_key}")
                self.logger.info(f"[项目 {project_uuid}] 文件上传成功，object_key: {object_key}")
                
                return object_key
                
            except oss2.exceptions.ServerError as e:
                self.logger.error(f"OSS服务器错误: {str(e)}")
                return None
                
            except oss2.exceptions.ClientError as e:
                self.logger.error(f"OSS客户端错误: {str(e)}")
                return None
                
        except Exception as e:
            self.logger.error(f"上传航线文件失败: {str(e)}", exc_info=True)
            return None
            
    def upload_wayline_file_with_sts(self, file_path, sts):
        """
        使用STS接口返回的临时凭证上传航线文件到阿里云OSS
        Args:
            file_path: 本地文件路径
            sts: dict，STS接口返回的data字段
        Returns:
            str: 上传成功后的object_key，失败则返回None
        """
        try:
            self.logger.info(f"使用STS凭证上传航线文件: {file_path}")
            if not os.path.isfile(file_path):
                self.logger.error(f"文件不存在: {file_path}")
                return None
                
            # 根据Java代码处理嵌套的JSON结构
            endpoint = sts.get("endpoint")
            bucket_name = sts.get("bucket")
            object_key_prefix = sts.get("object_key_prefix", "")
            
            # 从credentials子对象中获取STS凭证
            credentials = sts.get("credentials", {})
            access_key_id = credentials.get("access_key_id")
            access_key_secret = credentials.get("access_key_secret")
            security_token = credentials.get("security_token")
            
            # 构建object_key - 使用object_key_prefix和文件名
            file_name = os.path.basename(file_path)
            object_key = f"{object_key_prefix}/{file_name}" if object_key_prefix else file_name
            
            self.logger.info(f"STS上传参数: bucket={bucket_name}, endpoint={endpoint}")
            self.logger.info(f"构建的object_key: {object_key}")
            self.logger.info(f"object_key_prefix: {object_key_prefix}")
            self.logger.info(f"文件名: {file_name}")
            
            if not all([access_key_id, access_key_secret, security_token, bucket_name, endpoint, object_key]):
                self.logger.error("STS凭证字段不完整，无法上传")
                self.logger.info(f"凭证详情: endpoint={endpoint}, bucket={bucket_name}, ak={access_key_id}, sk={access_key_secret != None}, token={security_token != None}")
                return None
                
            # 上传
            auth = oss2.StsAuth(access_key_id, access_key_secret, security_token)
            bucket = oss2.Bucket(auth, endpoint, bucket_name)
            
            try:
                bucket.put_object_from_file(object_key, file_path)
                self.logger.info(f"文件上传成功，object_key: {object_key}")
                return object_key
            except Exception as e:
                self.logger.error(f"OSS上传失败: {str(e)}")
                return None
        except Exception as e:
            self.logger.error(f"使用STS上传航线文件失败: {str(e)}", exc_info=True)
            return None 