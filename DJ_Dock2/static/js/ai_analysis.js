/**
 * AI分析模块
 * 用于处理图片上传和AI变化分析
 */

// AI分析服务
const aiAnalysisService = {
    // 上传图片并创建分析任务
    uploadImages: async function(taskName, beforeImage, afterImage) {
        try {
            console.log(`开始上传图片，任务名称: ${taskName}`);
            
            // 创建FormData对象
            const formData = new FormData();
            formData.append('task_name', taskName);
            formData.append('before_image', beforeImage);
            formData.append('after_image', afterImage);
            
            // 发送请求
            const response = await fetch(`${config.apiBaseUrl}/api/ai/analyze`, {
                method: 'POST',
                body: formData,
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
    getTaskStatus: async function(analysisId) {
        try {
            console.log(`获取任务状态: ${analysisId}`);
            
            const response = await fetch(`${config.apiBaseUrl}/api/ai/task/${analysisId}`, {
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
    
    // 获取分析结果
    getAnalysisResult: async function(analysisId) {
        try {
            console.log(`获取分析结果: ${analysisId}`);
            
            const response = await fetch(`${config.apiBaseUrl}/api/ai/result/${analysisId}`, {
                method: 'GET'
            });
            
            const result = await response.json();
            console.log('分析结果:', result);
            
            if (response.ok && result.code === 0) {
                return {
                    success: true,
                    data: result.data
                };
            } else {
                return {
                    success: false,
                    message: result.message || '获取分析结果失败'
                };
            }
        } catch (error) {
            console.error('获取分析结果出错:', error);
            return {
                success: false,
                message: `获取分析结果出错: ${error.message}`
            };
        }
    }
};

// AI分析UI控制器
const aiAnalysisUI = {
    // 当前分析任务ID
    currentAnalysisId: null,
    
    // 轮询计时器
    pollingTimer: null,
    
    // 轮询尝试次数
    pollingAttempts: 0,
    
    // 初始化
    init: function() {
        console.log('初始化AI分析UI');
        this.bindEvents();
    },
    
    // 绑定事件
    bindEvents: function() {
        // 打开AI分析模态框
        document.getElementById('openAiModal').addEventListener('click', this.openAiModal.bind(this));
        
        // 选择前时相图片
        document.getElementById('selectBeforeImageBtn').addEventListener('click', function() {
            document.getElementById('beforeImageFile').click();
        });
        
        // 选择后时相图片
        document.getElementById('selectAfterImageBtn').addEventListener('click', function() {
            document.getElementById('afterImageFile').click();
        });
        
        // 文件选择改变事件
        document.getElementById('beforeImageFile').addEventListener('change', this.handleBeforeFileSelect.bind(this));
        document.getElementById('afterImageFile').addEventListener('change', this.handleAfterFileSelect.bind(this));
        
        // 上传并分析按钮
        document.getElementById('startAnalysisBtn').addEventListener('click', this.uploadAndAnalyze.bind(this));
        
        // 关闭模态框按钮
        document.getElementById('closeAiModalBtn').addEventListener('click', this.closeAiModal.bind(this));
        document.getElementById('closeProgressModalBtn').addEventListener('click', this.closeProgressModal.bind(this));
        document.getElementById('closeResultModalBtn').addEventListener('click', this.closeResultModal.bind(this));
        
        // 下载结果按钮
        document.getElementById('downloadResultBtn').addEventListener('click', this.downloadResult.bind(this));
    },
    
    // 打开AI分析模态框
    openAiModal: function() {
        console.log('打开AI分析模态框');
        document.getElementById('aiModal').style.display = 'block';
        
        // 重置表单
        document.getElementById('aiForm').reset();
        document.getElementById('beforeImageInfo').innerHTML = '';
        document.getElementById('afterImageInfo').innerHTML = '';
        
        // 设置默认任务名称
        const now = new Date();
        const defaultTaskName = `变化检测_${now.getFullYear()}${(now.getMonth() + 1).toString().padStart(2, '0')}${now.getDate().toString().padStart(2, '0')}${now.getHours().toString().padStart(2, '0')}${now.getMinutes().toString().padStart(2, '0')}`;
        document.getElementById('aiTaskName').value = defaultTaskName;
    },
    
    // 关闭AI分析模态框
    closeAiModal: function() {
        console.log('关闭AI分析模态框');
        document.getElementById('aiModal').style.display = 'none';
    },
    
    // 打开进度模态框
    openProgressModal: function() {
        console.log('打开进度模态框');
        document.getElementById('progressModal').style.display = 'block';
        document.getElementById('progressBar').style.width = '0%';
        document.getElementById('progressBar').setAttribute('aria-valuenow', '0');
        document.getElementById('progressText').textContent = '0%';
        document.getElementById('statusMessage').textContent = '正在上传图片...';
    },
    
    // 关闭进度模态框
    closeProgressModal: function() {
        console.log('关闭进度模态框');
        document.getElementById('progressModal').style.display = 'none';
        
        // 停止轮询
        if (this.pollingTimer) {
            clearInterval(this.pollingTimer);
            this.pollingTimer = null;
        }
    },
    
    // 打开结果模态框
    openResultModal: function() {
        console.log('打开结果模态框');
        document.getElementById('resultModal').style.display = 'block';
    },
    
    // 关闭结果模态框
    closeResultModal: function() {
        console.log('关闭结果模态框');
        document.getElementById('resultModal').style.display = 'none';
    },
    
    // 处理前时相文件选择
    handleBeforeFileSelect: function(event) {
        const file = event.target.files[0];
        if (file) {
            this.beforeImage = file;
            this.updateFileInfo('beforeImageInfo', file);
        }
    },
    
    // 处理后时相文件选择
    handleAfterFileSelect: function(event) {
        const file = event.target.files[0];
        if (file) {
            this.afterImage = file;
            this.updateFileInfo('afterImageInfo', file);
        }
    },
    
    // 更新文件信息显示
    updateFileInfo: function(elementId, file) {
        const fileInfo = document.getElementById(elementId);
        const fileSize = this.formatFileSize(file.size);
        fileInfo.innerHTML = `<strong>文件名:</strong> ${file.name}<br><strong>大小:</strong> ${fileSize}`;
    },
    
    // 格式化文件大小
    formatFileSize: function(bytes) {
        if (bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
    },
    
    // 上传图片并分析
    uploadAndAnalyze: async function() {
        console.log('开始上传并分析');
        
        // 验证输入
        const taskName = document.getElementById('aiTaskName').value.trim();
        if (!taskName) {
            this.showMessage('请输入任务名称', 'error');
            return;
        }
        
        if (!this.beforeImage) {
            this.showMessage('请选择前时相图片', 'error');
            return;
        }
        
        if (!this.afterImage) {
            this.showMessage('请选择后时相图片', 'error');
            return;
        }
        
        // 关闭选择模态框，打开进度模态框
        this.closeAiModal();
        this.openProgressModal();
        
        // 上传图片
        try {
            const result = await aiAnalysisService.uploadImages(taskName, this.beforeImage, this.afterImage);
            
            if (result.success) {
                // 保存当前分析任务ID
                this.currentAnalysisId = result.data.analysis_id;
                
                // 更新状态
                document.getElementById('statusMessage').textContent = '图片上传成功，开始分析...';
                
                // 开始轮询分析状态
                this.startPollingAnalysisStatus();
            } else {
                document.getElementById('statusMessage').textContent = `上传失败: ${result.message}`;
                document.getElementById('progressBar').classList.remove('bg-info');
                document.getElementById('progressBar').classList.add('bg-danger');
            }
        } catch (error) {
            console.error('上传并分析出错:', error);
            document.getElementById('statusMessage').textContent = `上传出错: ${error.message}`;
            document.getElementById('progressBar').classList.remove('bg-info');
            document.getElementById('progressBar').classList.add('bg-danger');
        }
    },
    
    // 开始轮询分析状态
    startPollingAnalysisStatus: function() {
        console.log('开始轮询分析状态');
        
        // 重置轮询尝试次数
        this.pollingAttempts = 0;
        
        // 清除可能存在的轮询计时器
        if (this.pollingTimer) {
            clearInterval(this.pollingTimer);
        }
        
        // 设置轮询计时器
        this.pollingTimer = setInterval(async () => {
            this.pollingAttempts++;
            
            // 检查是否超过最大轮询次数
            if (this.pollingAttempts > config.maxPollingAttempts) {
                clearInterval(this.pollingTimer);
                document.getElementById('statusMessage').textContent = '轮询超时，请手动检查任务状态';
                document.getElementById('progressBar').classList.remove('bg-info');
                document.getElementById('progressBar').classList.add('bg-warning');
                return;
            }
            
            try {
                const result = await aiAnalysisService.getTaskStatus(this.currentAnalysisId);
                
                if (result.success) {
                    const status = result.data.status;
                    const progress = result.data.progress;
                    const message = result.data.message;
                    
                    // 更新进度条
                    document.getElementById('progressBar').style.width = `${progress}%`;
                    document.getElementById('progressBar').setAttribute('aria-valuenow', progress);
                    document.getElementById('progressText').textContent = `${progress}%`;
                    document.getElementById('statusMessage').textContent = message;
                    
                    // 检查任务状态
                    if (status === 'completed') {
                        // 任务完成，停止轮询
                        clearInterval(this.pollingTimer);
                        
                        // 显示分析结果
                        this.showAnalysisResult();
                    } else if (status === 'failed') {
                        // 任务失败，停止轮询
                        clearInterval(this.pollingTimer);
                        document.getElementById('progressBar').classList.remove('bg-info');
                        document.getElementById('progressBar').classList.add('bg-danger');
                    }
                } else {
                    console.error('获取任务状态失败:', result.message);
                }
            } catch (error) {
                console.error('轮询分析状态出错:', error);
            }
        }, config.pollingInterval);
    },
    
    // 显示分析结果
    showAnalysisResult: async function() {
        console.log('显示分析结果');
        
        try {
            const result = await aiAnalysisService.getAnalysisResult(this.currentAnalysisId);
            
            if (result.success) {
                // 关闭进度模态框
                this.closeProgressModal();
                
                // 显示结果
                const data = result.data;
                
                // 设置结果图像
                if (data.result_preview_url) {
                    document.getElementById('resultImage').src = config.apiBaseUrl + data.result_preview_url;
                    document.getElementById('resultImage').style.display = 'block';
                } else {
                    document.getElementById('resultImage').style.display = 'none';
                }
                
                // 设置叠加层图像
                if (data.result_overlay_url) {
                    document.getElementById('overlayImage').src = config.apiBaseUrl + data.result_overlay_url;
                    document.getElementById('overlayImage').style.display = 'block';
                } else {
                    document.getElementById('overlayImage').style.display = 'none';
                }
                
                // 渲染统计数据
                this.renderStatistics(data.statistics);
                
                // 渲染AI见解
                this.renderInsights(data.ai_insights);
                
                // 设置下载URL
                this.downloadUrl = config.apiBaseUrl + data.download_url;
                
                // 打开结果模态框
                this.openResultModal();
            } else {
                document.getElementById('statusMessage').textContent = `获取结果失败: ${result.message}`;
                document.getElementById('progressBar').classList.remove('bg-info');
                document.getElementById('progressBar').classList.add('bg-danger');
            }
        } catch (error) {
            console.error('显示分析结果出错:', error);
            document.getElementById('statusMessage').textContent = `获取结果出错: ${error.message}`;
            document.getElementById('progressBar').classList.remove('bg-info');
            document.getElementById('progressBar').classList.add('bg-danger');
        }
    },
    
    // 渲染统计数据
    renderStatistics: function(statistics) {
        if (!statistics) {
            document.getElementById('statisticsContainer').innerHTML = '<p>无统计数据</p>';
            return;
        }
        
        const changeDetection = statistics.change_detection || {};
        const areaStatistics = statistics.area_statistics || {};
        
        let html = '<div class="statistics-card">';
        html += '<h4>变化检测统计</h4>';
        html += '<ul>';
        html += `<li>增加区域: ${changeDetection.increased || 0}%</li>`;
        html += `<li>减少区域: ${changeDetection.decreased || 0}%</li>`;
        html += `<li>未变化区域: ${changeDetection.unchanged || 0}%</li>`;
        html += '</ul>';
        html += '</div>';
        
        html += '<div class="statistics-card">';
        html += '<h4>面积统计</h4>';
        html += '<ul>';
        html += `<li>总面积: ${areaStatistics.total_area || 0} 平方米</li>`;
        html += `<li>变化面积: ${areaStatistics.changed_area || 0} 平方米</li>`;
        html += `<li>变化比例: ${areaStatistics.change_percentage || 0}%</li>`;
        html += '</ul>';
        html += '</div>';
        
        document.getElementById('statisticsContainer').innerHTML = html;
    },
    
    // 渲染AI见解
    renderInsights: function(insights) {
        if (!insights || insights.length === 0) {
            document.getElementById('insightsContainer').innerHTML = '<p>无AI见解</p>';
            return;
        }
        
        let html = '<div class="insights-card">';
        html += '<h4>AI变化分析见解</h4>';
        html += '<ul>';
        insights.forEach(insight => {
            html += `<li>${insight}</li>`;
        });
        html += '</ul>';
        html += '</div>';
        
        document.getElementById('insightsContainer').innerHTML = html;
    },
    
    // 下载结果
    downloadResult: function() {
        if (this.downloadUrl) {
            window.open(this.downloadUrl, '_blank');
        }
    },
    
    // 显示消息
    showMessage: function(message, type = 'info') {
        alert(message);
    }
};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    aiAnalysisUI.init();
}); 