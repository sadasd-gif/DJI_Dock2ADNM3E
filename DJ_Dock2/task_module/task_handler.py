import json
import logging
import tornado.web
from tornado.ioloop import IOLoop
from .task_service import TaskService

logger = logging.getLogger('TaskHandler')

class TaskHandler(tornado.web.RequestHandler):
    """处理图斑任务相关请求的处理器"""
    
    def set_default_headers(self):
        """设置默认响应头，支持CORS"""
        self.set_header("Access-Control-Allow-Origin", "http://localhost:8888")
        self.set_header("Access-Control-Allow-Credentials", "true")
        self.set_header("Access-Control-Allow-Headers", "x-requested-with, content-type, authorization")
        self.set_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
    
    def initialize(self, config, database_service=None):
        """初始化处理器，注入配置和数据库服务"""
        self.config = config
        self.logger = logger
        self.task_service = TaskService(config)
        self.database_service = database_service
        self.use_database = database_service is not None and getattr(config, 'ENABLE_DB_SYNC', False)
        
        if self.use_database:
            self.logger.info("TaskHandler将使用数据库查询（快速模式）")
        else:
            self.logger.info("TaskHandler将使用爬虫查询（实时模式）")
    
    def options(self):
        """处理OPTIONS预检请求"""
        self.set_status(204)
        self.finish()
    
    async def post(self):
        """处理POST请求，查询图斑任务"""
        try:
            self.logger.info("接收到图斑任务查询请求")
            
            # 解析JSON请求体
            try:
                if not self.request.body:
                    raise ValueError("请求体为空")
                data = json.loads(self.request.body)
            except json.JSONDecodeError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": f"无效的JSON格式: {str(e)}"
                })
                return
            except ValueError as e:
                self.set_status(400)
                self.write({
                    "success": False,
                    "message": str(e)
                })
                return
            
            # 获取查询参数
            district = data.get('district', '')
            operator = data.get('operator', '')
            page_index = int(data.get('page', 1))  # 页码，默认为1
            page_size = int(data.get('pageSize', 20))  # 每页记录数，默认为20
            
            self.logger.info(f"查询条件: 行政区={district}, 作业人员={operator}, 页码={page_index}, 每页记录数={page_size}")
            
            # 调用服务获取任务列表
            try:
                # 判断使用数据库还是爬虫
                if self.use_database:
                    # 使用数据库查询（快速）
                    self.logger.info("使用数据库查询")
                    result = await IOLoop.current().run_in_executor(
                        None, lambda: self._query_from_database(district, operator, page_index, page_size)
                    )
                else:
                    # 使用爬虫查询（实时）
                    self.logger.info("使用爬虫查询")
                    result = await IOLoop.current().run_in_executor(
                        None, lambda: self.task_service.query_tasks(district, operator, page_index, page_size)
                    )
                
                # 检查是否有错误信息
                if not result.get('success', False):
                    self.logger.warning(f"获取任务数据失败: {result.get('message', '未知错误')}")
                    
                    # 检查是否是授权错误
                    if "授权令牌已过期" in result.get('message', ''):
                        self.logger.error("授权令牌已过期，需要更新token")
                        self.set_status(401)  # 使用401状态码通知前端
                        self.write({
                            "success": False,
                            "message": "授权令牌已过期，请联系管理员更新token",
                            "error_code": "TOKEN_EXPIRED",
                            "data": []
                        })
                        return
                
                self.logger.info(f"成功获取任务数据: 找到 {len(result.get('data', []))} 条记录")
                
                # 插入第一条假数据（cugnew(3).zip）
                fake_task_1 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251128",
                    "index": 0,
                    "spot_code": "430112BGDC20251128",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_1",
                    "xzqdm": "430112",
                    "createTime": "2025-11-28",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew(3).zip"
                }
                
                # 插入第二条假数据（test_shp.zip）
                fake_task_2 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251129",
                    "index": 1,
                    "spot_code": "430112BGDC20251129",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_2",
                    "xzqdm": "430112",
                    "createTime": "2025-11-29",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "test_shp.zip"
                }
                
                # 插入第三条假数据（cugnew1.zip）
                fake_task_3 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251130",
                    "index": 2,
                    "spot_code": "430112BGDC20251130",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_3",
                    "xzqdm": "430112",
                    "createTime": "2025-11-30",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew1.zip"
                }
                
                # 插入第四条假数据（cugnew2.zip）
                fake_task_4 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251201",
                    "index": 3,
                    "spot_code": "430112BGDC20251201",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_4",
                    "xzqdm": "430112",
                    "createTime": "2025-12-01",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew2.zip"
                }
                
                # 插入第五条假数据（cugnew3.zip）
                fake_task_5 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251202",
                    "index": 4,
                    "spot_code": "430112BGDC20251202",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_5",
                    "xzqdm": "430112",
                    "createTime": "2025-12-02",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew3.zip"
                }
                
                # 插入第六条假数据（cugnew4.zip）
                fake_task_6 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251203",
                    "index": 5,
                    "spot_code": "430112BGDC20251203",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_6",
                    "xzqdm": "430112",
                    "createTime": "2025-12-03",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew4.zip"
                }
                
                # 插入第七条假数据（cugnew5.zip）
                fake_task_7 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251204",
                    "index": 6,
                    "spot_code": "430112BGDC20251204",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_7",
                    "xzqdm": "430112",
                    "createTime": "2025-12-04",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew5.zip"
                }
                
                # 插入第八条假数据（cugnew6.zip）
                fake_task_8 = {
                    "id": "FAKE_LOCAL_SHP_430112BGDC20251205",
                    "index": 7,
                    "spot_code": "430112BGDC20251205",
                    "district": "洪山区",
                    "operators": "徐皓冉",
                    "tbbsm": "LOCAL_SHP_DATA_8",
                    "xzqdm": "430112",
                    "createTime": "2025-12-05",
                    "status": "pending",
                    "is_local_shp": True,
                    "shp_file": "cugnew6.zip"
                }
                
                # 将假数据插入到结果列表的开头（按倒序插入，这样显示时是正序）
                fake_tasks = [fake_task_1, fake_task_2, fake_task_3, fake_task_4, 
                             fake_task_5, fake_task_6, fake_task_7, fake_task_8]
                
                if result.get('data'):
                    # 倒序插入，使得最终顺序是1,2,3,4,5,6,7,8
                    for fake_task in reversed(fake_tasks):
                        result['data'].insert(0, fake_task)
                else:
                    result['data'] = fake_tasks
                
                # 更新总数
                if 'total' in result:
                    result['total'] = result['total'] + 8 if isinstance(result['total'], int) else 8
                
                self.logger.info(f"已插入8条假数据用于本地SHP测试")
                
                # 返回处理后的结果
                self.write(result)
            except Exception as e:
                self.logger.error(f"获取任务数据失败: {str(e)}", exc_info=True)
                self.set_status(500)
                self.write({
                    "success": False,
                    "message": f"获取任务数据失败: {str(e)}"
                })
        except Exception as e:
            self.logger.error(f"处理图斑任务查询请求时发生错误: {str(e)}", exc_info=True)
            self.set_status(500)
            self.write({
                "success": False,
                "message": f"服务器内部错误: {str(e)}"
            })
    
    def _query_from_database(self, district, operator, page_index, page_size):
        """
        从数据库查询任务数据，如果数据库为空则自动降级到爬虫查询
        
        Args:
            district: 行政区
            operator: 作业人员
            page_index: 页码
            page_size: 每页记录数
            
        Returns:
            查询结果
        """
        try:
            tasks, total = self.database_service.query_tasks(
                district=district,
                operator=operator,
                page_index=page_index,
                page_size=page_size
            )
            
            # 智能降级：如果数据库总数为0且是第一页查询，可能是数据库还没有数据，降级到爬虫查询
            if total == 0 and page_index == 1:
                self.logger.warning("数据库中没有数据，降级到爬虫查询（实时获取）")
                return self.task_service.query_tasks(district, operator, page_index, page_size)
            
            return {
                "success": True,
                "data": tasks,
                "total": total,
                "source": "database"  # 标记数据来源
            }
            
        except Exception as e:
            self.logger.error(f"数据库查询失败: {str(e)}")
            # 如果数据库查询失败，降级到爬虫查询
            self.logger.warning("数据库查询异常，降级到爬虫查询")
            return self.task_service.query_tasks(district, operator, page_index, page_size)