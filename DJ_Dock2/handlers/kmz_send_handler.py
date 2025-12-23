#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KMZ文件发送处理器
将KMZ文件发送到指定的接收端
"""

import tornado.web
import logging
import os
import requests
import json

logger = logging.getLogger(__name__)


class KMZSendHandler(tornado.web.RequestHandler):
    """KMZ文件发送处理器"""
    
    def set_default_headers(self):
        """设置CORS头"""
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
    
    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
    
    def initialize(self, config):
        self.config = config
    
    async def post(self):
        """发送KMZ文件到接收端"""
        try:
            # 解析请求参数
            data = json.loads(self.request.body)
            kmz_url = data.get("kmz_url")
            kmz_path_param = data.get("kmz_path")  # 新增：支持直接传递文件路径
            filename = data.get("filename")
            cluster_id = data.get("cluster_id", "")
            # 从配置文件读取默认IP
            receiver_ip = data.get("receiver_ip", self.config.TARGET_HOST_IP)
            receiver_port = data.get("receiver_port", self.config.TARGET_HOST_PORT)
            
            # 支持三种方式：直接路径、URL或filename
            if kmz_path_param:
                # 直接使用传递的文件路径（最优先）
                kmz_path = kmz_path_param
                filename = os.path.basename(kmz_path)
                logger.info(f"使用直接文件路径: {kmz_path}")
            elif kmz_url:
                # 从URL提取文件名
                filename = os.path.basename(kmz_url)
                # 构建完整路径
                if kmz_url.startswith('/temp/'):
                    temp_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp")
                    kmz_path = os.path.join(temp_dir, filename)
                elif kmz_url.startswith('/static/'):
                    static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
                    kmz_path = os.path.join(static_dir, kmz_url[8:])  # 去掉 /static/
                else:
                    kmz_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), kmz_url.lstrip('/'))
                logger.info(f"从URL构建路径: {kmz_path}")
            elif filename:
                # 尝试在temp和static目录查找
                temp_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "temp")
                kmz_path = os.path.join(temp_dir, filename)
                
                if not os.path.exists(kmz_path):
                    kmz_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static", "results", "kmz")
                    kmz_path = os.path.join(kmz_dir, filename)
                logger.info(f"从filename查找路径: {kmz_path}")
            else:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": "缺少kmz_path、kmz_url或filename参数"
                })
                return
            
            # 检查文件是否存在
            if not os.path.exists(kmz_path):
                self.set_status(404)
                self.write({
                    "success": False,
                    "message": f"KMZ文件不存在: {kmz_path}"
                })
                return
            
            logger.info(f"准备发送KMZ文件: {filename} 到 {receiver_ip}:{receiver_port}")
            
            # 读取KMZ文件
            with open(kmz_path, 'rb') as f:
                kmz_data = f.read()
            
            # 发送到接收端
            receiver_url = f"http://{receiver_ip}:{receiver_port}/api/receive_kmz"
            
            files = {'file': (filename, kmz_data, 'application/vnd.google-earth.kmz')}
            form_data = {'cluster_id': cluster_id, 'filename': filename}
            
            try:
                response = requests.post(receiver_url, files=files, data=form_data, timeout=30)
                
                if response.status_code == 200:
                    logger.info(f"✓ KMZ文件发送成功: {filename}")
                    self.write({
                        "success": True,
                        "message": "KMZ文件发送成功",
                        "filename": filename,
                        "receiver": f"{receiver_ip}:{receiver_port}",
                        "file_size": len(kmz_data)
                    })
                else:
                    logger.error(f"✗ KMZ文件发送失败: HTTP {response.status_code}")
                    self.set_status(500)
                    self.write({
                        "success": False,
                        "message": f"接收端响应错误: HTTP {response.status_code}",
                        "response": response.text
                    })
            except requests.exceptions.ConnectionError:
                logger.error(f"✗ 无法连接到接收端: {receiver_ip}:{receiver_port}")
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"无法连接到接收端 {receiver_ip}:{receiver_port}，请确保接收端服务已启动"
                })
            except requests.exceptions.Timeout:
                logger.error("✗ 发送KMZ文件超时")
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": "发送超时，请检查网络连接"
                })
            
        except Exception as e:
            logger.error(f"发送KMZ文件时出错: {str(e)}")
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"发送失败: {str(e)}"
            })
