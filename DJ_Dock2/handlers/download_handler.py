import os
import tornado.web
import logging
import mimetypes
import uuid
from urllib.parse import quote

logger = logging.getLogger('DownloadHandler')


class DownloadHandler(tornado.web.RequestHandler):
    def initialize(self, config):
        """初始化Handler，注入配置"""
        self.config = config
        self.logger = logger
        self.temp_dir = config.TEMP_DIR  # 假设配置中添加了临时目录路径

    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header('Access-Control-Allow-Methods', 'GET, OPTIONS')

    def options(self, filename=None):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()

    async def get(self, filename):
        """处理GET请求，提供文件下载"""
        try:
            self.logger.info(f"接收到文件下载请求: {filename}")

            # 安全检查：确保文件名不包含路径遍历字符
            if not self._is_safe_filename(filename):
                self.set_status(400)
                self.write({
                    "status": "error",
                    "message": "无效的文件名"
                })
                self.logger.warning(f"无效的文件名请求: {filename}")
                return

            # 构建文件路径
            file_path = os.path.join(self.temp_dir, filename)

            # 检查文件是否存在且为文件
            if not os.path.isfile(file_path):
                self.set_status(404)
                self.write({
                    "status": "error",
                    "message": "文件不存在"
                })
                self.logger.error(f"文件不存在: {file_path}")
                return

            # 获取文件的MIME类型
            content_type, _ = mimetypes.guess_type(file_path)
            if not content_type:
                content_type = 'application/octet-stream'

            # 设置响应头
            self.set_header('Content-Type', content_type)
            # 使用纯英文文件名，避免编码问题
            download_filename = filename
            self.set_header('Content-Disposition', f'attachment; filename="{download_filename}"')

            # 以块的方式读取和返回文件内容，避免大文件内存问题
            try:
                with open(file_path, 'rb') as f:
                    while True:
                        data = f.read(1024 * 1024)  # 1MB块
                        if not data:
                            break
                        self.write(data)
                        await self.flush()  # 异步刷新缓冲区
            except Exception as e:
                self.set_status(500)
                self.write({
                    "status": "error",
                    "message": "文件传输过程中发生错误"
                })
                self.logger.error(f"文件传输错误: {str(e)}", exc_info=True)
                return

            self.finish()
            self.logger.info(f"文件下载成功: {filename}")

        except Exception as e:
            self.set_status(500)
            self.write({
                "status": "error",
                "message": f"服务器内部错误: {str(e)}"
            })
            self.logger.error(f"文件下载失败: {str(e)}", exc_info=True)

    def _is_safe_filename(self, filename):
        """检查文件名是否安全，防止路径遍历攻击"""
        # 确保文件名不包含路径遍历字符
        return (
            filename == os.path.basename(filename) and
            not os.path.pardir in filename and
            not filename.startswith('.')
        )