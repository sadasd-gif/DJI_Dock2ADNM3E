import os


class Config:
    DEBUG = True
    PORT = 8080
    # 阿里云OSS配置
    ALIYUN_ACCESS_KEY_ID = "LTAI5tGCEFxxxxxxxx"  # 请替换为您的实际Access Key ID
    ALIYUN_ACCESS_KEY_SECRET = "D9hGsVxxxxxxxx"  # 请替换为您的实际Access Key Secret
    ALIYUN_ENDPOINT = "oss-cn-beijing.aliyuncs.com"  # 请替换为您的实际OSS Endpoint
    ALIYUN_BUCKET_NAME = "dji-waylines"  # 请替换为您的实际Bucket名称
    
    # API基础URL配置
    DRONE_API_BASE_URL = "http://localhost:8080"
    DJI_API_BASE_URL = "https://es-flight-api-cn.djigate.com"
    
    # DJI API用户Token
    DJI_API_USER_TOKEN = "eyJhbGciOiJIUzUxMiIsImNyaXQiOlsidHlwIiwiYWxnIiwia2lkIl0sImtpZCI6IjhiZmRiZmRkLWM4OGYtNGE5Yi04NzI3LWQ0ZGYzYWE5OTJlOSIsInR5cCI6IkpXVCJ9.eyJhY2NvdW50IjoiMTgyODg1ODg4NDgiLCJleHAiOjIwNjM4NTkzODksIm5iZiI6MTc0ODMyNjU4OSwib3JnYW5pemF0aW9uX3V1aWQiOiI5N2M2OGYyMy02ZjgzLTQwOTMtOGUwZi0zMWU4YmUxZGUxODgiLCJwcm9qZWN0X3V1aWQiOiIiLCJzdWIiOiJmaDIiLCJ1c2VyX2lkIjoiMTg1MzQ2MzIwNTY2NjYzNTc3NiJ9.MhDbWvISxZ9BEjKIREka2InNk85RUsE4nORoUjRT89zBhxKcxZDj2sQm9n03RccGPsNKSPd3Od1YgFJsqSggFw"
    
    # 临时文件目录
    TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'temp')
    
    # 默认组织UUID和项目UUID
    ORG_UUID = "97c68f23-6f83-4093-8e0f-31e8be1de188"
    PROJECT_UUID = "8c9a5b17-c614-422b-a823-0cfdd30e495e"
    
    # 阿里云OSS上传配置
    ENABLE_OSS_UPLOAD = True  # 设置为True启用OSS上传，False则跳过上传步骤
    
    # 默认用户ID（用于添加到项目）
    DEFAULT_USER_ID = "1853463205666635776"
    DEFAULT_USER_ROLE = "project-admin"
    
    # 航线上传完成通知配置
    ENABLE_WAYLINE_UPLOAD_NOTIFICATION = True  # 设置为True启用航线上传完成通知，False则跳过通知步骤
    
    # 阿里云OSS文件存储路径前缀（仅在STS返回的object_key_prefix为空时使用）
    OSS_WAYLINE_PREFIX = "waylines"  # 航线文件在OSS中的路径前缀
    
    # STS临时凭证配置
    USE_STS_CREDENTIALS = True  # 是否使用STS临时凭证，如果为False则直接使用上面配置的永久凭证