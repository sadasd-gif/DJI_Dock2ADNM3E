/**
 * ODM处理模块
 * 用于处理图片上传和ODM拼接任务
 */

// ODM处理服务
const odmProcessingService = {
    // 后端API基础URL
    apiBaseUrl: 'http://localhost:8080',
    
    // 上传图片并创建ODM任务
    uploadImages: async function(taskName, files) {
        try {
            console.log(`开始上传图片，任务名称: ${taskName}, 文件数量: ${files.length}`);
            
            // 创建FormData对象
            const formData = new FormData();
            formData.append('taskName', taskName);
            
            // 添加所有文件
            for (let i = 0; i < files.length; i++) {
                formData.append('files', files[i]);
            }
            
            // 发送请求
            const response = await fetch(`${this.apiBaseUrl}/api/odm/upload`, {
                method: 'POST',
                body: formData,
                // 不需要设置Content-Type，fetch会自动设置为multipart/form-data
            });
            
            // 解析响应
            const result = await response.json();
            console.log('上传结果:', result);
            
            if (response.ok && result.code === 0) {
                return {
                    success: true,
                    data: result.data
                };
            } else {
                return {
                    success: false,
                    message: result.message || '上传失败'
                };
            }
        } catch (error) {
            console.error('上传图片出错:', error);
            return {
                success: false,
                message: `上传出错: ${error.message}`
            };
        }
    },
    
    // 获取任务状态
    getTaskStatus: async function(taskId) {
        try {
            console.log(`获取任务状态: ${taskId}`);
            
            const response = await fetch(`${this.apiBaseUrl}/api/odm/task/${taskId}`, {
                method: 'GET'
            });
            
            const result = await response.json();
            console.log('任务状态:', result);
            
            if (response.ok && result.code === 0) {
                return {
                    success: true,
                    data: result.data
                };
            } else {
                return {
                    success: false,
                    message: result.message || '获取任务状态失败'
                };
            }
        } catch (error) {
            console.error('获取任务状态出错:', error);
            return {
                success: false,
                message: `获取任务状态出错: ${error.message}`
            };
        }
    },
    
    // 获取所有任务
    getAllTasks: async function() {
        try {
            console.log('获取所有任务');
            
            const response = await fetch(`${this.apiBaseUrl}/api/odm/tasks`, {
                method: 'GET'
            });
            
            const result = await response.json();
            console.log('所有任务:', result);
            
            if (response.ok && result.code === 0) {
                return {
                    success: true,
                    data: result.data.tasks
                };
            } else {
                return {
                    success: false,
                    message: result.message || '获取任务列表失败'
                };
            }
        } catch (error) {
            console.error('获取任务列表出错:', error);
            return {
                success: false,
                message: `获取任务列表出错: ${error.message}`
            };
        }
    }
};

// ODM处理UI控制器
const odmProcessingUI = {
    // 初始化
    init: function() {
        console.log('初始化ODM处理UI');
        this.bindEvents();
    },
    
    // 绑定事件
    bindEvents: function() {
        // 打开ODM拼接模态框
        document.getElementById('openOdmModal').addEventListener('click', this.openOdmModal.bind(this));
        
        // 选择图片文件
        document.getElementById('selectImagesBtn').addEventListener('click', function() {
            document.getElementById('imageFiles').click();
        });
        
        // 选择图片文件夹
        document.getElementById('selectFolderBtn').addEventListener('click', function() {
            document.getElementById('imageFolder').click();
        });
        
        // 文件选择改变事件
        document.getElementById('imageFiles').addEventListener('change', this.handleFileSelect.bind(this));
        document.getElementById('imageFolder').addEventListener('change', this.handleFolderSelect.bind(this));
        
        // 上传并处理按钮
        document.getElementById('startProcessingBtn').addEventListener('click', this.startProcessing.bind(this));
        
        // 关闭模态框按钮
        document.getElementById('closeOdmModalBtn').addEventListener('click', this.closeOdmModal.bind(this));
    },
    
    // 打开ODM拼接模态框
    openOdmModal: function() {
        console.log('打开ODM拼接模态框');
        document.getElementById('odmModal').style.display = 'block';
        
        // 重置表单
        document.getElementById('odmForm').reset();
        document.getElementById('previewArea').innerHTML = '';
        document.getElementById('fileCount').textContent = '0';
        
        // 设置默认任务名称
        const now = new Date();
        const defaultTaskName = `ODM拼接任务_${now.getFullYear()}${(now.getMonth() + 1).toString().padStart(2, '0')}${now.getDate().toString().padStart(2, '0')}${now.getHours().toString().padStart(2, '0')}${now.getMinutes().toString().padStart(2, '0')}`;
        document.getElementById('taskName').value = defaultTaskName;
    },
    
    // 关闭ODM拼接模态框
    closeOdmModal: function() {
        console.log('关闭ODM拼接模态框');
        document.getElementById('odmModal').style.display = 'none';
    },
    
    // 处理文件选择
    handleFileSelect: function(event) {
        const files = event.target.files;
        this.processSelectedFiles(files);
    },
    
    // 处理文件夹选择
    handleFolderSelect: function(event) {
        const files = event.target.files;
        this.processSelectedFiles(files);
    },
    
    // 处理选择的文件
    processSelectedFiles: function(files) {
        console.log(`处理选择的文件，数量: ${files.length}`);
        
        // 过滤图片文件
        const imageFiles = Array.from(files).filter(file => {
            const ext = file.name.split('.').pop().toLowerCase();
            return ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'tif', 'tiff'].includes(ext);
        });
        
        if (imageFiles.length === 0) {
            this.showMessage('请选择图片文件', 'error');
            return;
        }
        
        console.log(`过滤后的图片文件数量: ${imageFiles.length}`);
        
        // 更新文件计数
        document.getElementById('fileCount').textContent = imageFiles.length.toString();
        
        // 清空预览区域
        const previewArea = document.getElementById('previewArea');
        previewArea.innerHTML = '';
        
        // 显示预览（最多显示20个）
        const maxPreview = Math.min(imageFiles.length, 20);
        for (let i = 0; i < maxPreview; i++) {
            const file = imageFiles[i];
            
            // 创建预览容器
            const previewItem = document.createElement('div');
            previewItem.className = 'preview-item';
            previewItem.dataset.filename = file.name;
            
            // 创建预览图
            const img = document.createElement('img');
            img.className = 'preview-image';
            img.title = file.name;
            
            // 读取文件并设置预览图
            const reader = new FileReader();
            reader.onload = function(e) {
                img.src = e.target.result;
            };
            reader.readAsDataURL(file);
            
            // 创建文件名
            const filename = document.createElement('div');
            filename.className = 'preview-filename';
            filename.textContent = this.truncateFilename(file.name, 15);
            filename.title = file.name;
            
            // 创建删除按钮
            const deleteBtn = document.createElement('button');
            deleteBtn.className = 'preview-delete-btn';
            deleteBtn.textContent = '×';
            deleteBtn.addEventListener('click', function() {
                // 从DOM中移除预览项
                previewItem.remove();
                
                // 更新文件计数
                const currentCount = parseInt(document.getElementById('fileCount').textContent);
                document.getElementById('fileCount').textContent = (currentCount - 1).toString();
            });
            
            // 添加到预览项
            previewItem.appendChild(img);
            previewItem.appendChild(filename);
            previewItem.appendChild(deleteBtn);
            
            // 添加到预览区域
            previewArea.appendChild(previewItem);
        }
        
        // 如果有更多文件，显示提示
        if (imageFiles.length > maxPreview) {
            const moreInfo = document.createElement('div');
            moreInfo.className = 'more-files-info';
            moreInfo.textContent = `...还有 ${imageFiles.length - maxPreview} 个文件未显示`;
            previewArea.appendChild(moreInfo);
        }
        
        // 保存文件到全局变量，用于上传
        window.selectedImageFiles = imageFiles;
    },
    
    // 截断文件名
    truncateFilename: function(filename, maxLength) {
        if (filename.length <= maxLength) {
            return filename;
        }
        
        const ext = filename.split('.').pop();
        const nameWithoutExt = filename.substring(0, filename.length - ext.length - 1);
        
        // 保留文件扩展名，截断中间部分
        return nameWithoutExt.substring(0, maxLength - ext.length - 3) + '...' + ext;
    },
    
    // 开始处理
    startProcessing: async function() {
        console.log('开始处理');
        
        // 获取任务名称
        const taskName = document.getElementById('taskName').value || 'ODM拼接任务';
        
        // 检查是否选择了文件
        if (!window.selectedImageFiles || window.selectedImageFiles.length === 0) {
            this.showMessage('请先选择图片文件', 'error');
            return;
        }
        
        // 显示加载动画
        this.showLoading(true);
        
        // 上传文件
        const result = await odmProcessingService.uploadImages(taskName, window.selectedImageFiles);
        
        // 隐藏加载动画
        this.showLoading(false);
        
        if (result.success) {
            // 上传成功，关闭模态框
            this.closeOdmModal();
            
            // 显示成功消息
            this.showMessage(`任务创建成功，正在处理 ${result.data.file_count} 个文件`, 'success');
            
            // 开始轮询任务状态
            const taskId = result.data.task_id;
            this.pollTaskStatus(taskId);
        } else {
            // 上传失败，显示错误消息
            this.showMessage(result.message, 'error');
        }
    },
    
    // 轮询任务状态
    pollTaskStatus: async function(taskId) {
        console.log(`开始轮询任务状态: ${taskId}`);
        
        // 创建任务状态卡片
        this.createTaskStatusCard(taskId);
        
        // 轮询间隔（毫秒）
        const pollInterval = 5000;
        
        // 轮询函数
        const poll = async () => {
            const result = await odmProcessingService.getTaskStatus(taskId);
            
            if (result.success) {
                const taskData = result.data;
                
                // 更新任务状态卡片
                this.updateTaskStatusCard(taskId, taskData);
                
                // 如果任务完成或失败，停止轮询
                if (taskData.status === 'completed' || taskData.status === 'failed') {
                    console.log(`任务 ${taskId} ${taskData.status === 'completed' ? '完成' : '失败'}`);
                    return;
                }
                
                // 继续轮询
                setTimeout(poll, pollInterval);
            } else {
                console.error(`获取任务状态失败: ${result.message}`);
                // 尝试继续轮询
                setTimeout(poll, pollInterval);
            }
        };
        
        // 开始轮询
        setTimeout(poll, pollInterval);
    },
    
    // 创建任务状态卡片
    createTaskStatusCard: function(taskId) {
        console.log(`创建任务状态卡片: ${taskId}`);
        
        // 检查任务状态容器是否存在
        let taskStatusContainer = document.getElementById('taskStatusContainer');
        if (!taskStatusContainer) {
            // 创建任务状态容器
            taskStatusContainer = document.createElement('div');
            taskStatusContainer.id = 'taskStatusContainer';
            taskStatusContainer.className = 'task-status-container';
            document.body.appendChild(taskStatusContainer);
        }
        
        // 创建任务状态卡片
        const taskCard = document.createElement('div');
        taskCard.id = `task-${taskId}`;
        taskCard.className = 'task-status-card';
        
        // 任务标题
        const taskTitle = document.createElement('div');
        taskTitle.className = 'task-title';
        taskTitle.textContent = '正在加载...';
        
        // 任务进度
        const taskProgress = document.createElement('div');
        taskProgress.className = 'task-progress';
        
        const progressBar = document.createElement('div');
        progressBar.className = 'progress-bar';
        
        const progressValue = document.createElement('div');
        progressValue.className = 'progress-value';
        progressValue.style.width = '0%';
        
        progressBar.appendChild(progressValue);
        taskProgress.appendChild(progressBar);
        
        // 任务状态消息
        const taskMessage = document.createElement('div');
        taskMessage.className = 'task-message';
        taskMessage.textContent = '初始化中...';
        
        // 任务结果（初始隐藏）
        const taskResult = document.createElement('div');
        taskResult.className = 'task-result';
        taskResult.style.display = 'none';
        
        // 组装卡片
        taskCard.appendChild(taskTitle);
        taskCard.appendChild(taskProgress);
        taskCard.appendChild(taskMessage);
        taskCard.appendChild(taskResult);
        
        // 添加到容器
        taskStatusContainer.appendChild(taskCard);
    },
    
    // 更新任务状态卡片
    updateTaskStatusCard: function(taskId, taskData) {
        console.log(`更新任务状态卡片: ${taskId}, 状态: ${taskData.status}, 进度: ${taskData.progress}%`);
        
        const taskCard = document.getElementById(`task-${taskId}`);
        if (!taskCard) {
            console.error(`任务卡片不存在: ${taskId}`);
            return;
        }
        
        // 更新标题
        const taskTitle = taskCard.querySelector('.task-title');
        taskTitle.textContent = taskData.name || `任务 ${taskId}`;
        
        // 更新进度
        const progressValue = taskCard.querySelector('.progress-value');
        progressValue.style.width = `${taskData.progress}%`;
        
        // 更新状态消息
        const taskMessage = taskCard.querySelector('.task-message');
        taskMessage.textContent = taskData.message || '处理中...';
        
        // 更新结果（如果任务完成）
        if (taskData.status === 'completed' && taskData.result_path) {
            const taskResult = taskCard.querySelector('.task-result');
            taskResult.style.display = 'block';
            taskResult.innerHTML = '';
            
            // 创建结果图片预览
            const resultImage = document.createElement('img');
            resultImage.className = 'result-image';
            resultImage.src = `http://localhost:8080${taskData.result_path}`;
            resultImage.alt = '处理结果';
            
            // 创建下载链接
            const downloadLink = document.createElement('a');
            downloadLink.className = 'download-link';
            downloadLink.href = `http://localhost:8080/api/odm/download/${taskId}`;
            downloadLink.download = 'odm_result.tif';
            downloadLink.textContent = '下载结果';
            
            taskResult.appendChild(resultImage);
            taskResult.appendChild(downloadLink);
            
            // 更新卡片样式
            taskCard.classList.add('completed');
        } else if (taskData.status === 'failed') {
            // 任务失败
            taskCard.classList.add('failed');
        }
    },
    
    // 显示消息
    showMessage: function(message, type = 'info') {
        console.log(`显示消息: ${message}, 类型: ${type}`);
        
        // 创建消息元素
        const messageElement = document.createElement('div');
        messageElement.className = `message ${type}`;
        messageElement.textContent = message;
        
        // 添加到页面
        document.body.appendChild(messageElement);
        
        // 3秒后自动移除
        setTimeout(() => {
            messageElement.classList.add('fade-out');
            setTimeout(() => {
                messageElement.remove();
            }, 500);
        }, 3000);
    },
    
    // 显示/隐藏加载动画
    showLoading: function(show) {
        console.log(`${show ? '显示' : '隐藏'}加载动画`);
        
        let loadingElement = document.getElementById('loadingOverlay');
        
        if (show) {
            if (!loadingElement) {
                loadingElement = document.createElement('div');
                loadingElement.id = 'loadingOverlay';
                loadingElement.className = 'loading-overlay';
                
                const spinner = document.createElement('div');
                spinner.className = 'spinner';
                
                const loadingText = document.createElement('div');
                loadingText.className = 'loading-text';
                loadingText.textContent = '处理中，请稍候...';
                
                loadingElement.appendChild(spinner);
                loadingElement.appendChild(loadingText);
                
                document.body.appendChild(loadingElement);
            }
            loadingElement.style.display = 'flex';
        } else if (loadingElement) {
            loadingElement.style.display = 'none';
        }
    }
};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    odmProcessingUI.init();
}); 