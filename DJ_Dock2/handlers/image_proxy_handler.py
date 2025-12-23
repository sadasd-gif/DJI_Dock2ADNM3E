import tornado.web
import logging
import requests
from urllib.parse import unquote, quote
import re

logger = logging.getLogger('ImageProxyHandler')

class ImageProxyHandler(tornado.web.RequestHandler):
    """
    图片代理处理器，用于解决跨域和Referer限制问题
    """
    
    def initialize(self, config=None):
        """初始化Handler"""
        self.logger = logger
        self.config = config
    
    async def get(self, image_url=None):
        """处理GET请求，代理获取图片"""
        try:
            self.logger.info("接收到图片代理请求")
            
            # 获取编码后的图片URL
            if not image_url:
                image_url = self.get_query_argument("url", None)
                
            if not image_url:
                self.logger.error("未提供图片URL")
                self.set_status(400)
                self.write("Missing image URL")
                return
            
            # 解码URL
            image_url = unquote(image_url)
            self.logger.info(f"请求代理的图片URL: {image_url}")
            
            # 验证URL格式
            if not image_url.startswith(('http://', 'https://')):
                self.logger.error(f"无效的URL格式: {image_url}")
                self.set_status(400)
                self.write(f"Invalid URL format: {image_url}")
                return
            
            # 提取域名，用于设置Host头
            domain = None
            try:
                url_parts = re.match(r'https?://([^/]+)', image_url)
                if url_parts:
                    domain = url_parts.group(1)
                    self.logger.info(f"从URL中提取域名: {domain}")
            except Exception as e:
                self.logger.warning(f"提取域名失败: {str(e)}")
            
            # 设置更完善的请求头，模拟DJI官方请求
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Referer': 'https://enterprise.dji.com/',
                'Origin': 'https://enterprise.dji.com',
                'Connection': 'keep-alive',
                'Sec-Fetch-Dest': 'image',
                'Sec-Fetch-Mode': 'no-cors',
                'Sec-Fetch-Site': 'cross-site',
                'Pragma': 'no-cache',
                'Cache-Control': 'no-cache',
            }
            
            # 如果提取到了域名，设置Host头
            if domain:
                headers['Host'] = domain
            
            self.logger.info(f"请求头: {headers}")
            
            # 创建会话对象，用于保持连接
            session = requests.Session()
            
            # 配置代理
            proxies = None
            if self.config and self.config.USE_PROXY:
                proxies = {
                    'http': self.config.PROXY_HTTP,
                    'https': self.config.PROXY_HTTPS
                }
                self.logger.info(f"使用代理: {proxies}")
            
            # 发送GET请求获取图片，使用更长的超时时间
            self.logger.info("开始请求图片资源")
            response = session.get(
                image_url, 
                headers=headers, 
                stream=True, 
                timeout=30,  # 增加超时时间
                allow_redirects=True,
                verify=False,  # 不验证SSL证书
                proxies=proxies  # 使用代理
            )
            
            # 检查响应状态
            status_code = response.status_code
            self.logger.info(f"图片请求响应状态码: {status_code}")
            self.logger.info(f"图片请求响应头: {dict(response.headers)}")
            
            if status_code != 200:
                self.logger.error(f"图片请求失败，状态码: {status_code}")
                self.logger.error(f"响应内容: {response.text[:500]}")
                self.set_status(status_code)
                self.write(f"Failed to fetch image: {status_code}")
                return
            
            # 设置响应头
            content_type = response.headers.get('Content-Type', 'image/jpeg')
            self.set_header('Content-Type', content_type)
            
            # 添加缓存控制
            self.set_header('Cache-Control', 'public, max-age=86400')  # 缓存一天
            
            # 返回图片数据
            self.write(response.content)
            self.logger.info("图片代理请求完成")
            
        except Exception as e:
            self.logger.error(f"处理图片代理请求失败: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write(f"Internal server error: {str(e)}") 