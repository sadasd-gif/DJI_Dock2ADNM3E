import tornado.web
import logging
import requests
import base64
import os
import urllib.parse
import re

logger = logging.getLogger('DirectImageHandler')

class DirectImageHandler(tornado.web.RequestHandler):
    """
    直接图片访问处理器，处理图片的直接访问和下载
    """
    
    def initialize(self, config=None):
        """初始化Handler"""
        self.logger = logger
        self.config = config
    
    async def get(self, encoded_url, filename=None):
        """
        处理GET请求，直接访问和下载图片
        
        Args:
            encoded_url: Base64编码的原始URL
            filename: 可选的文件名，用于下载
        """
        try:
            self.logger.info("接收到直接图片访问请求")
            self.logger.info(f"编码的URL: {encoded_url}")
            self.logger.info(f"文件名: {filename}")
            
            if not encoded_url:
                self.logger.error("未提供编码的图片URL")
                self.set_status(400)
                self.write("Missing encoded image URL")
                return
            
            # 解码URL，处理填充问题
            try:
                # 添加必要的填充
                padding_needed = len(encoded_url) % 4
                if padding_needed:
                    encoded_url += '=' * (4 - padding_needed)
                
                self.logger.info(f"添加填充后的编码URL: {encoded_url}")
                decoded_url = base64.urlsafe_b64decode(encoded_url.encode()).decode()
                self.logger.info(f"解码后的URL: {decoded_url}")
                
                # 验证解码后的URL格式
                if not decoded_url.startswith(('http://', 'https://')):
                    self.logger.error(f"解码后的URL格式无效: {decoded_url}")
                    self.set_status(400)
                    self.write(f"Invalid URL format after decoding")
                    return
            except Exception as e:
                self.logger.error(f"URL解码失败: {str(e)}")
                self.set_status(400)
                self.write(f"URL decoding failed: {str(e)}")
                return
            
            # 检查解码后的URL是否是代理URL，如果是，提取原始DJI URL
            if 'localhost:8080/api/proxy/image' in decoded_url or '/api/proxy/image' in decoded_url:
                # 提取原始URL参数
                match = re.search(r'url=([^&]+)', decoded_url)
                if match:
                    # 获取并解码原始URL
                    original_url = urllib.parse.unquote(match.group(1))
                    self.logger.info(f"从代理URL中提取出原始URL: {original_url}")
                    decoded_url = original_url
                else:
                    self.logger.error("无法从代理URL中提取原始URL")
                    self.set_status(400)
                    self.write("Invalid proxy URL format")
                    return
            
            # 提取域名，用于设置Host头
            domain = None
            try:
                url_parts = re.match(r'https?://([^/]+)', decoded_url)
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
            
            # 准备下载参数
            is_download = bool(filename)
            
            # 如果是下载请求，添加响应内容处置参数
            if is_download and 'response-content-disposition=' not in decoded_url:
                # 确保URL中有参数分隔符
                if '?' not in decoded_url:
                    decoded_url += '?'
                elif not decoded_url.endswith('?') and not decoded_url.endswith('&'):
                    decoded_url += '&'
                
                # 添加content-disposition参数
                encoded_filename = urllib.parse.quote(filename)
                decoded_url += f'response-content-disposition=attachment%3Bfilename%3D%22{encoded_filename}%22%3Bfilename%2A%3Dutf-8%27%27{encoded_filename}'
            
            self.logger.info(f"最终请求URL: {decoded_url}")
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
            
            # 发送请求获取图片，使用更长的超时时间
            self.logger.info("开始请求图片资源")
            response = session.get(
                decoded_url, 
                headers=headers, 
                stream=True, 
                timeout=30,  # 增加超时时间
                allow_redirects=True,
                verify=False,  # 不验证SSL证书
                proxies=proxies  # 使用代理
            )
            
            # 记录响应信息
            self.logger.info(f"图片请求响应状态码: {response.status_code}")
            self.logger.info(f"图片请求响应头: {dict(response.headers)}")
            
            # 检查响应状态
            if response.status_code != 200:
                self.logger.error(f"图片请求失败，状态码: {response.status_code}")
                self.logger.error(f"响应内容: {response.text[:500]}")
                self.set_status(response.status_code)
                self.write(f"Failed to fetch image: {response.status_code}")
                return
            
            # 设置响应头
            content_type = response.headers.get('Content-Type', 'image/jpeg')
            self.set_header('Content-Type', content_type)
            
            # 如果是下载请求，设置Content-Disposition头
            if is_download:
                clean_filename = os.path.basename(filename)
                self.set_header('Content-Disposition', f'attachment; filename="{clean_filename}"')
            else:
                # 如果不是下载，添加缓存控制
                self.set_header('Cache-Control', 'public, max-age=86400')  # 缓存一天
            
            # 返回图片数据
            self.write(response.content)
            self.logger.info("直接图片请求完成")
            
        except Exception as e:
            self.logger.error(f"处理直接图片请求失败: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write(f"Internal server error: {str(e)}") 