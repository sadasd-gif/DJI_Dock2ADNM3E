// AI分析UI模块
console.log('AI分析UI模块已加载');

const aiAnalysisUI = {
    // 后端API基础URL
    apiBaseUrl: 'http://localhost:8080',
    
    modalHtml: `
        <div id="aiModal" class="modal">
            <div class="modal-content" style="width: 50%;">
                <span class="close-ai-modal">&times;</span>
                <h3>大模型变化检测分析</h3>
                
                <div class="input-group">
                    <label for="aiTaskName">任务名称：</label>
                    <input type="text" id="aiTaskName" placeholder="任务名称" value="">
                </div>

                <div style="display: flex; justify-content: space-around; margin: 20px 0;">
                    <div class="file-upload-container">
                        <p><strong>前时相图像 (TIF格式)</strong></p>
                        <button id="selectAiImage1Btn" class="confirm-btn">选择图片</button>
                        <input type="file" id="aiImage1Input" accept=".tif,.tiff" style="display:none;">
                        <div id="aiImage1Preview" class="image-preview">未选择文件</div>
                    </div>
                    <div class="file-upload-container">
                        <p><strong>后时相图像 (TIF格式)</strong></p>
                        <button id="selectAiImage2Btn" class="confirm-btn">选择图片</button>
                        <input type="file" id="aiImage2Input" accept=".tif,.tiff" style="display:none;">
                        <div id="aiImage2Preview" class="image-preview">未选择文件</div>
                    </div>
                </div>
                
                <div class="button-group" style="margin-top: 20px;">
                    <button id="startAiAnalysisBtn" class="confirm-btn">上传并分析</button>
                </div>
            </div>
        </div>
        
        <div id="aiProgressModal" class="modal">
            <div class="modal-content">
                <span class="close-ai-progress">&times;</span>
                <h3>AI分析进度</h3>
                <div id="aiProgressInfo" style="margin: 15px 0; text-align: center;">
                    <p id="aiStatusText">初始化中...</p>
                </div>
                <div class="progress-container" style="margin: 20px 0; background: #f3f3f3; border-radius: 5px; height: 20px; overflow: hidden;">
                    <div id="aiProgressBar" style="background: #2196F3; height: 100%; width: 0%; transition: width 0.5s;"></div>
                </div>
                <p id="aiProgressPercentage" style="text-align: center; font-weight: bold;">0%</p>
            </div>
        </div>

        <div id="aiResultModal" class="modal">
            <div class="modal-content" style="width: 70%; max-width: 900px;">
                <span class="close-ai-result">&times;</span>
                <h3>AI分析结果</h3>
                
                <div class="result-section">
                    <h4>变化检测结果</h4>
                    <div style="text-align: center; margin: 15px 0;">
                        <img id="aiResultPreview" src="" style="max-width: 100%; max-height: 400px; border: 1px solid #ddd;">
                    </div>
                </div>
                
                <div class="result-section">
                    <h4>叠加层</h4>
                    <div style="text-align: center; margin: 15px 0;">
                        <img id="aiResultOverlay" src="" style="max-width: 100%; max-height: 400px; border: 1px solid #ddd;">
                    </div>
                </div>
                
                <div class="result-section">
                    <h4>统计数据</h4>
                    <div id="aiResultStats" style="margin: 15px 0; padding: 10px; background: #f9f9f9; border-radius: 5px;">
                        <!-- 统计数据将在这里动态填充 -->
                    </div>
                </div>
                
                <div class="result-section">
                    <h4>AI见解</h4>
                    <div id="aiResultInsights" style="margin: 15px 0; padding: 10px; background: #f9f9f9; border-radius: 5px;">
                        <!-- AI见解将在这里动态填充 -->
                    </div>
                </div>
            </div>
        </div>
        
        <style>
            .file-upload-container { text-align: center; border: 1px dashed #ccc; padding: 15px; border-radius: 5px; width: 45%; }
            .image-preview { margin-top: 10px; font-style: italic; color: #777; height: 150px; display: flex; align-items: center; justify-content: center; background-color: #f9f9f9; }
            .image-preview img { max-width: 100%; max-height: 100%; object-fit: contain; }
            .result-section { margin-bottom: 20px; }
            .stat-item { margin-bottom: 5px; }
            .insight-item { margin-bottom: 8px; padding-left: 20px; position: relative; }
            .insight-item:before { content: "•"; position: absolute; left: 5px; color: #2196F3; }
        </style>
    `,

    // Properties
    image1File: null,
    image2File: null,
    currentAnalysisId: null,
    statusPollingInterval: null,

    init: function() {
        document.body.insertAdjacentHTML('beforeend', this.modalHtml);
        this.initEventListeners();
    },

    initEventListeners: function() {
        // 添加大模型分析按钮点击事件
        document.getElementById('aiBtn').addEventListener('click', () => this.openAiModal());
        
        // 图片选择按钮
        document.getElementById('selectAiImage1Btn').addEventListener('click', () => document.getElementById('aiImage1Input').click());
        document.getElementById('selectAiImage2Btn').addEventListener('click', () => document.getElementById('aiImage2Input').click());
        document.getElementById('aiImage1Input').addEventListener('change', (e) => this.handleFileSelect(e, 1));
        document.getElementById('aiImage2Input').addEventListener('change', (e) => this.handleFileSelect(e, 2));
        
        // 上传并分析按钮
        document.getElementById('startAiAnalysisBtn').addEventListener('click', () => this.uploadAndAnalyze());
        
        // 关闭按钮
        document.querySelector('.close-ai-modal').addEventListener('click', () => this.closeAiModal());
        document.querySelector('.close-ai-progress').addEventListener('click', () => this.closeAiProgressModal());
        document.querySelector('.close-ai-result').addEventListener('click', () => this.closeAiResultModal());
    },

    openAiModal: function() {
        console.log('打开AI分析模态框');
        this.resetTaskForm();
        document.getElementById('aiModal').style.display = 'block';
    },

    closeAiModal: function() {
        document.getElementById('aiModal').style.display = 'none';
    },
    
    closeAiProgressModal: function() {
        document.getElementById('aiProgressModal').style.display = 'none';
        if (this.statusPollingInterval) {
            clearInterval(this.statusPollingInterval);
            this.statusPollingInterval = null;
        }
    },
    
    closeAiResultModal: function() {
        document.getElementById('aiResultModal').style.display = 'none';
    },

    resetTaskForm: function() {
        // 设置默认任务名称
        const now = new Date();
        const dateStr = now.getFullYear() + String(now.getMonth() + 1).padStart(2, '0') + String(now.getDate()).padStart(2, '0');
        document.getElementById('aiTaskName').value = `变化检测_${dateStr}`;
        
        // 重置文件选择
        this.image1File = null;
        this.image2File = null;
        this.currentAnalysisId = null;

        document.getElementById('aiImage1Input').value = '';
        document.getElementById('aiImage2Input').value = '';
        document.getElementById('aiImage1Preview').innerHTML = '未选择文件';
        document.getElementById('aiImage2Preview').innerHTML = '未选择文件';
    },

    handleFileSelect: function(event, imageNum) {
        const file = event.target.files[0];
        if (!file) return;

        const previewId = `aiImage${imageNum}Preview`;
        const previewElement = document.getElementById(previewId);
        
        // 保存文件引用
        if (imageNum === 1) {
            this.image1File = file;
        } else {
            this.image2File = file;
        }

        // 显示文件名和大小（TIF文件不能直接在浏览器中预览）
        previewElement.innerHTML = `<div style="word-break: break-all;">${file.name}<br>(${(file.size / 1024 / 1024).toFixed(2)} MB)</div>`;
    },

    uploadAndAnalyze: function() {
        // 验证输入
        const taskName = document.getElementById('aiTaskName').value.trim();
        if (!taskName) {
            alert('请输入任务名称');
            return;
        }
        if (!this.image1File || !this.image2File) {
            alert('请选择前时相和后时相图像');
            return;
        }

        // 关闭选择模态框，显示进度模态框
        document.getElementById('aiModal').style.display = 'none';
        document.getElementById('aiProgressModal').style.display = 'block';
        this.updateProgressUI('uploading', 0, '正在上传图片...');

        // 创建FormData对象并添加文件
        const formData = new FormData();
        formData.append('task_name', taskName);
        formData.append('before_image', this.image1File);
        formData.append('after_image', this.image2File);
        
        // 发送上传请求
        fetch(`${this.apiBaseUrl}/api/ai/analyze`, {
            method: 'POST',
            body: formData,
            credentials: 'include'
        })
        .then(response => {
            if (!response.ok) {
                return response.text().then(text => {
                    throw new Error(`HTTP 错误! 状态: ${response.status}, 信息: ${text}`);
                });
            }
            return response.json();
        })
        .then(data => {
            console.log('图片上传成功:', data);
            if (data.code === 0 && data.data && data.data.analysis_id) {
                this.currentAnalysisId = data.data.analysis_id;
                this.updateProgressUI('processing', 5, '图片上传成功，开始分析...');
                this.startPollingAnalysisStatus();
            } else {
                this.updateProgressUI('failed', 0, data.message || '上传失败');
            }
        })
        .catch(error => {
            console.error('图片上传失败:', error);
            this.updateProgressUI('failed', 0, `上传失败: ${error.message}`);
        });
    },

    startPollingAnalysisStatus: function() {
        if (!this.currentAnalysisId) return;
        
        // 清除可能存在的旧轮询
        if (this.statusPollingInterval) {
            clearInterval(this.statusPollingInterval);
        }

        // 开始轮询分析状态
        this.statusPollingInterval = setInterval(() => {
            fetch(`${this.apiBaseUrl}/api/ai/task/${this.currentAnalysisId}`, {
                method: 'GET',
                cache: 'no-cache',
                credentials: 'include'
            })
            .then(response => {
                if (!response.ok) {
                    console.warn(`获取分析状态失败，HTTP状态: ${response.status}`);
                    return null; 
                }
                return response.json();
            })
            .then(data => {
                if (!data) return;

                console.log('分析状态:', data);
                
                if (data.code === 0 && data.data) {
                    // 更新进度UI
                    this.updateProgressUI(
                        data.data.status, 
                        data.data.progress, 
                        data.data.message
                    );
                    
                    // 如果分析完成或失败，停止轮询
                    if (data.data.status === 'completed' || data.data.status === 'failed') {
                        clearInterval(this.statusPollingInterval);
                        this.statusPollingInterval = null;
                        
                        // 如果分析完成，显示结果
                        if (data.data.status === 'completed') {
                            this.showAnalysisResult();
                        }
                    }
                } else {
                    console.warn('获取分析状态失败:', data.message);
                }
            })
            .catch(error => {
                console.error('获取分析状态请求失败:', error);
                // 出错时不停止轮询，等待下一次尝试
            });
        }, 3000); // 每3秒轮询一次
    },

    updateProgressUI: function(status, progress, message) {
        document.getElementById('aiStatusText').textContent = message || status;
        document.getElementById('aiProgressBar').style.width = `${progress || 0}%`;
        document.getElementById('aiProgressPercentage').textContent = `${progress || 0}%`;
        
        // 根据状态设置进度条颜色
        const progressBar = document.getElementById('aiProgressBar');
        switch (status) {
            case 'uploading': progressBar.style.backgroundColor = '#2196F3'; break;
            case 'processing': progressBar.style.backgroundColor = '#FF9800'; break;
            case 'completed': progressBar.style.backgroundColor = '#4CAF50'; break;
            case 'failed': progressBar.style.backgroundColor = '#F44336'; break;
            default: progressBar.style.backgroundColor = '#2196F3'; break;
        }
    },

    showAnalysisResult: function() {
        if (!this.currentAnalysisId) return;
        
        // 获取分析结果
        fetch(`${this.apiBaseUrl}/api/ai/result/${this.currentAnalysisId}`, {
            method: 'GET',
            cache: 'no-cache',
            credentials: 'include'
        })
        .then(response => {
            if (!response.ok) {
                return response.text().then(text => {
                    throw new Error(`HTTP 错误! 状态: ${response.status}, 信息: ${text}`);
                });
            }
            return response.json();
        })
        .then(data => {
            console.log('分析结果:', data);
            
            if (data.code === 0 && data.data) {
                // 设置预览图和叠加层
                document.getElementById('aiResultPreview').src = `${this.apiBaseUrl}${data.data.result_preview_url}`;
                document.getElementById('aiResultOverlay').src = `${this.apiBaseUrl}${data.data.result_overlay_url}`;
                
                // 显示统计数据
                this.renderStatistics(data.data.statistics);
                
                // 显示AI见解
                this.renderInsights(data.data.ai_insights);
                
                // 关闭进度模态框，显示结果模态框
                document.getElementById('aiProgressModal').style.display = 'none';
                document.getElementById('aiResultModal').style.display = 'block';
            } else {
                alert(`获取分析结果失败: ${data.message}`);
            }
        })
        .catch(error => {
            console.error('获取分析结果失败:', error);
            alert(`获取分析结果失败: ${error.message}`);
        });
    },
    
    renderStatistics: function(statistics) {
        if (!statistics) {
            document.getElementById('aiResultStats').innerHTML = '<p>无统计数据</p>';
            return;
        }
        
        let html = '';
        
        // 处理变化检测的统计数据
        if (statistics.change_detection) {
            html += `
                <div class="stat-item"><strong>变化检测:</strong></div>
                <div style="margin-left: 20px;">
                    <div>增加区域: ${statistics.change_detection.increased.toFixed(1)}%</div>
                    <div>减少区域: ${statistics.change_detection.decreased.toFixed(1)}%</div>
                    <div>无变化区域: ${statistics.change_detection.unchanged.toFixed(1)}%</div>
                </div>
            `;
        }
        
        // 处理面积统计
        if (statistics.area_statistics) {
            html += `
                <div class="stat-item"><strong>面积统计:</strong></div>
                <div style="margin-left: 20px;">
                    <div>总面积: ${statistics.area_statistics.total_area.toFixed(1)} 平方米</div>
                    <div>变化面积: ${statistics.area_statistics.changed_area.toFixed(1)} 平方米</div>
                    <div>变化率: ${statistics.area_statistics.change_percentage.toFixed(1)}%</div>
                </div>
            `;
        }
        
        // 处理其他统计数据
        Object.entries(statistics).forEach(([key, value]) => {
            if (key !== 'change_detection' && key !== 'area_statistics') {
                const formattedKey = key.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                if (typeof value === 'object') {
                    html += `<div class="stat-item"><strong>${formattedKey}:</strong></div>`;
                    html += '<div style="margin-left: 20px;">';
                    Object.entries(value).forEach(([subKey, subValue]) => {
                        const formattedSubKey = subKey.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
                        html += `<div>${formattedSubKey}: ${typeof subValue === 'number' ? subValue.toFixed(1) : subValue}</div>`;
                    });
                    html += '</div>';
                } else {
                    html += `<div class="stat-item"><strong>${formattedKey}:</strong> ${typeof value === 'number' ? value.toFixed(1) : value}</div>`;
                }
            }
        });
        
        document.getElementById('aiResultStats').innerHTML = html || '<p>无统计数据</p>';
    },
    
    renderInsights: function(insights) {
        if (!insights || insights.length === 0) {
            document.getElementById('aiResultInsights').innerHTML = '<p>无AI见解</p>';
            return;
        }
        
        let html = '';
        insights.forEach(insight => {
            html += `<div class="insight-item">${insight}</div>`;
        });
        
        document.getElementById('aiResultInsights').innerHTML = html;
    }
};

document.addEventListener('DOMContentLoaded', function() {
    aiAnalysisUI.init();
});

window.aiAnalysisUI = aiAnalysisUI; 