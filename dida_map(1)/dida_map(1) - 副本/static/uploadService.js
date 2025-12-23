/**
 * 成果数据上传服务
 * 复用任务查询功能，在每个任务条目添加上传按钮
 */

class UploadService {
    constructor() {
        this.apiBaseUrl = 'http://localhost:8080';
        this.currentTask = null;
        this.currentFile = null;
    }

    /**
     * 查询任务列表（复用TaskService的功能）
     * @param {Object} filters 筛选条件
     * @returns {Promise} 任务列表
     */
    async getTaskList(filters = {}) {
        try {
            console.log('查询上传任务列表，筛选条件:', filters);
            
            const response = await fetch(`${this.apiBaseUrl}/api/task/query`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(filters)
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            console.log('上传任务查询结果:', result);
            
            return result;
        } catch (error) {
            console.error('查询上传任务失败:', error);
            throw error;
        }
    }

    /**
     * 显示上传任务列表（完全仿照获取图版任务的格式）
     * @param {Array} tasks 任务列表
     * @param {string} containerId 容器ID
     */
    displayUploadTaskList(tasks, containerId) {
        const container = document.getElementById(containerId);
        if (!container) {
            console.error('未找到容器:', containerId);
            return;
        }

        if (!tasks || tasks.length === 0) {
            container.innerHTML = '<div class="info-message"><p>没有找到匹配的任务数据</p></div>';
            return;
        }

        let html = `
            <table class="route-table">
                <thead>
                    <tr>
                        <th>序号</th>
                        <th>图斑编码</th>
                        <th>行政区</th>
                        <th>作业人员</th>
                        <th>创建时间</th>
                        <th>状态</th>
                        <th>操作</th>
                    </tr>
                </thead>
                <tbody>
        `;

        tasks.forEach((task, index) => {
            // 仿照获取图版任务的字段映射
            html += `
                <tr>
                    <td>${index + 1}</td>
                    <td>${task.spot_code || task.tbbsm || '-'}</td>
                    <td>${task.district || task.xzqdm || '-'}</td>
                    <td>${task.operators || task.operator || '-'}</td>
                    <td>${task.createTime || task.create_time || '-'}</td>
                    <td>${this._getStatusText(task.status)}</td>
                    <td>
                        <button class="btn btn-primary upload-btn" 
                                data-task='${JSON.stringify(task)}'>
                            上传
                        </button>
                    </td>
                </tr>
            `;
        });

        html += `
                </tbody>
            </table>
        `;

        container.innerHTML = html;

        // 绑定上传按钮事件
        this.bindUploadButtons();
    }

    /**
     * 获取状态文本（仿照获取图版任务）
     * @param {string} status 状态代码
     * @returns {string} 状态文本
     */
    _getStatusText(status) {
        const statusMap = {
            'pending': '待处理',
            'processing': '处理中',
            'completed': '已完成',
            'failed': '失败',
            'uploaded': '已上传',
            'draft': '草稿'
        };
        return statusMap[status] || '未知';
    }

    /**
     * 获取状态样式类（仿照获取图版任务）
     * @param {string} status 状态代码
     * @returns {string} 状态样式类
     */
    _getStatusClass(status) {
        const statusClassMap = {
            'pending': 'status-pending',
            'processing': 'status-processing', 
            'completed': 'status-completed',
            'failed': 'status-failed',
            'uploaded': 'status-uploaded',
            'draft': 'status-draft'
        };
        return statusClassMap[status] || 'status-unknown';
    }

    /**
     * 绑定上传按钮事件
     */
    bindUploadButtons() {
        const uploadButtons = document.querySelectorAll('.upload-btn');
        uploadButtons.forEach(button => {
            button.addEventListener('click', (e) => {
                const taskData = JSON.parse(e.target.getAttribute('data-task'));
                this.openFileUploadModal(taskData);
            });
        });
    }

    /**
     * 打开文件上传模态框
     * @param {Object} task 任务数据
     */
    openFileUploadModal(task) {
        this.currentTask = task;
        
        // 隐藏上传任务列表模态框
        const uploadModal = document.getElementById('uploadModal');
        if (uploadModal) {
            uploadModal.style.display = 'none';
        }

        // 显示文件上传模态框
        const fileUploadModal = document.getElementById('fileUploadModal');
        if (fileUploadModal) {
            // 显示任务信息
            const taskInfo = document.getElementById('uploadTaskInfo');
            if (taskInfo) {
                taskInfo.innerHTML = `
                    <h4>任务信息</h4>
                    <p><strong>图斑标识码:</strong> ${task.tbbsm || '未知'}</p>
                    <p><strong>行政区代码:</strong> ${task.xzqdm || '未知'}</p>
                    <p><strong>作业人员:</strong> ${task.operator || '未知'}</p>
                `;
            }

            // 重置文件选择状态
            this.resetFileUpload();
            
            fileUploadModal.style.display = 'block';
        }
    }

    /**
     * 重置文件上传状态
     */
    resetFileUpload() {
        this.currentFile = null;
        
        const fileInput = document.getElementById('evidenceFileInput');
        const fileDropZone = document.getElementById('fileDropZone');
        const filePreview = document.getElementById('filePreview');
        const confirmBtn = document.getElementById('confirmUploadBtn');
        const uploadProgress = document.getElementById('uploadProgress');

        if (fileInput) fileInput.value = '';
        if (fileDropZone) fileDropZone.style.display = 'block';
        if (filePreview) filePreview.style.display = 'none';
        if (confirmBtn) confirmBtn.disabled = true;
        if (uploadProgress) uploadProgress.style.display = 'none';
    }

    /**
     * 处理文件选择
     * @param {File} file 选择的文件
     */
    handleFileSelect(file) {
        if (!file) return;

        // 验证文件类型
        if (!file.type.startsWith('image/')) {
            alert('请选择图片文件！');
            return;
        }

        // 验证文件大小（限制为10MB）
        const maxSize = 10 * 1024 * 1024;
        if (file.size > maxSize) {
            alert('文件大小不能超过10MB！');
            return;
        }

        this.currentFile = file;

        // 显示文件预览
        const fileDropZone = document.getElementById('fileDropZone');
        const filePreview = document.getElementById('filePreview');
        const previewImage = document.getElementById('previewImage');
        const fileName = document.getElementById('fileName');
        const fileSize = document.getElementById('fileSize');
        const confirmBtn = document.getElementById('confirmUploadBtn');

        if (fileDropZone) fileDropZone.style.display = 'none';
        if (filePreview) filePreview.style.display = 'block';
        if (confirmBtn) confirmBtn.disabled = false;

        // 设置预览图片
        if (previewImage) {
            const reader = new FileReader();
            reader.onload = (e) => {
                previewImage.src = e.target.result;
            };
            reader.readAsDataURL(file);
        }

        // 设置文件信息
        if (fileName) fileName.textContent = file.name;
        if (fileSize) fileSize.textContent = this.formatFileSize(file.size);
    }

    /**
     * 格式化文件大小
     * @param {number} bytes 字节数
     * @returns {string} 格式化后的文件大小
     */
    formatFileSize(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    }

    /**
     * 执行文件上传
     */
    async performUpload() {
        if (!this.currentFile || !this.currentTask) {
            alert('请选择文件和任务！');
            return;
        }

        try {
            // 显示上传进度
            const uploadProgress = document.getElementById('uploadProgress');
            const progressFill = document.getElementById('progressFill');
            const progressText = document.getElementById('progressText');
            const confirmBtn = document.getElementById('confirmUploadBtn');

            if (uploadProgress) uploadProgress.style.display = 'block';
            if (confirmBtn) confirmBtn.disabled = true;

            // 设置进度
            this.updateProgress(10, '正在上传文件到OSS...');

            // 上传文件到后端API
            const formData = new FormData();
            formData.append('file', this.currentFile);
            formData.append('task_data', JSON.stringify(this.currentTask));

            const response = await fetch(`${this.apiBaseUrl}/api/evidence/upload`, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            this.updateProgress(50, '文件上传完成，正在提交举证成果...');

            const result = await response.json();
            console.log('上传结果:', result);

            if (result.success) {
                this.updateProgress(100, '上传成功！');
                
                // 显示成功消息
                setTimeout(() => {
                    alert('举证成果上传成功！');
                    
                    // 关闭模态框
                    const fileUploadModal = document.getElementById('fileUploadModal');
                    if (fileUploadModal) {
                        fileUploadModal.style.display = 'none';
                    }

                    // 重新显示任务列表
                    const uploadModal = document.getElementById('uploadModal');
                    if (uploadModal) {
                        uploadModal.style.display = 'block';
                    }
                }, 1000);
            } else {
                throw new Error(result.message || '上传失败');
            }

        } catch (error) {
            console.error('上传失败:', error);
            this.updateProgress(0, '上传失败');
            
            const confirmBtn = document.getElementById('confirmUploadBtn');
            if (confirmBtn) confirmBtn.disabled = false;
            
            alert(`上传失败: ${error.message}`);
        }
    }

    /**
     * 更新上传进度
     * @param {number} percent 进度百分比
     * @param {string} text 进度文本
     */
    updateProgress(percent, text) {
        const progressFill = document.getElementById('progressFill');
        const progressText = document.getElementById('progressText');

        if (progressFill) {
            progressFill.style.width = `${percent}%`;
        }
        if (progressText) {
            progressText.textContent = text;
        }
    }
}

// 创建全局实例
window.uploadService = new UploadService();

// DOM加载完成后初始化事件监听器
document.addEventListener('DOMContentLoaded', function() {
    console.log('初始化上传服务事件监听器');

    // 查询上传任务按钮
    const queryUploadTaskBtn = document.getElementById('queryUploadTasksBtn');
    if (queryUploadTaskBtn) {
        queryUploadTaskBtn.addEventListener('click', async function() {
            console.log('点击查询上传任务按钮');
            
            const districtSelect = document.getElementById('uploadDistrictSelect');
            const operatorInput = document.getElementById('uploadOperatorInput');
            const loader = document.getElementById('uploadTaskLoader');
            const container = document.getElementById('uploadTaskResultContent');
            const resultContainer = document.getElementById('uploadTaskResultContainer');

            // 显示加载状态
            if (resultContainer) resultContainer.style.display = 'block';
            if (loader) loader.style.display = 'block';
            if (container) container.style.display = 'none';

            try {
                const filters = {
                    district: districtSelect ? districtSelect.value : '',
                    operator: operatorInput ? operatorInput.value : ''
                };

                const result = await window.uploadService.getTaskList(filters);
                
                // 隐藏加载状态
                if (loader) loader.style.display = 'none';
                if (container) container.style.display = 'block';

                // 显示任务列表（带上传按钮）
                window.uploadService.displayUploadTaskList(result.data || [], 'uploadTaskResultContent');

            } catch (error) {
                console.error('查询上传任务失败:', error);
                if (loader) loader.style.display = 'none';
                if (container) {
                    container.style.display = 'block';
                    container.innerHTML = `<p class="error-message">查询任务失败: ${error.message}</p>`;
                }
            }
        });
    }

    // 文件选择按钮
    const selectFileBtn = document.getElementById('selectFileBtn');
    const evidenceFileInput = document.getElementById('evidenceFileInput');
    
    if (selectFileBtn && evidenceFileInput) {
        selectFileBtn.addEventListener('click', function() {
            evidenceFileInput.click();
        });

        evidenceFileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                window.uploadService.handleFileSelect(file);
            }
        });
    }

    // 拖拽上传
    const fileDropZone = document.getElementById('fileDropZone');
    if (fileDropZone) {
        fileDropZone.addEventListener('dragover', function(e) {
            e.preventDefault();
            fileDropZone.classList.add('dragover');
        });

        fileDropZone.addEventListener('dragleave', function(e) {
            e.preventDefault();
            fileDropZone.classList.remove('dragover');
        });

        fileDropZone.addEventListener('drop', function(e) {
            e.preventDefault();
            fileDropZone.classList.remove('dragover');
            
            const files = e.dataTransfer.files;
            if (files.length > 0) {
                window.uploadService.handleFileSelect(files[0]);
            }
        });

        fileDropZone.addEventListener('click', function() {
            if (evidenceFileInput) {
                evidenceFileInput.click();
            }
        });
    }

    // 确认上传按钮
    const confirmUploadBtn = document.getElementById('confirmUploadBtn');
    if (confirmUploadBtn) {
        confirmUploadBtn.addEventListener('click', function() {
            window.uploadService.performUpload();
        });
    }

    // 取消上传按钮
    const cancelUploadBtn = document.getElementById('cancelUploadBtn');
    if (cancelUploadBtn) {
        cancelUploadBtn.addEventListener('click', function() {
            const fileUploadModal = document.getElementById('fileUploadModal');
            if (fileUploadModal) {
                fileUploadModal.style.display = 'none';
            }

            // 重新显示任务列表
            const uploadModal = document.getElementById('uploadModal');
            if (uploadModal) {
                uploadModal.style.display = 'block';
            }
        });
    }
});