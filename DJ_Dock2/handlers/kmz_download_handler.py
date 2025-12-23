import os
import logging
import tornado.web

logger = logging.getLogger(__name__)

class KMZDownloadHandler(tornado.web.RequestHandler):
    """专门用于处理KMZ文件下载的处理器，解决跨域和路径问题"""
    
    def set_default_headers(self):
        """设置CORS头，允许跨域请求"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "GET, OPTIONS")
    
    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    def initialize(self, config, kmz_dir):
        """初始化处理器"""
        self.config = config
        self.kmz_dir = kmz_dir
        
    def get(self):
        """处理GET请求，下载KMZ文件"""
        try:
            # 获取文件名参数
            filename = self.get_argument('filename', None)
            
            if not filename:
                self.set_status(400)
                self.write({"error": "缺少filename参数"})
                return
            
            # 安全检查：确保文件名不包含路径分隔符
            if os.path.sep in filename or '..' in filename:
                self.set_status(400)
                self.write({"error": "非法文件名"})
                return
            
            # 构建完整的文件路径
            file_path = os.path.join(self.kmz_dir, filename)
            
            # 检查文件是否存在
            if not os.path.exists(file_path) or not os.path.isfile(file_path):
                self.set_status(404)
                self.write({"error": "文件不存在"})
                return
            
            # 设置响应头，指示这是一个下载
            self.set_header('Content-Type', 'application/vnd.google-earth.kmz')
            self.set_header('Content-Disposition', f'attachment; filename="{filename}"')
            
            # 读取并发送文件内容
            with open(file_path, 'rb') as file:
                data = file.read()
                self.write(data)
            
            # 记录成功下载
            logger.info(f"成功下载KMZ文件: {filename}")
            
        except Exception as e:
            logger.error(f"下载KMZ文件时出错: {str(e)}")
            self.set_status(500)
            self.write({"error": f"服务器错误: {str(e)}"}) 