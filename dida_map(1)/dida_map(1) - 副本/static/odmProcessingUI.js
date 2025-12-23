// ODM处理UI模块
console.log('ODM处理UI模块已加载');

// ODM处理UI模块
const odmProcessingUI = {
    // ODM模态框HTML
    modalHtml: `
        <div id="odmModal" class="modal">
            <div class="modal-content" style="width: 60%;">
                <span class="close-odm-modal">&times;</span>
                <h3>ODM图像拼接</h3>
                
                <div class="input-group">
                    <label for="odmTaskName">任务名称：</label>
                    <input type="text" id="odmTaskName" placeholder="任务名称" value="">
                </div>
                
                <div class="file-upload-area">
                    <button id="selectOdmImagesBtn" class="confirm-btn">添加图片文件</button>
                    <button id="clearOdmImagesBtn" class="confirm-btn" style="background-color: #f44336; margin-left: 10px;">清空选择</button>
                    <input type="file" id="odmImageInput" multiple accept="image/*" style="display:none;">
                    <p id="odmFileCount">未选择文件</p>
                </div>
                
                <div id="odmFilePreview" style="display:flex; flex-wrap:wrap; margin:10px 0; max-height: 200px; overflow-y: auto;">
                </div>
                
                <div class="odm-info">
                    <p><strong>支持的文件格式：</strong> jpg、jpeg、png、gif、bmp、tif、tiff</p>
                    <p><strong>最少图片数量：</strong> 3张（建议包含GPS信息，且有足够重叠）</p>
                </div>
                
                <div class="button-group" style="margin-top: 20px;">
                    <button id="startOdmProcessingBtn" class="confirm-btn">开始处理</button>
                </div>
            </div>
        </div>
        
        <div id="odmProgressModal" class="modal">
            <div class="modal-content">
                <span class="close-odm-progress">&times;</span>
                <h3>ODM处理进度</h3>
                <div id="odmProgressInfo" style="margin: 15px 0; text-align: center;">
                    <p id="odmStatusText">初始化中...</p>
                </div>
                <div class="progress-container" style="margin: 20px 0; background: #f3f3f3; border-radius: 5px; height: 20px; overflow: hidden;">
                    <div id="odmProgressBar" style="background: #4CAF50; height: 100%; width: 0%; transition: width 0.5s;"></div>
                </div>
                <p id="odmProgressPercentage" style="text-align: center; font-weight: bold;">0%</p>
                <div id="odmResultContainer" style="margin-top: 20px; display: none;">
                    <h4>处理结果</h4>
                    <div id="odmResultPreview" style="margin: 10px 0; text-align: center;">
                        <p id="odmResultText" style="font-size: 16px; color: #4CAF50;"></p>
                    </div>
                    <div style="text-align: center;">
                        <button id="downloadOdmZipBtn" class="confirm-btn">下载结果(.zip)</button>
                    </div>
                </div>
            </div>
        </div>
    `,
    
    // 初始化
    init: function() {
        // 初始化图片存储数组
        this.selectedFiles = [];
        this.zipDownloadUrl = null; // 用于存储ZIP下载链接
        
        // 将模态框HTML添加到页面
        document.body.insertAdjacentHTML('beforeend', this.modalHtml);
        
        // 初始化事件监听
        this.initEventListeners();
    },
    
    // 初始化事件监听
    initEventListeners: function() {
        // 选择图片按钮点击事件
        const selectOdmImagesBtn = document.getElementById('selectOdmImagesBtn');
        if (selectOdmImagesBtn) {
            selectOdmImagesBtn.addEventListener('click', function() {
                const odmImageInput = document.getElementById('odmImageInput');
                if (odmImageInput) {
                    odmImageInput.click();
                }
            });
        }
        
        // 清空图片按钮点击事件
        const clearOdmImagesBtn = document.getElementById('clearOdmImagesBtn');
        if (clearOdmImagesBtn) {
            clearOdmImagesBtn.addEventListener('click', function() {
                odmProcessingUI.clearSelectedFiles();
            });
        }
        
        // 图片选择变更事件
        const odmImageInput = document.getElementById('odmImageInput');
        if (odmImageInput) {
            odmImageInput.addEventListener('change', function(e) {
                // 添加新选择的文件到数组
                odmProcessingUI.addSelectedFiles(e.target.files);
                
                // 清空输入，以便下次选择同样的文件也能触发change事件
                this.value = '';
            });
        }
        
        // 开始处理按钮点击事件
        const startOdmProcessingBtn = document.getElementById('startOdmProcessingBtn');
        if (startOdmProcessingBtn) {
            startOdmProcessingBtn.addEventListener('click', function() {
                odmProcessingUI.startProcessing();
            });
        }
        
        // 添加下载ZIP文件按钮点击事件
        const downloadOdmZipBtn = document.getElementById('downloadOdmZipBtn');
        if (downloadOdmZipBtn) {
            downloadOdmZipBtn.addEventListener('click', function() {
                if (odmProcessingUI.zipDownloadUrl) {
                    console.log('即将打开下载链接:', odmProcessingUI.zipDownloadUrl);
                    window.open(odmProcessingUI.zipDownloadUrl, '_blank');
                } else {
                    alert('无法获取下载链接。请等待任务完成或联系管理员。');
                }
            });
        }
        
        // 关闭模态框按钮事件
        const closeOdmModal = document.getElementsByClassName('close-odm-modal')[0];
        if (closeOdmModal) {
            closeOdmModal.addEventListener('click', function() {
                odmProcessingUI.closeOdmModal();
            });
        }
        
        // 新增：为进度模态框添加关闭按钮事件
        const closeOdmProgress = document.getElementsByClassName('close-odm-progress')[0];
        if (closeOdmProgress) {
            closeOdmProgress.addEventListener('click', function() {
                odmProcessingUI.closeOdmModal();
            });
        }
    },
    
    // 打开ODM模态框
    openOdmModal: function() {
        console.log('打开ODM模态框');
        
        // 重置任务表单
        this.resetTaskForm();
        
        // 显示模态框
        const odmModal = document.getElementById('odmModal');
        if (odmModal) {
            odmModal.style.display = 'block';
        }
    },
    
    // 关闭ODM模态框
    closeOdmModal: function() {
        console.log('关闭ODM模态框');
        
        const odmModal = document.getElementById('odmModal');
        if (odmModal) {
            odmModal.style.display = 'none';
        }
        
        const odmProgressModal = document.getElementById('odmProgressModal');
        if (odmProgressModal) {
            odmProgressModal.style.display = 'none';
        }
    },
    
    // 重置任务表单
    resetTaskForm: function() {
        // 生成默认任务名称
        const now = new Date();
        const dateStr = now.getFullYear() +
            String(now.getMonth() + 1).padStart(2, '0') +
            String(now.getDate()).padStart(2, '0') +
            String(now.getHours()).padStart(2, '0') +
            String(now.getMinutes()).padStart(2, '0') +
            String(now.getSeconds()).padStart(2, '0');
        
        const taskNameInput = document.getElementById('odmTaskName');
        if (taskNameInput) {
            taskNameInput.value = `ODM拼接任务_${dateStr}`;
        }
        
        // 清空文件选择
        this.clearSelectedFiles();
        
        // 重置当前任务ID
        this.currentTaskId = null;
        this.zipDownloadUrl = null; // 重置下载链接
    },
    
    // 清空已选文件
    clearSelectedFiles: function() {
        // 清空文件数组
        this.selectedFiles = [];
        
        // 重置文件计数
        const odmFileCount = document.getElementById('odmFileCount');
        if (odmFileCount) {
            odmFileCount.textContent = '未选择文件';
        }
        
        // 清空文件预览
        const odmFilePreview = document.getElementById('odmFilePreview');
        if (odmFilePreview) {
            odmFilePreview.innerHTML = '';
        }
        
        console.log('已清空选择的文件');
    },
    
    // 添加新选择的文件到数组
    addSelectedFiles: function(newFiles) {
        if (!newFiles || newFiles.length === 0) {
            return;
        }
        
        // 过滤出图片文件
        const imageFiles = Array.from(newFiles).filter(file => file.type.startsWith('image/'));
        
        // 添加到数组中
        this.selectedFiles = this.selectedFiles.concat(imageFiles);
        
        console.log('已添加文件数量:', imageFiles.length, '总文件数量:', this.selectedFiles.length);
        
        // 更新UI
        this.updateFilesUI();
    },
    
    // 更新文件UI
    updateFilesUI: function() {
        // 更新文件计数
        const odmFileCount = document.getElementById('odmFileCount');
        if (odmFileCount) {
            odmFileCount.textContent = `已选择 ${this.selectedFiles.length} 个文件`;
        }
        
        // 更新预览区域
        this.updateFilePreview();
    },
    
    // 更新文件预览
    updateFilePreview: function() {
        const odmFilePreview = document.getElementById('odmFilePreview');
        if (!odmFilePreview) {
            return;
        }
        
        // 清空预览区域
        odmFilePreview.innerHTML = '';
        
        // 如果没有文件
        if (this.selectedFiles.length === 0) {
            return;
        }
        
        // 添加前20张图片的预览
        const maxPreview = Math.min(20, this.selectedFiles.length);
        for (let i = 0; i < maxPreview; i++) {
            const file = this.selectedFiles[i];
            
            const previewItem = document.createElement('div');
            previewItem.style.width = '80px';
            previewItem.style.height = '80px';
            previewItem.style.margin = '5px';
            previewItem.style.position = 'relative';
            previewItem.style.overflow = 'hidden';
            previewItem.style.border = '1px solid #ddd';
            previewItem.style.borderRadius = '4px';
            
            // 添加删除按钮
            const deleteBtn = document.createElement('div');
            deleteBtn.style.position = 'absolute';
            deleteBtn.style.top = '2px';
            deleteBtn.style.right = '2px';
            deleteBtn.style.width = '20px';
            deleteBtn.style.height = '20px';
            deleteBtn.style.borderRadius = '50%';
            deleteBtn.style.backgroundColor = 'rgba(255, 0, 0, 0.7)';
            deleteBtn.style.color = 'white';
            deleteBtn.style.display = 'flex';
            deleteBtn.style.justifyContent = 'center';
            deleteBtn.style.alignItems = 'center';
            deleteBtn.style.fontSize = '12px';
            deleteBtn.style.cursor = 'pointer';
            deleteBtn.style.zIndex = '10';
            deleteBtn.innerHTML = '×';
            deleteBtn.title = '删除此图片';
            
            // 删除按钮点击事件
            const fileIndex = i; // 保存当前索引，避免闭包问题
            deleteBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                this.removeFileAtIndex(fileIndex);
            });
            
            const reader = new FileReader();
            reader.onload = function(e) {
                const img = document.createElement('img');
                img.src = e.target.result;
                img.style.width = '100%';
                img.style.height = '100%';
                img.style.objectFit = 'cover';
                
                previewItem.appendChild(img);
                previewItem.appendChild(deleteBtn);
                odmFilePreview.appendChild(previewItem);
            };
            
            reader.readAsDataURL(file);
        }
        
        // 如果有更多图片
        if (this.selectedFiles.length > 20) {
            const moreItem = document.createElement('div');
            moreItem.style.width = '80px';
            moreItem.style.height = '80px';
            moreItem.style.margin = '5px';
            moreItem.style.display = 'flex';
            moreItem.style.justifyContent = 'center';
            moreItem.style.alignItems = 'center';
            moreItem.style.border = '1px solid #ddd';
            moreItem.style.borderRadius = '4px';
            moreItem.style.backgroundColor = '#f5f5f5';
            moreItem.textContent = `+${this.selectedFiles.length - 20}`;
            
            odmFilePreview.appendChild(moreItem);
        }
    },
    
    // 删除指定索引的文件
    removeFileAtIndex: function(index) {
        if (index < 0 || index >= this.selectedFiles.length) {
            return;
        }
        
        // 删除文件
        this.selectedFiles.splice(index, 1);
        console.log('删除索引', index, '后剩余文件数:', this.selectedFiles.length);
        
        // 更新UI
        this.updateFilesUI();
    },
    
    // 开始处理
    startProcessing: function() {
        const taskName = document.getElementById('odmTaskName').value || `ODM拼接任务_${new Date().getTime()}`;
        
        if (!this.selectedFiles || this.selectedFiles.length < 3) {
            alert('至少需要3张图片才能进行拼接处理');
            return;
        }
        
        // 隐藏任务设置模态框，显示进度模态框
        document.getElementById('odmModal').style.display = 'none';
        document.getElementById('odmProgressModal').style.display = 'block';
        
        // 调用服务进行图片上传和处理
        odmProcessingService.uploadImages(taskName, this.selectedFiles)
            .then(response => {
                // 严格按照规范：检查 code === 0 和 data.task_id 是否存在
                if (response && response.code === 0 && response.data && response.data.task_id) {
                    const taskId = response.data.task_id;
                    console.log('任务创建成功，获取到task_id:', taskId);
                    this.currentTaskId = taskId;
                    // 开始轮询任务状态
                    this.startPollingTaskStatus();
                } else {
                    console.error('任务创建失败，响应格式不符合规范:', response);
                    throw new Error((response && response.message) || '创建任务失败');
                }
            })
            .catch(error => {
                console.error('上传或处理失败:', error);
                this.updateProgressUI('failed', 0, `处理失败: ${error.message}`);
            });
    },
    
    // 开始轮询任务状态
    startPollingTaskStatus: function() {
        if (!this.currentTaskId) {
            return;
        }
        
        // 清除之前的轮询
        if (this.statusPollingInterval) {
            clearInterval(this.statusPollingInterval);
        }
        
        console.log(`开始轮询任务状态: ${this.currentTaskId}, 轮询间隔: 3秒`);
        
        // 设置轮询
        this.statusPollingInterval = setInterval(() => {
            console.log(`执行轮询: ${this.currentTaskId}`);
            odmProcessingService.getTaskStatus(this.currentTaskId)
                .then(response => {
                    // 按照您的要求，在此处打印每一次轮询从后端收到的最原始的、处理过的响应
                    console.log('【轮询响应-原始数据】:', response);

                    // 如果服务层返回null（表示遇到临时问题），则直接跳过此轮询周期
                    if (!response) {
                        console.log('轮询返回null，跳过此轮询周期，但将继续轮询');
                        return;
                    }
                    
                    // 此时可以确定response是一个有效的任务状态对象
                    const taskData = response;
                    const taskStatus = taskData.status;
                    const progress = taskData.progress || 0;
                    const message = taskData.message || '';
                    
                    console.log(`轮询获取到任务状态: ${taskStatus}, 进度: ${progress}%, 消息: ${message}`);
                    console.log('完整的任务数据:', taskData);
                    
                    // 智能提取下载链接，优先级: zip_download_url > zip_url > result_path
                    let downloadUrl = null;
                    
                    // 首先尝试使用zip_download_url (直接从NodeODM服务器获取的链接)
                    if (taskData.zip_download_url) {
                        downloadUrl = taskData.zip_download_url;
                        console.log('【下载链接】: 找到 "zip_download_url" ->', downloadUrl);
                    } 
                    // 其次尝试使用zip_url (通过后端API代理的链接)
                    else if (taskData.zip_url) {
                        downloadUrl = taskData.zip_url;
                        console.log('【下载链接】: 未找到 "zip_download_url"，使用 "zip_url" ->', downloadUrl);

                        // 如果是相对路径，补全它
                        if (downloadUrl && downloadUrl.startsWith('/')) {
                            const backendOrigin = 'http://localhost:8080'; 
                            downloadUrl = backendOrigin + downloadUrl;
                            console.log('【下载链接】: 已将相对URL转换为绝对URL ->', downloadUrl);
                        }
                    } 
                    // 最后尝试使用result_path
                    else if (taskData.result_path) {
                        downloadUrl = taskData.result_path;
                        console.log('【下载链接】: 未找到下载链接，使用 "result_path" ->', downloadUrl);
                        
                        // 如果是相对路径，补全它
                        if (downloadUrl && downloadUrl.startsWith('/')) {
                            const backendOrigin = 'http://localhost:8080'; 
                            downloadUrl = backendOrigin + downloadUrl;
                            console.log('【下载链接】: 已将相对URL转换为绝对URL ->', downloadUrl);
                        }
                    }

                    // 如果成功获取到任何一种URL，就保存它
                    if (downloadUrl) {
                        console.log('【下载链接】: 最终使用的下载URL ->', downloadUrl);
                        this.zipDownloadUrl = downloadUrl;
                    }
                    
                    // 更新进度UI
                    this.updateProgressUI(taskStatus, progress, message);
                    
                    // 如果任务完成或失败，停止轮询
                    if (taskStatus === 'completed' || taskStatus === 'failed') {
                        console.log(`任务${taskStatus === 'completed' ? '完成' : '失败'}，停止轮询`);
                        clearInterval(this.statusPollingInterval);
                        
                        if (taskStatus === 'completed') {
                            this.showTaskResult();
                        }
                    }
                })
                .catch(error => {
                    // 这个catch块现在只用于捕获UI逻辑本身意料之外的错误
                    console.error('轮询过程中发生错误:', error);
                    console.log('将继续轮询，不会中断');
                    // 不停止轮询，让它继续尝试
                });
        }, 3000); // 每3秒轮询一次
    },
    
    // 更新进度UI
    updateProgressUI: function(status, progress, message) {
        const progressBar = document.getElementById('odmProgressBar');
        const progressPercentage = document.getElementById('odmProgressPercentage');
        const statusText = document.getElementById('odmStatusText');
        
        if (!progressBar || !progressPercentage || !statusText) {
            return;
        }
        
        // 更新进度条宽度
        progressBar.style.width = `${progress}%`;
        
        // 更新进度百分比
        progressPercentage.textContent = `${progress}%`;
        
        // 更新状态文本
        let statusMessage = message;
        switch (status) {
            case 'uploading':
                statusMessage = `上传中: ${message}`;
                progressBar.style.backgroundColor = '#2196F3';
                break;
            case 'processing':
                statusMessage = `处理中: ${message}`;
                progressBar.style.backgroundColor = '#FF9800';
                break;
            case 'downloading':
                statusMessage = `下载结果中: ${message}`;
                progressBar.style.backgroundColor = '#9C27B0';
                break;
            case 'completed':
                statusMessage = '处理完成!';
                progressBar.style.backgroundColor = '#4CAF50';
                break;
            case 'failed':
                statusMessage = `处理失败: ${message}`;
                progressBar.style.backgroundColor = '#F44336';
                break;
            default:
                break;
        }
        
        statusText.textContent = statusMessage;
    },
    
    // 显示任务结果
    showTaskResult: function() {
        if (!this.currentTaskId) {
            return;
        }
        
        const resultContainer = document.getElementById('odmResultContainer');
        const resultText = document.getElementById('odmResultText');
        
        if (!resultContainer || !resultText) {
            return;
        }
        
        // 显示结果容器
        resultContainer.style.display = 'block';
        
        // 显示成功文本，而不是图片
        resultText.textContent = '任务处理完成！';
    }
};

// 页面加载后初始化
document.addEventListener('DOMContentLoaded', function() {
    odmProcessingUI.init();
});

// 导出模块
window.odmProcessingUI = odmProcessingUI; 