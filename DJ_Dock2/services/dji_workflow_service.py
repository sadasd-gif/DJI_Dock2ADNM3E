import logging
import os
import time
import re
from services.dji_api_service import DJIApiService
from services.get_project_list_service import GetProjectListService
from services.add_user_to_project_service import AddUserToProjectService
from services.get_project_devices_service import GetProjectDevicesService
from services.get_storage_credentials_service import GetStorageCredentialsService
from services.wayline_file_upload_service import WaylineFileUploadService
from services.wayline_finish_upload_notify_service import WaylineFinishUploadNotifyService


class DJIWorkflowService:
    """
    大疆工作流服务，按顺序执行各个步骤
    """
    
    def __init__(self, config):
        self.config = config
        self.logger = logging.getLogger('DJIWorkflowService')
        
        # 初始化各个服务
        self.dji_api_service = DJIApiService(config)
        self.get_project_list_service = GetProjectListService(config)
        self.add_user_to_project_service = AddUserToProjectService(config)
        self.get_project_devices_service = GetProjectDevicesService(config)
        self.get_storage_credentials_service = GetStorageCredentialsService(config)
        self.wayline_file_upload_service = WaylineFileUploadService(config)
        self.wayline_finish_upload_notify_service = WaylineFinishUploadNotifyService(config)
        
    async def execute_workflow(self, user_token, file_path, route_name=None):
        """
        执行完整的大疆工作流
        
        正确的流程顺序:
        1. 初始化系统状态查询
        2. 获取项目列表
        3. 添加用户到项目
        4. 获取项目设备信息（可选）
        5. 获取项目的存储上传凭证
        6. 使用阿里云SDK将航线文件上传到司空2储存桶，获取object_key
        7. 调用航线上传完成通知接口，通知司空2航线文件已上传完成
        
        Args:
            user_token: 用户Token
            file_path: 航线文件路径
            route_name: 用户提供的航线名称（可选，如果未提供则从文件名中提取）
            
        Returns:
            dict: 工作流执行结果
        """
        try:
            self.logger.info("开始执行大疆工作流")
            
            # 步骤1: 初始化系统状态查询
            self.logger.info("步骤1: 初始化系统状态查询")
            await self.dji_api_service.get_system_status()
            
            # 步骤2: 获取项目列表
            self.logger.info("步骤2: 获取项目列表")
            project_list_result = await self.get_project_list_service.get_project_list(user_token)
            
            # 使用默认项目UUID和组织UUID
            project_uuid = self.config.PROJECT_UUID
            org_uuid = self.config.ORG_UUID
            
            # 查找名为"dida"的项目
            if project_list_result.get("success"):
                project_list = project_list_result.get("data", {}).get("data", {}).get("list", [])
                
                # 打印所有项目信息用于调试
                self.logger.info(f"获取到 {len(project_list)} 个项目:")
                for project in project_list:
                    self.logger.info(f"项目名称: {project.get('name')}, UUID: {project.get('uuid')}, 组织UUID: {project.get('org_uuid')}")
                    if project.get('name') == 'dida':
                        project_uuid = project.get('uuid')
                        org_uuid = project.get('org_uuid')
                        self.logger.info(f"找到dida项目, UUID: {project_uuid}")
                
                if project_uuid:
                    self.logger.info(f"将使用dida项目UUID: {project_uuid}")
                else:
                    # 如果找不到dida项目，使用第一个项目
                    project_uuids = project_list_result.get("project_uuids", [])
                    if project_uuids:
                        project_uuid = project_uuids[0]
                        org_uuid = project_uuids[0]
                        self.logger.info(f"未找到dida项目，使用第一个项目UUID: {project_uuid}")
                    else:
                        self.logger.warning("API返回的项目UUID列表为空，将使用配置的默认值")
            
            self.logger.info(f"最终使用项目UUID: {project_uuid}")
            self.logger.info(f"最终使用组织UUID: {org_uuid}")
            
            # 步骤3: 添加用户到项目
            self.logger.info("步骤3: 添加用户到项目")
            await self.add_user_to_project_service.add_user_to_project(project_uuid, user_token)
            
            # 步骤4: 获取项目设备信息（可选）
            self.logger.info("步骤4: 获取项目设备信息")
            await self.get_project_devices_service.get_project_devices(project_uuid, user_token)
            
            # 步骤5: 获取项目的存储上传凭证
            self.logger.info("步骤5: 获取项目的存储上传凭证")
            
            # 使用正确的API路径
            sts_result = await self.get_storage_credentials_service.get_storage_credentials(project_uuid, user_token)
            
            if not sts_result.get("success"):
                self.logger.error(f"获取存储凭证失败: {sts_result.get('message')}")
                return {
                    "success": False,
                    "message": f"获取存储凭证失败: {sts_result.get('message')}"
                }
            
            sts = sts_result["data"]["data"]
            
            self.logger.info(f"获取存储凭证成功: project_uuid={project_uuid}, org_uuid={org_uuid}")
            
            # 步骤6: 上传航线文件（严格用STS接口返回的字段）
            self.logger.info("步骤6: 上传航线文件")
            
            # 检查文件是否存在
            if not os.path.isfile(file_path):
                error_message = f"文件不存在: {file_path}"
                self.logger.error(error_message)
                return {
                    "success": False,
                    "error_code": 404,
                    "message": error_message
                }
            
            # 获取object_key_prefix
            object_key_prefix = sts.get("object_key_prefix", "")
            self.logger.info(f"从STS获取的object_key_prefix: {object_key_prefix}")
            
            # 获取文件名
            file_name = os.path.basename(file_path)
            self.logger.info(f"航线文件名: {file_name}")
            
            # 直接构建object_key，不依赖上传服务返回的值
            object_key = f"{object_key_prefix}/{file_name}" if object_key_prefix else file_name
            self.logger.info(f"直接构建的object_key: {object_key}")
                
            # 使用STS凭证上传文件
            upload_result = self.wayline_file_upload_service.upload_wayline_file_with_sts(file_path, sts)
            
            if not upload_result:
                error_message = "航线文件上传失败"
                self.logger.error(error_message)
                return {
                    "success": False,
                    "error_code": 500,
                    "message": error_message
                }
                
            self.logger.info(f"航线文件上传成功，上传服务返回的object_key: {upload_result}")
            
            # 步骤7: 通知航线上传完成
            self.logger.info("步骤7: 通知航线上传完成")
            self.logger.info(f"通知航线上传完成参数: project_uuid={project_uuid}, object_key={upload_result}")
            
            # 优先使用用户提供的航线名称，如果未提供则从文件名中提取
            if route_name:
                wayline_name = route_name
                self.logger.info(f"使用用户提供的航线名称: {wayline_name}")
            else:
                wayline_name = os.path.splitext(os.path.basename(file_path))[0]
                self.logger.info(f"使用从文件名提取的航线名称: {wayline_name}")
            
            # 使用上传服务返回的object_key
            self.logger.info(f"传递给通知服务的object_key: {upload_result}")
            
            # 使用requests库版本的通知方法
            notify_result = self.dji_api_service.notify_wayline_upload_finished_requests(
                project_uuid=project_uuid,
                user_token=user_token,
                wayline_name=wayline_name,
                object_key=upload_result
            )
            
            if not notify_result.get("success"):
                error_message = f"航线上传完成通知失败: {notify_result.get('message')}"
                self.logger.warning(error_message)
                # 即使通知失败，也返回上传成功的结果
                
            self.logger.info("大疆工作流执行完成")
            return {
                "success": True,
                "message": "大疆工作流执行完成",
                "object_key": upload_result,
                "notify_result": notify_result
            }
            
        except Exception as e:
            error_message = f"执行大疆工作流失败: {str(e)}"
            self.logger.error(error_message, exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": error_message
            }
            
    def execute_workflow_sync(self, user_token, file_path, route_name=None):
        """
        执行完整的大疆工作流（同步版本）
        
        正确的流程顺序:
        1. 初始化系统状态查询
        2. 获取项目列表
        3. 添加用户到项目
        4. 获取项目设备信息（可选）
        5. 获取项目的存储上传凭证
        6. 使用阿里云SDK将航线文件上传到司空2储存桶，获取object_key
        7. 调用航线上传完成通知接口，通知司空2航线文件已上传完成
        
        Args:
            user_token: 用户Token
            file_path: 航线文件路径
            route_name: 用户提供的航线名称（可选，如果未提供则从文件名中提取）
            
        Returns:
            dict: 工作流执行结果
        """
        try:
            self.logger.info("开始执行大疆工作流")
            
            # 步骤1: 初始化系统状态查询
            self.logger.info("步骤1: 初始化系统状态查询")
            self.dji_api_service.get_system_status_sync()
            
            # 步骤2: 获取项目列表
            self.logger.info("步骤2: 获取项目列表")
            project_list_result = self.get_project_list_service.get_project_list_sync(user_token)
            
            # 使用默认项目UUID和组织UUID
            project_uuid = self.config.PROJECT_UUID
            org_uuid = self.config.ORG_UUID
            
            # 查找名为"dida"的项目
            if project_list_result.get("success"):
                project_list = project_list_result.get("data", {}).get("data", {}).get("list", [])
                
                # 打印所有项目信息用于调试
                self.logger.info(f"获取到 {len(project_list)} 个项目:")
                for project in project_list:
                    self.logger.info(f"项目名称: {project.get('name')}, UUID: {project.get('uuid')}, 组织UUID: {project.get('org_uuid')}")
                    if project.get('name') == 'dida':
                        project_uuid = project.get('uuid')
                        org_uuid = project.get('org_uuid')
                        self.logger.info(f"找到dida项目, UUID: {project_uuid}")
                
                if project_uuid:
                    self.logger.info(f"将使用dida项目UUID: {project_uuid}")
                else:
                    # 如果找不到dida项目，使用第一个项目
                    project_uuids = project_list_result.get("project_uuids", [])
                    if project_uuids:
                        project_uuid = project_uuids[0]
                        org_uuid = project_uuids[0]
                        self.logger.info(f"未找到dida项目，使用第一个项目UUID: {project_uuid}")
                    else:
                        self.logger.warning("API返回的项目UUID列表为空，将使用配置的默认值")
            
            self.logger.info(f"最终使用项目UUID: {project_uuid}")
            self.logger.info(f"最终使用组织UUID: {org_uuid}")
            
            # 步骤3: 添加用户到项目
            self.logger.info("步骤3: 添加用户到项目")
            self.add_user_to_project_service.add_user_to_project_sync(project_uuid, user_token)
            
            # 步骤4: 获取项目设备信息（可选）
            self.logger.info("步骤4: 获取项目设备信息")
            self.get_project_devices_service.get_project_devices_sync(project_uuid, user_token)
            
            # 步骤5: 获取项目的存储上传凭证
            self.logger.info("步骤5: 获取项目的存储上传凭证")
            
            # 使用正确的API路径
            sts_result = self.get_storage_credentials_service.get_storage_credentials_sync(project_uuid, user_token)
            
            if not sts_result.get("success"):
                self.logger.error(f"获取存储凭证失败: {sts_result.get('message')}")
                return {
                    "success": False,
                    "error_code": 500,
                    "message": f"获取存储凭证失败: {sts_result.get('message')}"
                }
            
            sts = sts_result["data"]["data"]
            
            self.logger.info(f"获取存储凭证成功: project_uuid={project_uuid}, org_uuid={org_uuid}")
            
            # 步骤6: 上传航线文件（严格用STS接口返回的字段）
            self.logger.info("步骤6: 上传航线文件")
            
            # 检查文件是否存在
            if not os.path.isfile(file_path):
                error_message = f"文件不存在: {file_path}"
                self.logger.error(error_message)
                return {
                    "success": False,
                    "error_code": 404,
                    "message": error_message
                }
            
            # 获取object_key_prefix
            object_key_prefix = sts.get("object_key_prefix", "")
            self.logger.info(f"从STS获取的object_key_prefix: {object_key_prefix}")
            
            # 获取文件名
            file_name = os.path.basename(file_path)
            self.logger.info(f"航线文件名: {file_name}")
            
            # 直接构建object_key，不依赖上传服务返回的值
            object_key = f"{object_key_prefix}/{file_name}" if object_key_prefix else file_name
            self.logger.info(f"直接构建的object_key: {object_key}")
                
            # 使用STS凭证上传文件
            upload_result = self.wayline_file_upload_service.upload_wayline_file_with_sts(file_path, sts)
            
            if not upload_result:
                error_message = "航线文件上传失败"
                self.logger.error(error_message)
                return {
                    "success": False,
                    "error_code": 500,
                    "message": error_message
                }
                
            self.logger.info(f"航线文件上传成功，上传服务返回的object_key: {upload_result}")
            
            # 步骤7: 通知航线上传完成
            self.logger.info("步骤7: 通知航线上传完成")
            self.logger.info(f"通知航线上传完成参数: project_uuid={project_uuid}, object_key={upload_result}")
            
            # 优先使用用户提供的航线名称，如果未提供则从文件名中提取
            if route_name:
                wayline_name = route_name
                self.logger.info(f"使用用户提供的航线名称: {wayline_name}")
            else:
                wayline_name = os.path.splitext(os.path.basename(file_path))[0]
                self.logger.info(f"使用从文件名提取的航线名称: {wayline_name}")
            
            # 使用上传服务返回的object_key
            self.logger.info(f"传递给通知服务的object_key: {upload_result}")
            
            # 使用requests库版本的通知方法
            notify_result = self.dji_api_service.notify_wayline_upload_finished_requests(
                project_uuid=project_uuid,
                user_token=user_token,
                wayline_name=wayline_name,
                object_key=upload_result
            )
            
            if not notify_result.get("success"):
                error_message = f"航线上传完成通知失败: {notify_result.get('message')}"
                self.logger.warning(error_message)
                # 即使通知失败，也返回上传成功的结果
                
            self.logger.info("大疆工作流执行完成")
            return {
                "success": True,
                "message": "大疆工作流执行完成",
                "object_key": upload_result,
                "notify_result": notify_result
            }
            
        except Exception as e:
            error_message = f"执行大疆工作流失败: {str(e)}"
            self.logger.error(error_message, exc_info=True)
            return {
                "success": False,
                "error_code": 500,
                "message": error_message
            }

    def upload_kmz_workflow(self, kmz_file_path, wayline_name=None):
        """
        上传KMZ文件到司空2平台的简化工作流
        专为图斑航线规划功能设计，用于批量上传KMZ文件
        
        Args:
            kmz_file_path: KMZ文件路径
            wayline_name: 航线名称（可选，如果未提供则从文件名中提取）
            
        Returns:
            dict: 上传结果
        """
        try:
            self.logger.info("开始执行大疆工作流")
            
            # 使用配置中的用户Token
            user_token = self.config.USER_TOKEN
            
            # 步骤1: 初始化系统状态查询
            self.logger.info("步骤1: 初始化系统状态查询")
            self.dji_api_service.get_system_status_sync()
            
            # 步骤2: 获取项目列表
            self.logger.info("步骤2: 获取项目列表")
            project_list_result = self.get_project_list_service.get_project_list_sync(user_token)
            
            # 使用默认项目UUID和组织UUID
            project_uuid = self.config.PROJECT_UUID
            org_uuid = self.config.ORG_UUID
            
            # 查找名为"dida"的项目
            if project_list_result.get("success"):
                project_list = project_list_result.get("data", {}).get("data", {}).get("list", [])
                
                # 打印所有项目信息用于调试
                self.logger.info(f"获取到 {len(project_list)} 个项目:")
                for project in project_list:
                    self.logger.info(f"项目名称: {project.get('name')}, UUID: {project.get('uuid')}, 组织UUID: {project.get('org_uuid')}")
                    if project.get('name') == 'dida':
                        project_uuid = project.get('uuid')
                        org_uuid = project.get('org_uuid')
                        self.logger.info(f"找到dida项目, UUID: {project_uuid}")
                
                if project_uuid:
                    self.logger.info(f"将使用dida项目UUID: {project_uuid}")
                else:
                    # 如果找不到dida项目，使用第一个项目
                    project_uuids = [p.get('uuid') for p in project_list if p.get('uuid')]
                    if project_uuids:
                        project_uuid = project_uuids[0]
                        org_uuid = project_list[0].get('org_uuid')
                        self.logger.info(f"未找到dida项目，使用第一个项目UUID: {project_uuid}")
                    else:
                        self.logger.warning("API返回的项目UUID列表为空，将使用配置的默认值")
            else:
                self.logger.warning(f"获取项目列表失败: {project_list_result.get('message', '未知错误')}")
            
            self.logger.info(f"最终使用项目UUID: {project_uuid}")
            self.logger.info(f"最终使用组织UUID: {org_uuid}")
            
            # 步骤3: 添加用户到项目
            self.logger.info("步骤3: 添加用户到项目")
            self.add_user_to_project_service.add_user_to_project_sync(project_uuid, user_token)
            
            # 步骤4: 获取项目设备信息（可选）
            self.logger.info("步骤4: 获取项目设备信息")
            self.get_project_devices_service.get_project_devices_sync(project_uuid, user_token)
            
            # 步骤5: 获取项目的存储上传凭证
            self.logger.info("步骤5: 获取项目的存储上传凭证")
            
            # 使用正确的API路径
            sts_result = self.get_storage_credentials_service.get_storage_credentials_sync(project_uuid, user_token)
            
            if not sts_result.get("success"):
                self.logger.error(f"获取存储凭证失败: {sts_result.get('message')}")
                return {
                    "success": False,
                    "error": f"获取存储凭证失败: {sts_result.get('message')}"
                }
            
            sts = sts_result["data"]["data"]
            
            self.logger.info(f"获取存储凭证成功: project_uuid={project_uuid}, org_uuid={org_uuid}")
            
            # 步骤6: 上传航线文件（严格用STS接口返回的字段）
            self.logger.info("步骤6: 上传航线文件")
            
            # 检查文件是否存在
            if not os.path.isfile(kmz_file_path):
                error_message = f"文件不存在: {kmz_file_path}"
                self.logger.error(error_message)
                return {
                    "success": False,
                    "error": error_message
                }
            
            # 获取object_key_prefix
            object_key_prefix = sts.get("object_key_prefix", "")
            self.logger.info(f"从STS获取的object_key_prefix: {object_key_prefix}")
            
            # 获取文件名
            file_name = os.path.basename(kmz_file_path)
            self.logger.info(f"航线文件名: {file_name}")
            
            # 直接构建object_key，不依赖上传服务返回的值
            object_key = f"{object_key_prefix}/{file_name}" if object_key_prefix else file_name
            self.logger.info(f"直接构建的object_key: {object_key}")
                
            # 使用STS凭证上传文件
            upload_result = self.wayline_file_upload_service.upload_wayline_file_with_sts(kmz_file_path, sts)
            
            if not upload_result:
                error_message = "航线文件上传失败"
                self.logger.error(error_message)
                return {
                    "success": False,
                    "error": error_message
                }
                
            self.logger.info(f"航线文件上传成功，上传服务返回的object_key: {upload_result}")
            
            # 步骤7: 通知航线上传完成
            self.logger.info("步骤7: 通知航线上传完成")
            self.logger.info(f"通知航线上传完成参数: project_uuid={project_uuid}, object_key={upload_result}")
            
            # 优先使用用户提供的航线名称，如果未提供则从文件名中提取
            if wayline_name:
                final_wayline_name = wayline_name
                self.logger.info(f"使用用户提供的航线名称: {final_wayline_name}")
            else:
                # 从文件名中提取基本名称，不包含扩展名
                base_name = os.path.splitext(os.path.basename(kmz_file_path))[0]
                
                # 根据司空2平台要求处理航线名称
                # 司空2平台不允许航线名称包含以下字符：< > : " / | ? * . _ \
                special_chars = r'[<>:"/|?*._\\]'
                final_wayline_name = re.sub(special_chars, '', base_name)
                
                # 如果处理后的名称为空，使用时间戳作为名称
                if not final_wayline_name:
                    final_wayline_name = f"wayline{int(time.time())}"
                
                self.logger.info(f"使用从文件名提取并处理的航线名称: {final_wayline_name}")
            
            # 使用上传服务返回的object_key
            self.logger.info(f"传递给通知服务的object_key: {upload_result}")
            
            # 使用requests库版本的通知方法
            notify_result = self.dji_api_service.notify_wayline_upload_finished_requests(
                project_uuid=project_uuid,
                user_token=user_token,
                wayline_name=final_wayline_name,
                object_key=upload_result
            )
            
            if not notify_result.get("success"):
                error_message = f"航线上传完成通知失败: {notify_result.get('message')}"
                self.logger.warning(error_message)
                # 即使通知失败，也返回上传成功的结果
                
            self.logger.info("大疆工作流执行完成")
            self.logger.info(f"大疆工作流执行成功，object_key: {upload_result}")
            
            return {
                "success": True,
                "message": "大疆工作流执行完成",
                "object_key": upload_result,
                "notify_result": notify_result,
                "wayline_name": final_wayline_name,
                "project_uuid": project_uuid
            }
            
        except Exception as e:
            error_message = f"执行大疆工作流失败: {str(e)}"
            self.logger.error(error_message, exc_info=True)
            return {
                "success": False,
                "error": error_message
            } 