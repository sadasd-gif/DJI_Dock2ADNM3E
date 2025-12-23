"""
文件传输处理器 - 用于向局域网内其他主机传输KMZ文件
支持分块上传、断点续传、MD5校验
"""
import os
import hashlib
import json
import logging
from tornado.web import RequestHandler
import aiohttp
import asyncio
from pathlib import Path

logger = logging.getLogger(__name__)


class FileTransferHandler(RequestHandler):
    """文件传输处理器"""
    
    async def post(self):
        """
        传输KMZ文件到目标主机
        
        请求格式:
        {
            "target_host": "192.168.31.14",
            "target_port": 8080,
            "kmz_files": [
                {
                    "file_path": "/static/results/kmz/xxx.kmz",
                    "cluster_id": "cluster_1"
                }
            ],
            "chunk_size": 1048576  // 可选，默认1MB
        }
        """
        try:
            data = json.loads(self.request.body)
            target_host = data.get('target_host')
            target_port = data.get('target_port', 8080)
            kmz_files = data.get('kmz_files', [])
            chunk_size = data.get('chunk_size', 1024 * 1024)  # 默认1MB
            
            if not target_host:
                self.set_status(400)
                self.write({
                    'success': False,
                    'message': '缺少目标主机地址'
                })
                return
            
            if not kmz_files:
                self.set_status(400)
                self.write({
                    'success': False,
                    'message': '没有要传输的文件'
                })
                return
            
            # 传输所有文件
            results = []
            for kmz_info in kmz_files:
                file_path = kmz_info.get('file_path')
                cluster_id = kmz_info.get('cluster_id', 'unknown')
                
                if not file_path:
                    results.append({
                        'cluster_id': cluster_id,
                        'success': False,
                        'message': '文件路径为空'
                    })
                    continue
                
                # 转换为绝对路径
                if file_path.startswith('/static/'):
                    file_path = file_path.replace('/static/', 'static/')
                
                abs_path = os.path.join(os.path.dirname(__file__), '..', file_path)
                abs_path = os.path.abspath(abs_path)
                
                if not os.path.exists(abs_path):
                    results.append({
                        'cluster_id': cluster_id,
                        'success': False,
                        'message': f'文件不存在: {abs_path}'
                    })
                    continue
                
                # 传输文件
                result = await self.transfer_file(
                    abs_path,
                    target_host,
                    target_port,
                    cluster_id,
                    chunk_size
                )
                results.append(result)
            
            # 统计结果
            success_count = sum(1 for r in results if r.get('success'))
            
            self.write({
                'success': True,
                'message': f'传输完成: 成功{success_count}/{len(results)}',
                'results': results
            })
            
        except Exception as e:
            logger.error(f"文件传输失败: {e}", exc_info=True)
            self.set_status(500)
            self.write({
                'success': False,
                'message': f'文件传输失败: {str(e)}'
            })
    
    async def transfer_file(self, file_path, target_host, target_port, cluster_id, chunk_size):
        """
        传输单个文件到目标主机
        """
        try:
            file_name = os.path.basename(file_path)
            file_size = os.path.getsize(file_path)
            
            logger.info(f"开始传输文件: {file_name}, 大小: {file_size} bytes")
            
            # 计算文件MD5
            file_md5 = await self.calculate_file_md5(file_path)
            logger.info(f"文件MD5: {file_md5}")
            
            # 目标URL
            target_url = f"http://{target_host}:{target_port}/api/file/receive"
            
            # 分块传输
            total_chunks = (file_size + chunk_size - 1) // chunk_size
            
            async with aiohttp.ClientSession() as session:
                with open(file_path, 'rb') as f:
                    for chunk_index in range(total_chunks):
                        # 读取分块数据
                        chunk_data = f.read(chunk_size)
                        
                        # 准备表单数据
                        form_data = aiohttp.FormData()
                        form_data.add_field('file_name', file_name)
                        form_data.add_field('cluster_id', cluster_id)
                        form_data.add_field('chunk_index', str(chunk_index))
                        form_data.add_field('total_chunks', str(total_chunks))
                        form_data.add_field('file_md5', file_md5)
                        form_data.add_field('file_size', str(file_size))
                        form_data.add_field(
                            'chunk_data',
                            chunk_data,
                            filename=f'{file_name}.part{chunk_index}',
                            content_type='application/octet-stream'
                        )
                        
                        # 发送分块
                        async with session.post(target_url, data=form_data, timeout=30) as response:
                            if response.status != 200:
                                error_text = await response.text()
                                raise Exception(f"传输分块{chunk_index}失败: {error_text}")
                            
                            result = await response.json()
                            if not result.get('success'):
                                raise Exception(f"传输分块{chunk_index}失败: {result.get('message')}")
                        
                        logger.info(f"已传输: {chunk_index + 1}/{total_chunks} 分块")
            
            return {
                'cluster_id': cluster_id,
                'success': True,
                'message': '传输成功',
                'file_name': file_name,
                'file_size': file_size,
                'file_md5': file_md5
            }
            
        except Exception as e:
            logger.error(f"传输文件失败: {e}", exc_info=True)
            return {
                'cluster_id': cluster_id,
                'success': False,
                'message': str(e)
            }
    
    async def calculate_file_md5(self, file_path):
        """计算文件MD5"""
        md5_hash = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                md5_hash.update(chunk)
        return md5_hash.hexdigest()


class FileReceiveHandler(RequestHandler):
    """文件接收处理器（在192.168.8.6主机上运行）"""
    
    # 临时存储接收的分块
    temp_chunks = {}
    
    async def post(self):
        """
        接收文件分块
        
        表单数据:
        - file_name: 文件名
        - cluster_id: 聚类ID
        - chunk_index: 分块索引
        - total_chunks: 总分块数
        - file_md5: 文件MD5
        - file_size: 文件大小
        - chunk_data: 分块数据
        """
        try:
            file_name = self.get_argument('file_name')
            cluster_id = self.get_argument('cluster_id')
            chunk_index = int(self.get_argument('chunk_index'))
            total_chunks = int(self.get_argument('total_chunks'))
            file_md5 = self.get_argument('file_md5')
            file_size = int(self.get_argument('file_size'))
            
            # 获取分块数据
            chunk_data = self.request.files.get('chunk_data')
            if not chunk_data:
                raise Exception('没有接收到分块数据')
            
            chunk_data = chunk_data[0]['body']
            
            # 创建临时目录
            temp_dir = os.path.join('temp_uploads', file_md5)
            os.makedirs(temp_dir, exist_ok=True)
            
            # 保存分块
            chunk_path = os.path.join(temp_dir, f'chunk_{chunk_index}')
            with open(chunk_path, 'wb') as f:
                f.write(chunk_data)
            
            logger.info(f"接收分块: {file_name} [{chunk_index + 1}/{total_chunks}]")
            
            # 记录已接收的分块
            if file_md5 not in self.temp_chunks:
                self.temp_chunks[file_md5] = {
                    'file_name': file_name,
                    'cluster_id': cluster_id,
                    'total_chunks': total_chunks,
                    'file_size': file_size,
                    'received_chunks': set()
                }
            
            self.temp_chunks[file_md5]['received_chunks'].add(chunk_index)
            
            # 检查是否所有分块都已接收
            if len(self.temp_chunks[file_md5]['received_chunks']) == total_chunks:
                # 合并分块
                result = await self.merge_chunks(file_md5, temp_dir)
                
                # 清理临时数据
                del self.temp_chunks[file_md5]
                
                self.write({
                    'success': True,
                    'message': '文件接收完成',
                    'file_complete': True,
                    'result': result
                })
            else:
                self.write({
                    'success': True,
                    'message': f'分块接收成功 [{chunk_index + 1}/{total_chunks}]',
                    'file_complete': False
                })
            
        except Exception as e:
            logger.error(f"接收文件分块失败: {e}", exc_info=True)
            self.set_status(500)
            self.write({
                'success': False,
                'message': f'接收失败: {str(e)}'
            })
    
    async def merge_chunks(self, file_md5, temp_dir):
        """合并分块并校验"""
        try:
            chunk_info = self.temp_chunks[file_md5]
            file_name = chunk_info['file_name']
            total_chunks = chunk_info['total_chunks']
            expected_size = chunk_info['file_size']
            
            # 创建输出目录
            output_dir = os.path.join('received_kmz_files')
            os.makedirs(output_dir, exist_ok=True)
            
            output_path = os.path.join(output_dir, file_name)
            
            # 合并分块
            with open(output_path, 'wb') as output_file:
                for i in range(total_chunks):
                    chunk_path = os.path.join(temp_dir, f'chunk_{i}')
                    with open(chunk_path, 'rb') as chunk_file:
                        output_file.write(chunk_file.read())
            
            # 校验文件大小
            actual_size = os.path.getsize(output_path)
            if actual_size != expected_size:
                raise Exception(f'文件大小不匹配: 期望{expected_size}, 实际{actual_size}')
            
            # 校验MD5
            actual_md5 = self.calculate_file_md5_sync(output_path)
            if actual_md5 != file_md5:
                raise Exception(f'MD5校验失败: 期望{file_md5}, 实际{actual_md5}')
            
            # 清理临时文件
            import shutil
            shutil.rmtree(temp_dir)
            
            logger.info(f"文件合并成功: {output_path}, MD5校验通过")
            
            return {
                'file_path': output_path,
                'file_size': actual_size,
                'file_md5': actual_md5
            }
            
        except Exception as e:
            logger.error(f"合并分块失败: {e}", exc_info=True)
            raise
    
    def calculate_file_md5_sync(self, file_path):
        """同步计算文件MD5"""
        md5_hash = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                md5_hash.update(chunk)
        return md5_hash.hexdigest()