"""
任务数据同步服务
负责从外部API爬取数据并同步到PostgreSQL数据库
"""
import logging
import time
from datetime import datetime
from typing import Dict, List
from .database_service import DatabaseService

logger = logging.getLogger('TaskSyncService')


class TaskSyncService:
    """任务数据同步服务"""
    
    def __init__(self, config, task_service, database_service: DatabaseService):
        """
        初始化同步服务
        
        Args:
            config: 应用配置
            task_service: 任务服务（用于爬取数据）
            database_service: 数据库服务
        """
        self.config = config
        self.task_service = task_service
        self.db_service = database_service
        self.logger = logger
        self.logger.info("任务同步服务初始化完成")
    
    def sync_all_data(self, districts: List[str] = None) -> Dict:
        """
        全量同步所有数据
        
        Args:
            districts: 要同步的行政区列表，默认为["天心区", "岳麓区"]
            
        Returns:
            同步结果统计
        """
        if districts is None:
            districts = ["天心区", "岳麓区"]
        
        start_time = datetime.now()
        self.logger.info(f"========== 开始全量同步 ==========")
        self.logger.info(f"同步行政区: {districts}")
        
        all_tasks = []
        total_crawled = 0
        
        try:
            # 遍历每个行政区
            for district in districts:
                self.logger.info(f"正在爬取 {district} 的数据...")
                district_tasks = self._crawl_district_data(district)
                all_tasks.extend(district_tasks)
                total_crawled += len(district_tasks)
                self.logger.info(f"{district} 爬取完成: {len(district_tasks)} 条")
            
            self.logger.info(f"总共爬取 {total_crawled} 条数据")
            
            # 批量写入数据库
            self.logger.info("开始写入数据库...")
            new_count, updated_count = self.db_service.upsert_tasks(all_tasks)
            
            # 标记已删除的记录
            existing_bsm_list = [task['id'] for task in all_tasks]
            deleted_count = self.db_service.mark_deleted_tasks(existing_bsm_list)
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            # 记录同步日志
            self.db_service.log_sync(
                sync_type='full',
                start_time=start_time,
                end_time=end_time,
                total=total_crawled,
                new=new_count,
                updated=updated_count,
                deleted=deleted_count,
                status='success'
            )
            
            result = {
                'success': True,
                'sync_type': 'full',
                'duration': f"{duration:.2f}秒",
                'total_crawled': total_crawled,
                'new_records': new_count,
                'updated_records': updated_count,
                'deleted_records': deleted_count,
                'db_total': self.db_service.get_task_count()
            }
            
            self.logger.info(f"========== 全量同步完成 ==========")
            self.logger.info(f"耗时: {duration:.2f}秒")
            self.logger.info(f"爬取: {total_crawled}条, 新增: {new_count}条, 更新: {updated_count}条, 删除: {deleted_count}条")
            self.logger.info(f"数据库总计: {result['db_total']}条")
            
            return result
            
        except Exception as e:
            end_time = datetime.now()
            error_msg = str(e)
            
            self.logger.error(f"全量同步失败: {error_msg}", exc_info=True)
            
            # 记录失败日志
            self.db_service.log_sync(
                sync_type='full',
                start_time=start_time,
                end_time=end_time,
                total=total_crawled,
                new=0,
                updated=0,
                deleted=0,
                status='failed',
                error_msg=error_msg
            )
            
            return {
                'success': False,
                'sync_type': 'full',
                'error': error_msg,
                'total_crawled': total_crawled
            }
    
    def _crawl_district_data(self, district: str) -> List[Dict]:
        """
        爬取指定行政区的所有数据
        
        Args:
            district: 行政区名称
            
        Returns:
            任务数据列表
        """
        all_tasks = []
        current_page = 1
        page_size = 100  # 每页100条
        max_pages = 500  # 最多爬取500页（约50000条数据），防止无限循环
        
        while current_page <= max_pages:
            try:
                self.logger.debug(f"  爬取 {district} 第 {current_page} 页...")
                
                # 调用原有的爬虫方法（不带作业人员筛选）
                result = self.task_service.query_tasks(
                    district=district,
                    operator="",  # 不筛选作业人员
                    page_index=current_page,
                    page_size=page_size
                )
                
                if not result.get('success'):
                    self.logger.warning(f"  第 {current_page} 页爬取失败: {result.get('message')}")
                    break
                
                tasks = result.get('data', [])
                if not tasks:
                    self.logger.info(f"  第 {current_page} 页无数据，爬取结束")
                    break
                
                all_tasks.extend(tasks)
                self.logger.debug(f"  第 {current_page} 页获取 {len(tasks)} 条，累计 {len(all_tasks)} 条")
                
                # 如果返回的数据少于page_size，说明已经是最后一页
                if len(tasks) < page_size:
                    self.logger.info(f"  已到最后一页")
                    break
                
                current_page += 1
                
                # 添加延迟，避免请求过快
                time.sleep(0.5)
                
            except Exception as e:
                self.logger.error(f"  爬取 {district} 第 {current_page} 页时出错: {str(e)}")
                break
        
        return all_tasks
    
    def sync_incremental(self, districts: List[str] = None) -> Dict:
        """
        增量同步（只同步最近更新的数据）
        注意：由于外部API可能不支持增量查询，这里实际上还是全量同步
        但可以通过对比数据库中的数据来减少写入操作
        
        Args:
            districts: 要同步的行政区列表
            
        Returns:
            同步结果统计
        """
        # 目前实现为全量同步
        # 如果外部API支持按时间筛选，可以在这里实现真正的增量同步
        self.logger.info("执行增量同步（当前实现为全量同步）")
        result = self.sync_all_data(districts)
        result['sync_type'] = 'incremental'
        return result
    
    def check_sync_status(self) -> Dict:
        """
        检查同步状态
        
        Returns:
            同步状态信息
        """
        try:
            last_sync_time = self.db_service.get_last_sync_time()
            task_count = self.db_service.get_task_count()
            
            # 获取最近5次同步日志
            recent_logs = self.db_service.execute_query("""
                SELECT sync_type, start_time, end_time, total_records,
                       new_records, updated_records, deleted_records, status
                FROM sync_log
                ORDER BY created_at DESC
                LIMIT 5
            """)
            
            return {
                'success': True,
                'last_sync_time': last_sync_time.strftime('%Y-%m-%d %H:%M:%S') if last_sync_time else None,
                'task_count': task_count,
                'recent_syncs': recent_logs
            }
            
        except Exception as e:
            self.logger.error(f"检查同步状态失败: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }