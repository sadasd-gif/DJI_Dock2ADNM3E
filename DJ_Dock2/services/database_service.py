"""
数据库服务
负责PostgreSQL数据库的连接和操作
"""
import psycopg2
import psycopg2.extras
import json
import logging
from datetime import datetime
from typing import List, Dict, Optional, Tuple

logger = logging.getLogger('DatabaseService')


class DatabaseService:
    """PostgreSQL数据库服务"""
    
    def __init__(self, config):
        """
        初始化数据库服务
        
        Args:
            config: 应用配置对象
        """
        self.config = config
        self.logger = logger
        
        # 数据库连接配置
        self.db_config = {
            'host': getattr(config, 'DB_HOST', 'localhost'),
            'port': getattr(config, 'DB_PORT', 5432),
            'database': getattr(config, 'DB_NAME', 'task_db'),
            'user': getattr(config, 'DB_USER', 'postgres'),
            'password': getattr(config, 'DB_PASSWORD', '')
        }
        
        self.conn = None
        self.logger.info(f"数据库服务初始化完成: {self.db_config['host']}:{self.db_config['port']}/{self.db_config['database']}")
    
    def connect(self):
        """建立数据库连接"""
        try:
            if self.conn is None or self.conn.closed:
                self.conn = psycopg2.connect(**self.db_config)
                self.logger.info("数据库连接成功")
            return self.conn
        except Exception as e:
            self.logger.error(f"数据库连接失败: {str(e)}")
            raise
    
    def close(self):
        """关闭数据库连接"""
        if self.conn and not self.conn.closed:
            self.conn.close()
            self.logger.info("数据库连接已关闭")
    
    def execute_query(self, query: str, params: tuple = None) -> List[Dict]:
        """
        执行查询并返回结果
        
        Args:
            query: SQL查询语句
            params: 查询参数
            
        Returns:
            查询结果列表
        """
        try:
            conn = self.connect()
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(query, params)
                results = cursor.fetchall()
                return [dict(row) for row in results]
        except Exception as e:
            self.logger.error(f"查询执行失败: {str(e)}")
            self.logger.error(f"SQL: {query}")
            self.logger.error(f"参数: {params}")
            raise
    
    def execute_update(self, query: str, params: tuple = None) -> int:
        """
        执行更新操作
        
        Args:
            query: SQL更新语句
            params: 更新参数
            
        Returns:
            影响的行数
        """
        try:
            conn = self.connect()
            with conn.cursor() as cursor:
                cursor.execute(query, params)
                conn.commit()
                return cursor.rowcount
        except Exception as e:
            conn.rollback()
            self.logger.error(f"更新执行失败: {str(e)}")
            self.logger.error(f"SQL: {query}")
            self.logger.error(f"参数: {params}")
            raise
    
    def execute_batch(self, query: str, params_list: List[tuple]) -> int:
        """
        批量执行操作
        
        Args:
            query: SQL语句
            params_list: 参数列表
            
        Returns:
            影响的总行数
        """
        try:
            conn = self.connect()
            with conn.cursor() as cursor:
                psycopg2.extras.execute_batch(cursor, query, params_list)
                conn.commit()
                return cursor.rowcount
        except Exception as e:
            conn.rollback()
            self.logger.error(f"批量执行失败: {str(e)}")
            raise
    
    def query_tasks(self, district: str = "", operator: str = "", 
                   page_index: int = 1, page_size: int = 20) -> Tuple[List[Dict], int]:
        """
        查询任务数据（支持分页和筛选）
        
        Args:
            district: 行政区筛选
            operator: 作业人员筛选
            page_index: 页码（从1开始）
            page_size: 每页记录数
            
        Returns:
            (任务列表, 总记录数)
        """
        try:
            # 构建WHERE条件
            where_conditions = ["is_deleted = FALSE"]
            params = []
            
            if district:
                where_conditions.append("district = %s")
                params.append(district)
            
            if operator:
                where_conditions.append("operators LIKE %s")
                params.append(f"%{operator}%")
            
            where_clause = " AND ".join(where_conditions)
            
            # 查询总记录数
            count_query = f"SELECT COUNT(*) as total FROM task_data WHERE {where_clause}"
            count_result = self.execute_query(count_query, tuple(params))
            total = count_result[0]['total'] if count_result else 0
            
            # 查询分页数据
            offset = (page_index - 1) * page_size
            data_query = f"""
                SELECT 
                    bsm as id,
                    spot_code,
                    district,
                    operators,
                    create_time as "createTime",
                    status,
                    description,
                    tbbsm,
                    xzqdm
                FROM task_data
                WHERE {where_clause}
                ORDER BY create_time DESC
                LIMIT %s OFFSET %s
            """
            params.extend([page_size, offset])
            
            tasks = self.execute_query(data_query, tuple(params))
            
            # 添加序号
            for idx, task in enumerate(tasks, start=offset + 1):
                task['index'] = idx
                # 格式化时间
                if task.get('createTime'):
                    if isinstance(task['createTime'], datetime):
                        task['createTime'] = task['createTime'].strftime('%Y-%m-%d %H:%M:%S')
            
            self.logger.info(f"查询任务: district={district}, operator={operator}, "
                           f"page={page_index}, size={page_size}, total={total}, results={len(tasks)}")
            
            return tasks, total
            
        except Exception as e:
            self.logger.error(f"查询任务失败: {str(e)}")
            raise
    
    def upsert_tasks(self, tasks: List[Dict]) -> Tuple[int, int]:
        """
        批量插入或更新任务数据
        
        Args:
            tasks: 任务数据列表
            
        Returns:
            (新增数量, 更新数量)
        """
        if not tasks:
            return 0, 0
        
        try:
            conn = self.connect()
            new_count = 0
            updated_count = 0
            
            upsert_query = """
                INSERT INTO task_data (
                    bsm, spot_code, district, operators, create_time,
                    status, description, tbbsm, xzqdm, raw_data, synced_at, updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW()
                )
                ON CONFLICT (bsm) 
                DO UPDATE SET
                    spot_code = EXCLUDED.spot_code,
                    district = EXCLUDED.district,
                    operators = EXCLUDED.operators,
                    create_time = EXCLUDED.create_time,
                    status = EXCLUDED.status,
                    description = EXCLUDED.description,
                    tbbsm = EXCLUDED.tbbsm,
                    xzqdm = EXCLUDED.xzqdm,
                    raw_data = EXCLUDED.raw_data,
                    updated_at = NOW(),
                    is_deleted = FALSE
            """
            
            with conn.cursor() as cursor:
                for task in tasks:
                    # 检查是否已存在（确保类型转换）
                    task_id = str(task['id'])
                    cursor.execute("SELECT bsm FROM task_data WHERE bsm = %s", (task_id,))
                    exists = cursor.fetchone() is not None
                    
                    # 处理时间字段：空字符串转换为None
                    create_time = task.get('createTime')
                    if create_time == '' or create_time is None:
                        create_time = None
                    
                    # 执行upsert
                    cursor.execute(upsert_query, (
                        task_id,
                        task.get('spot_code', ''),
                        task.get('district', ''),
                        task.get('operators', ''),
                        create_time,
                        task.get('status', 'pending'),
                        task.get('description', ''),
                        task.get('tbbsm', ''),
                        task.get('xzqdm', ''),
                        json.dumps(task, ensure_ascii=False)
                    ))
                    
                    if exists:
                        updated_count += 1
                    else:
                        new_count += 1
                
                conn.commit()
            
            self.logger.info(f"批量upsert完成: 新增{new_count}条, 更新{updated_count}条")
            return new_count, updated_count
            
        except Exception as e:
            conn.rollback()
            self.logger.error(f"批量upsert失败: {str(e)}")
            raise
    
    def mark_deleted_tasks(self, existing_bsm_list: List[str]) -> int:
        """
        标记已删除的任务（不在最新数据中的任务）
        
        Args:
            existing_bsm_list: 当前存在的bsm列表（字符串类型）
            
        Returns:
            标记删除的数量
        """
        try:
            if not existing_bsm_list:
                return 0
            
            # 确保所有bsm都是字符串类型
            existing_bsm_list = [str(bsm) for bsm in existing_bsm_list]
            
            # 将不在列表中的记录标记为已删除
            # 使用ANY代替IN，并确保类型匹配
            query = """
                UPDATE task_data
                SET is_deleted = TRUE, updated_at = NOW()
                WHERE bsm NOT IN %s AND is_deleted = FALSE
            """
            
            conn = self.connect()
            with conn.cursor() as cursor:
                # 使用tuple确保正确的SQL格式
                cursor.execute(query, (tuple(existing_bsm_list),))
                conn.commit()
                deleted_count = cursor.rowcount
            
            self.logger.info(f"标记删除: {deleted_count}条记录")
            return deleted_count
            
        except Exception as e:
            conn.rollback()
            self.logger.error(f"标记删除失败: {str(e)}")
            raise
    
    def log_sync(self, sync_type: str, start_time: datetime, end_time: datetime,
                 total: int, new: int, updated: int, deleted: int,
                 status: str, error_msg: str = None):
        """
        记录同步日志
        
        Args:
            sync_type: 同步类型 ('full' 或 'incremental')
            start_time: 开始时间
            end_time: 结束时间
            total: 总记录数
            new: 新增数量
            updated: 更新数量
            deleted: 删除数量
            status: 状态 ('success' 或 'failed')
            error_msg: 错误信息
        """
        try:
            query = """
                INSERT INTO sync_log (
                    sync_type, start_time, end_time, total_records,
                    new_records, updated_records, deleted_records,
                    status, error_message
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            self.execute_update(query, (
                sync_type, start_time, end_time, total,
                new, updated, deleted, status, error_msg
            ))
            
            self.logger.info(f"同步日志已记录: {sync_type}, {status}")
            
        except Exception as e:
            self.logger.error(f"记录同步日志失败: {str(e)}")
    
    def get_last_sync_time(self) -> Optional[datetime]:
        """
        获取最后一次成功同步的时间
        
        Returns:
            最后同步时间，如果没有则返回None
        """
        try:
            query = """
                SELECT end_time 
                FROM sync_log 
                WHERE status = 'success'
                ORDER BY end_time DESC 
                LIMIT 1
            """
            result = self.execute_query(query)
            
            if result:
                return result[0]['end_time']
            return None
            
        except Exception as e:
            self.logger.error(f"获取最后同步时间失败: {str(e)}")
            return None
    
    def get_task_count(self) -> int:
        """获取任务总数（未删除）"""
        try:
            query = "SELECT COUNT(*) as total FROM task_data WHERE is_deleted = FALSE"
            result = self.execute_query(query)
            return result[0]['total'] if result else 0
        except Exception as e:
            self.logger.error(f"获取任务总数失败: {str(e)}")
            return 0