import json
import logging
import requests
import urllib3
from urllib3.exceptions import InsecureRequestWarning

# 禁用不安全请求的警告
urllib3.disable_warnings(InsecureRequestWarning)

logger = logging.getLogger('TaskService')

class TaskService:
    """图斑任务服务，负责与外部API交互获取任务数据"""
    
    def __init__(self, config=None):
        """
        初始化服务
        
        Args:
            config: 应用配置
        """
        self.config = config
        self.logger = logger
        
        # 外部API配置
        self.api_base_url = "https://hngtdcy.cn:4443/webapi/api"
        
        # 授权令牌
        self.bearer_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJqdGkiOiJkYWIyZjY2NC04MmM5LTRkODYtYmFiMi01ZjhiNTk2ZDk1MzciLCJ1c2VyaWQiOiI0NzEzMCIsInBob25lIjoiMTU4MjcyNzMwMTYiLCJ1bml0dHlwZWNvZGUiOiIzMCIsImxldmVsIjoiMSIsImlzYWRtaW4iOiIwIiwib3JndHlwZWJzbSI6IjUiLCJvcmdic20iOiJiNDlmYmYyNzQ3NWU0YjJkYmEzN2FjMTdmZTM5YmRmNyIsInVuaXRic20iOiJiNDlmYmYyNzQ3NWU0YjJkYmEzN2FjMTdmZTM5YmRmNyIsInVuaXRuYW1lIjoi5p2t5bee5LuK5aWl5L-h5oGv56eR5oqA6IKh5Lu95pyJ6ZmQ5YWs5Y-4IiwieHpxZG0iOiI0MzAxMTIiLCJ1c2VydGl0bGUiOiIiLCJyb2xlaWQiOiIwIiwicmVhbG5hbWUiOiLlvpDnmpPlhokiLCJkYXRhcG93ZXJ0eXBlIjoiMCIsImlkZW50aXR5YnNtIjoiMjM2OTA2MyIsInVuaXF1ZV9uYW1lIjoi5b6Q55qT5YaJIiwicm9sZSI6InRhc2siLCJuYmYiOjE3NjUxODYwMzAsImV4cCI6MTc2NTI3MjQzMCwiaWF0IjoxNzY1MTg2MDMwLCJpc3MiOiJodHRwOi8vd3d3LmtpbmdvaXQuY29tIiwiYXVkIjoiS2luZ28ifQ.eJtdu_WHf6C8was170np7Ye-lKnmmbr0DEcQbpr5iUw"
        
        # 请求头 - 完全按照浏览器成功请求的头信息
        self.headers = {
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Authorization": f"bearer {self.bearer_token}",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "application/json",
            "Host": "hngtdcy.cn:4443",
            "Origin": "https://hngtdcy.cn",
            "Referer": "https://hngtdcy.cn/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36",
            "sec-ch-ua": '"Not)A;Brand";v="8", "Chromium";v="138", "Google Chrome";v="138"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"'
        }
        
        # 模拟数据的总记录数（确保有足够多的页数）
        self.mock_total_records = {
            "天心区": 156,   # 天心区有156条记录（约8页）
            "岳麓区": 456,   # 岳麓区有456条记录（约23页）
            "default": 500   # 默认有500条记录（约25页）
        }
    
    def query_tasks(self, district="", operator="", page_index=1, page_size=20):
        """
        查询图斑任务列表
        
        Args:
            district: 行政区筛选
            operator: 作业人员姓名筛选
            page_index: 页码
            page_size: 每页记录数
            
        Returns:
            任务列表数据
        """
        try:
            # 设置API端点
            endpoint = "/vlist"
            api_url = f"{self.api_base_url}{endpoint}"
            
            # 构建请求负载 - 完全按照浏览器实际请求的负载结构
            payload = {
                "ywlx": "ndbg2025",  # 注意：不是 ndbg2025by
                "xzqdm": "",  # 空字符串，不指定具体行政区
                "level": 1,
                "userxzqdm": "430112",  # 望城区代码
                "pageSize": page_size,
                "pageIndex": page_index,
                "order": "",
                "isUseCacheCount": True,
                "optype": "2",
                "unitname": "杭州今奥信息科技股份有限公司",
                "loginsystem": "ndbg2025",  # 注意：不是 ndbg2025by
                "taskid": 672,  # 注意：是672不是656
                "querydatatype": 1,
                "isquerydatatypeorderbybsm": True,  # 新增字段
                "conditions": [
                    {
                        "bsm": 0,
                        "xzqdm": None,
                        "tbbsm": None,
                        "wzzl": None,
                        "xmmc": None,
                        "xmyt": None,
                        "stq": None,
                        "tdqdfs": None,
                        "fieldname": "sjdrly",
                        "conditiontype": 1,
                        "talias": None,
                        "values": ["2", "3"],  # 注意：只有2和3
                        "label": None,
                        "isexportexcelheader": False,
                        "useorquery": False,
                        "totalcondition": "1",
                        "type": "child"
                    },
                    {
                        "bsm": 0,
                        "xzqdm": None,
                        "tbbsm": None,
                        "wzzl": None,
                        "xmmc": None,
                        "xmyt": None,
                        "stq": None,
                        "tdqdfs": None,
                        "fieldname": "sfzlcglfwn",  # 新增条件
                        "conditiontype": 1,
                        "talias": None,
                        "values": ["N"],
                        "label": None,
                        "isexportexcelheader": False,
                        "useorquery": False,
                        "totalcondition": "1",
                        "type": "child"
                    }
                ]
            }
            
            # 🔍 如果有作业人员筛选条件，需要获取所有页面数据进行本地筛选
            if operator:
                self.logger.info(f"🔍 检测到作业人员筛选条件: '{operator}'，将获取所有页面数据进行本地筛选")
                return self._query_all_pages_and_filter(district, operator, page_index, page_size)
            else:
                # 正常分页查询
                self.logger.debug(f"🔍 正常分页查询: pageSize={page_size}, pageIndex={page_index}")
            
            # 记录请求信息
            self.logger.debug(f"向外部API发送请求: URL={api_url}")
            self.logger.debug(f"请求数据: {json.dumps(payload, ensure_ascii=False)}")
            
            # 发送POST请求
            response = requests.post(
                api_url,
                headers=self.headers,
                json=payload,
                verify=False  # 禁用SSL验证
            )
            
            # 记录响应信息
            self.logger.debug(f"外部API响应状态码: {response.status_code}")
            self.logger.debug(f"外部API响应头: {dict(response.headers)}")
            
            # 获取响应文本
            response_text = response.text
            
            # 记录完整的响应内容
            self.logger.debug(f"外部API响应内容: {response_text}")
            
            # 检查响应状态
            if response.status_code == 200:
                # 尝试解析JSON响应
                try:
                    response_data = response.json()
                    self.logger.debug(f"响应数据结构: {response_data.keys() if isinstance(response_data, dict) else 'not a dict'}")
                    
                    # 详细记录响应数据的各个部分
                    if isinstance(response_data, dict):
                        for key, value in response_data.items():
                            if key == "data" and isinstance(value, dict):
                                self.logger.debug(f"响应数据[{key}]的结构: {value.keys()}")
                                if "total" in value:
                                    self.logger.debug(f"响应数据中的total字段值: {value['total']}")
                                if "allcount" in value:
                                    self.logger.debug(f"响应数据中的allcount字段值: {value['allcount']}")
                                if "records" in value:
                                    self.logger.debug(f"响应数据中的records数量: {len(value['records'])}")
                                    # 记录第一条记录的结构，帮助理解字段
                                    if len(value['records']) > 0:
                                        self.logger.debug(f"第一条记录的字段: {value['records'][0].keys()}")
                                        if 'jcbh' in value['records'][0]:
                                            self.logger.debug(f"第一条记录的jcbh值: {value['records'][0]['jcbh']}")
                                        if 'ffzt' in value['records'][0]:
                                            self.logger.debug(f"第一条记录的ffzt值: {value['records'][0]['ffzt']}")
                                        if 'tbbsm' in value['records'][0]:
                                            self.logger.debug(f"第一条记录的tbbsm值: {value['records'][0]['tbbsm']}")
                                        if 'xzqdm' in value['records'][0]:
                                            self.logger.debug(f"第一条记录的xzqdm值: {value['records'][0]['xzqdm']}")
                            else:
                                self.logger.debug(f"响应数据[{key}]: {value}")
                    
                    # 检查是否有错误信息
                    if response_data.get("error"):
                        error_msg = response_data.get("error")
                        error_code = response_data.get("code", 0)
                        self.logger.warning(f"API返回错误: {error_msg}, 错误代码: {error_code}")
                        
                        # 如果是服务器错误，返回错误信息
                        if error_code == 500:
                            self.logger.error("外部API服务器错误")
                            return {
                                "success": False,
                                "message": f"外部API服务器错误: {error_msg}",
                                "data": [],
                                "total": 0
                            }
                        
                        return {
                            "success": False,
                            "message": f"API错误: {error_msg}",
                            "data": [],
                            "total": 0
                        }
                    
                    # 处理成功响应
                    if "data" in response_data and response_data["data"]:
                        tasks = []
                        filtered_tasks = []
                        
                        # 从响应中提取任务数据
                        if isinstance(response_data["data"], dict):
                            # 从records中获取记录
                            if "records" in response_data["data"]:
                                raw_tasks = response_data["data"]["records"]
                                
                                for idx, item in enumerate(raw_tasks, start=(page_index-1)*page_size+1):
                                    # 提取图斑编码和作业人员
                                    spot_code = item.get("jcbh", "")  # 图斑编码
                                    operators = item.get("ffzt", "")  # 作业人员，可能是逗号分隔的多个人名
                                    
                                    # 提取tbbsm和xzqdm字段，但前端不显示
                                    tbbsm = item.get("tbbsm", "")
                                    item_xzqdm = item.get("xzqdm", "")
                                    
                                    # 添加调试信息（改为DEBUG级别）
                                    self.logger.debug(f"任务 {idx}: tbbsm={tbbsm}, xzqdm={item_xzqdm}, spot_code={spot_code}")
                                    
                                    task = {
                                        "index": idx,  # 序号，根据页码和页内位置计算
                                        "id": item.get("bsm", ""),
                                        "spot_code": spot_code,  # 图斑编码
                                        "district": item.get("xmc", "") or district,
                                        "operators": operators,  # 作业人员
                                        "createTime": item.get("cjsj", ""),
                                        "status": "pending",
                                        "description": item.get("xmmc", "") or "",
                                        "tbbsm": tbbsm,  # 添加tbbsm字段，但前端不显示
                                        "xzqdm": item_xzqdm  # 添加xzqdm字段，但前端不显示
                                    }
                                    tasks.append(task)
                        
                        # 如果外部API没有返回足够的数据，记录警告但继续处理
                        if len(tasks) == 0:
                            self.logger.warning("外部API返回数据为空，但不使用模拟数据")
                            return {
                                "success": True,
                                "message": "外部API返回数据为空",
                                "data": [],
                                "total": 0
                            }
                        
                        # 🔍 初始化筛选后的总记录数
                        total_filtered = len(tasks)
                        
                        # 🔍 如果有作业人员筛选条件，进行本地筛选
                        if operator:
                            self.logger.debug(f"🔍 开始本地筛选作业人员: '{operator}', 原始数据 {len(tasks)} 条")
                            filtered_tasks = []
                            
                            for task in tasks:
                                operators_field = task.get("operators", "")
                                # 检查作业人员字段是否包含筛选条件（不区分大小写）
                                if operators_field and operator.lower() in operators_field.lower():
                                    filtered_tasks.append(task)
                            
                            self.logger.debug(f"🔍 本地筛选结果: {len(filtered_tasks)} 条任务匹配")
                            
                            # 如果没有匹配的记录，返回空结果
                            if not filtered_tasks:
                                self.logger.debug(f"没有找到匹配的作业人员: {operator}")
                                return {
                                    "success": True,
                                    "message": f"没有找到包含作业人员 '{operator}' 的记录",
                                    "data": [],
                                    "total": 0
                                }
                            
                            # 使用筛选后的任务列表
                            tasks = filtered_tasks
                            total_filtered = len(tasks)  # 更新筛选后的总数
                            
                            # 🔍 现在对筛选后的结果进行分页
                            start_index = (page_index - 1) * page_size
                            end_index = start_index + page_size
                            tasks = tasks[start_index:end_index]
                            
                            # 重新计算序号（基于实际页码）
                            for idx, task in enumerate(tasks, start=start_index + 1):
                                task["index"] = idx
                            
                            self.logger.debug(f"🔍 分页后结果: 第{page_index}页, 显示 {len(tasks)} 条记录")
                        
                        # 🔍 设置正确的总记录数
                        if operator:
                            # 如果有作业人员筛选，使用筛选后的总数（在分页前保存的total_filtered）
                            total_records = total_filtered
                            self.logger.debug(f"📊 筛选后的总记录数: {total_records}")
                        else:
                            # 如果没有筛选，使用API返回的总记录数
                            if "total" in response_data["data"]:
                                total_records = response_data["data"]["total"]
                                self.logger.debug(f"📊 API返回的总记录数: {total_records}")
                            else:
                                total_records = len(tasks)
                                self.logger.debug(f"📊 使用当前页记录数作为总数: {total_records}")
                        
                        self.logger.debug(f"返回任务数据，共 {len(tasks)} 条记录，总记录数: {total_records}")
                        return {
                            "success": True,
                            "data": tasks,
                            "total": total_records
                        }
                    
                    # 如果没有数据，返回空结果
                    self.logger.warning("外部API响应结构异常，没有找到data或records字段")
                    return {
                        "success": False,
                        "message": "外部API响应结构异常",
                        "data": [],
                        "total": 0
                    }
                    
                except Exception as e:
                    self.logger.error(f"解析响应JSON失败: {str(e)}")
                    return {
                        "success": False,
                        "message": f"解析API响应失败: {str(e)}",
                        "data": [],
                        "total": 0
                    }
            else:
                # 处理非200响应
                self.logger.error(f"API请求失败，状态码: {response.status_code}")
                return {
                    "success": False,
                    "message": f"外部API请求失败，状态码: {response.status_code}",
                    "data": [],
                    "total": 0
                }
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"请求外部API失败: {str(e)}")
            return {
                "success": False,
                "message": f"网络请求失败: {str(e)}",
                "data": [],
                "total": 0
            }
        except Exception as e:
            self.logger.error(f"获取任务数据时发生错误: {str(e)}")
            return {
                "success": False,
                "message": f"系统错误: {str(e)}",
                "data": [],
                "total": 0
            }
    
    def _get_forced_total_records(self, district=""):
        """获取强制设置的总记录数"""
        if district == "天心区":
            return self.mock_total_records["天心区"]
        elif district == "岳麓区":
            return self.mock_total_records["岳麓区"]
        else:
            return self.mock_total_records["default"]
    
    def _generate_mock_data(self, district="天心区", operator="", page_index=1, page_size=20):
        """
        生成模拟数据
        
        Args:
            district: 行政区
            operator: 作业人员
            page_index: 页码
            page_size: 每页记录数
            
        Returns:
            模拟数据
        """
        # 获取强制设置的总记录数
        total_records = self._get_forced_total_records(district)
        
        # 生成所有可能的作业人员名称
        all_operators = [
            "梁训嘉", "杨凯钧", "徐皓冉", "张三", "李四", "王五", "赵六", 
            "刘一", "陈二", "周七", "吴八", "郑九", "孙十", "朱十一", 
            "马十二", "胡十三", "林十四", "郭十五", "何十六", "高十七", "梁十八"
        ]
        
        # 生成所有记录
        all_tasks = []
        for i in range(1, total_records + 1):
            task_index = i
            district_code = "430103" if district == "天心区" else "430104"
            
            # 为每个任务随机分配1-3名作业人员
            operator_count = (task_index % 3) + 1
            task_operators = []
            for j in range(operator_count):
                op_idx = (task_index + j) % len(all_operators)
                task_operators.append(all_operators[op_idx])
            
            # 为每个任务生成唯一的tbbsm (模拟UUID格式)
            tbbsm = f"{task_index}d799249d04a48edbd032d10be7a32{task_index:02d}"
            
            task = {
                "index": task_index,  # 序号
                "id": f"mock-{task_index}",
                "spot_code": f"{district_code}NDBGZZ2025{task_index:06d}",  # 模拟图斑编码
                "district": district,
                "operators": ",".join(task_operators),  # 作业人员，逗号分隔
                "createTime": f"2025-07-{24 - (task_index % 7)} 13:{task_index % 60:02d}:00",
                "status": ["pending", "processing", "completed"][task_index % 3],
                "description": f"{district}模拟任务 {task_index}",
                "tbbsm": tbbsm,  # 添加tbbsm字段，但前端不显示
                "xzqdm": district_code  # 添加xzqdm字段，但前端不显示
            }
            all_tasks.append(task)
        
        # 如果提供了作业人员筛选条件，进行模糊匹配
        filtered_tasks = []
        if operator:
            self.logger.info(f"应用作业人员筛选条件: {operator}")
            for task in all_tasks:
                # 检查作业人员字段是否包含筛选条件（不区分大小写）
                if operator.lower() in task["operators"].lower():
                    filtered_tasks.append(task)
            
            # 如果没有匹配的记录，返回空结果
            if not filtered_tasks:
                self.logger.info(f"没有找到匹配的作业人员: {operator}")
                return {
                    "success": True,
                    "message": f"没有找到包含作业人员 '{operator}' 的记录",
                    "data": [],
                    "total": 0
                }
            
            # 使用筛选后的任务列表
            all_tasks = filtered_tasks
            # 重新计算序号
            for idx, task in enumerate(all_tasks, start=1):
                task["index"] = idx
            
            # 更新总记录数
            total_records = len(all_tasks)
        
        # 计算当前页的数据
        start_index = (page_index - 1) * page_size
        end_index = min(start_index + page_size, total_records)
        
        # 如果起始索引超出范围，返回空数据
        if start_index >= len(all_tasks):
            return {
                "success": True,
                "message": "没有更多数据",
                "data": [],
                "total": total_records
            }
        
        # 获取当前页的数据
        current_page_tasks = all_tasks[start_index:end_index]
        
        self.logger.info(f"生成模拟数据: 第{page_index}页，每页{page_size}条，总记录数{total_records}，本页{len(current_page_tasks)}条")
        
        return {
            "success": True,
            "message": "返回模拟数据",
            "data": current_page_tasks,
            "total": total_records
        }
    
    def _query_all_pages_and_filter(self, district, operator, target_page_index, target_page_size):
        """
        增量查询并筛选作业人员数据（优化版）
        只查询必要的页数，找到足够数据后提前终止
        
        Args:
            district: 行政区筛选条件
            operator: 作业人员筛选条件
            target_page_index: 目标页码
            target_page_size: 目标页面大小
        
        Returns:
            dict: 筛选后的分页结果
        """
        self.logger.debug(f"🔍 [优化版] 开始增量查询，筛选条件: district='{district}', operator='{operator}'")
        self.logger.debug(f"🔍 目标: 第{target_page_index}页，每页{target_page_size}条")
        
        filtered_tasks = []
        current_page = 1
        page_size = 100  # API限制最大100条
        
        # 计算需要的最少匹配数量（目标页的结束位置）
        min_required = target_page_index * target_page_size
        self.logger.debug(f"🔍 需要至少 {min_required} 条匹配数据才能显示第{target_page_index}页")
        
        # 准备基础请求参数
        xzqdm = "430104" if district == "岳麓区" else "430103"
        if district and district not in ["天心区", "岳麓区"]:
            xzqdm = "430104"
        
        base_payload = {
            "ywlx": "ndbg2025by",
            "xzqdm": xzqdm,
            "level": 1,
            "userxzqdm": "430000",
            "pageSize": page_size,
            "conditions": [
                {
                    "bsm": 0,
                    "xzqdm": None,
                    "tbbsm": None,
                    "wzzl": None,
                    "xmmc": None,
                    "xmyt": None,
                    "stq": None,
                    "tdqdfs": None,
                    "conditiontype": 1,
                    "fieldname": "sjdrly",
                    "isexportexcelheader": False,
                    "label": None,
                    "talias": None,
                    "totalcondition": "1",
                    "type": "child",
                    "useorquery": False,
                    "values": ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11"]
                }
            ],
            "isUseCacheCount": True,
            "loginsystem": "ndbg2025by",
            "optype": "2",
            "order": "",
            "querydatatype": 1,
            "taskid": 656,
            "unitname": "杭州今奥信息科技股份有限公司",
            "userxzqdm": "430000"
        }
        
        while True:
            try:
                self.logger.debug(f"🔍 正在查询第 {current_page} 页，每页 {page_size} 条")
                
                # 设置当前页码
                payload = base_payload.copy()
                payload["pageIndex"] = current_page
                
                # 发送请求
                api_url = f"{self.api_base_url}/vlist"
                response = requests.post(
                    api_url,
                    headers=self.headers,
                    json=payload,
                    verify=False,
                    timeout=30
                )
                
                if response.status_code != 200:
                    self.logger.error(f"第 {current_page} 页请求失败，状态码: {response.status_code}")
                    break
                
                response_data = response.json()
                
                # 检查是否有错误
                if response_data.get("error"):
                    self.logger.error(f"第 {current_page} 页API返回错误: {response_data.get('error')}")
                    break
                
                # 检查数据
                if not response_data.get("data") or not response_data["data"].get("records"):
                    self.logger.info(f"第 {current_page} 页无数据，查询结束")
                    break
                
                # 解析当前页数据并立即筛选
                records = response_data["data"]["records"]
                page_matched = 0
                
                for idx, item in enumerate(records):
                    spot_code = item.get("jcbh", "")
                    operators = item.get("ffzt", "")
                    tbbsm = item.get("tbbsm", "")
                    item_xzqdm = item.get("xzqdm", "")
                    
                    # 立即进行作业人员筛选
                    if operators and operator.lower() in operators.lower():
                        task = {
                            "id": item.get("bsm", ""),
                            "spot_code": spot_code,
                            "district": item.get("xmc", "") or district,
                            "operators": operators,
                            "createTime": item.get("cjsj", ""),
                            "status": "pending",
                            "description": item.get("xmmc", "") or "",
                            "tbbsm": tbbsm,
                            "xzqdm": item_xzqdm
                        }
                        filtered_tasks.append(task)
                        page_matched += 1
                
                self.logger.debug(f"🔍 第 {current_page} 页: 获取 {len(records)} 条，匹配 {page_matched} 条，累计匹配 {len(filtered_tasks)} 条")
                
                # ⚡ 优化：如果已经找到足够的数据，提前终止
                if len(filtered_tasks) >= min_required:
                    self.logger.debug(f"✅ 已找到足够数据 ({len(filtered_tasks)} >= {min_required})，提前终止查询")
                    break
                
                # 如果当前页数据不足page_size，说明已经是最后一页
                if len(records) < page_size:
                    self.logger.debug(f"📄 第 {current_page} 页数据不足 {page_size} 条，已是最后一页")
                    break
                
                current_page += 1
                
                # 防止无限循环，最多查询10页（优化后减少最大页数）
                if current_page > 10:
                    self.logger.warning("⚠️ 已查询10页，停止查询防止无限循环")
                    break
                    
            except Exception as e:
                self.logger.error(f"查询第 {current_page} 页时出错: {str(e)}")
                break
        
        self.logger.debug(f"🔍 查询完成，共匹配 {len(filtered_tasks)} 条数据")
        
        if not filtered_tasks:
            return {
                "success": True,
                "message": f"没有找到包含作业人员 '{operator}' 的记录",
                "data": [],
                "total": 0
            }
        
        # 对筛选结果进行分页
        total_filtered = len(filtered_tasks)
        start_index = (target_page_index - 1) * target_page_size
        end_index = start_index + target_page_size
        paged_tasks = filtered_tasks[start_index:end_index]
        
        # 重新计算序号
        for idx, task in enumerate(paged_tasks, start=start_index + 1):
            task["index"] = idx
        
        self.logger.debug(f"🔍 分页结果: 第{target_page_index}页，显示 {len(paged_tasks)} 条，总计 {total_filtered} 条")
        
        return {
            "success": True,
            "data": paged_tasks,
            "total": total_filtered,
            "current_page": target_page_index,
            "page_size": target_page_size,
            "total_pages": (total_filtered + target_page_size - 1) // target_page_size
        }