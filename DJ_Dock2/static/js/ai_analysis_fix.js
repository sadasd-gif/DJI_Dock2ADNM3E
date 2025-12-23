/**
 * AI分析功能修复脚本
 * 解决前端与后端通信问题
 */

// 创建全局AiAnalysisService对象
window.AiAnalysisService = {
    currentTaskId: null,
    statusCheckInterval: null,
    baseUrl: window.location.origin, // 添加基础URL
    
    // 添加日志工具方法
    logRequest: function(method, url, data) {
        console.log(`[AI分析][请求] ${method} ${url}`, data ? data : '');
    },
    
    logResponse: function(url, response) {
        console.log(`[AI分析][响应] ${url}`, response);
    },
    
    logError: function(url, error) {
        console.error(`[AI分析][错误] ${url}`, error);
    },
    
    // 添加增强的JSON解析方法
    extractAndParseJson: function(text) {
        console.log('[AI分析] 尝试解析可能包含额外文本的JSON:', text);
        
        if (!text) return null;
        
        try {
            // 首先尝试直接解析
            return JSON.parse(text);
        } catch (e) {
            console.log('[AI分析] 直接解析JSON失败，尝试提取JSON部分');
            
            try {
                // 查找第一个JSON开始标记
                const jsonStart = text.indexOf('{');
                if (jsonStart === -1) return null;
                
                // 查找匹配的结束括号
                let openBraces = 0;
                let jsonEnd = -1;
                
                for (let i = jsonStart; i < text.length; i++) {
                    if (text[i] === '{') openBraces++;
                    else if (text[i] === '}') {
                        openBraces--;
                        if (openBraces === 0) {
                            jsonEnd = i + 1;
                            break;
                        }
                    }
                }
                
                if (jsonEnd === -1) {
                    // 如果无法找到匹配的结束括号，尝试最后一个}
                    jsonEnd = text.lastIndexOf('}') + 1;
                }
                
                // 提取JSON字符串
                const jsonStr = text.substring(jsonStart, jsonEnd);
                console.log('[AI分析] 提取的JSON字符串:', jsonStr);
                
                // 解析JSON
                const result = JSON.parse(jsonStr);
                console.log('[AI分析] JSON解析成功:', result);
                return result;
            } catch (e2) {
                console.error('[AI分析] 提取和解析JSON失败:', e2);
                
                // 最后尝试正则表达式匹配
                try {
                    const jsonRegex = /{[^]*?}/;
                    const match = text.match(jsonRegex);
                    if (match && match[0]) {
                        console.log('[AI分析] 使用正则表达式匹配的JSON:', match[0]);
                        return JSON.parse(match[0]);
                    }
                } catch (e3) {
                    console.error('[AI分析] 所有JSON解析方法均失败');
                }
                
                return null;
            }
        }
    },
    
    // 添加图像URL处理方法
    processImageUrl: function(url) {
        if (!url) return '';
        
        // 记录原始URL
        console.log('[AI分析] 处理图像URL, 原始URL:', url);
        
        // 如果URL已经是绝对URL，直接返回
        if (url.startsWith('http://') || url.startsWith('https://')) {
            console.log('[AI分析] URL已经是绝对URL，无需处理');
            return url;
        }
        
        // 确保URL以/开头
        if (!url.startsWith('/')) {
            url = '/' + url;
        }
        
        // 构建完整URL
        const fullUrl = this.baseUrl + url;
        console.log('[AI分析] 处理后的完整URL:', fullUrl);
        return fullUrl;
    },
    
    // 添加图像加载错误处理方法
    handleImageError: function(imgElement, imgType, taskId) {
        console.error(`[AI分析] 图像加载失败: ${imgElement.src}`);
        
        // 尝试其他可能的URL格式
        const originalSrc = imgElement.src;
        
        // 尝试不同的路径格式
        const possiblePaths = [
            `/static/results/ai/${taskId}/${imgType}.jpg`,
            `/static/results/ai/${taskId}/${imgType}.png`,
            `/static/results/ai/${taskId}/outputs/${imgType}.jpg`,
            `/static/results/ai/${taskId}/outputs/${imgType}.png`,
            `/media/ai_results/${taskId}/${imgType}.jpg`,
            `/media/ai_results/${taskId}/${imgType}.png`
        ];
        
        console.log(`[AI分析] 尝试其他可能的URL格式，图像类型: ${imgType}`);
        
        // 设置一个占位图像
        imgElement.src = '/static/img/image-not-found.png'; // 确保这个占位图像存在
        
        // 依次尝试其他可能的URL
        this.tryAlternativeUrls(imgElement, possiblePaths, 0);
    },
    
    // 尝试替代URL
    tryAlternativeUrls: function(imgElement, urls, index) {
        if (index >= urls.length) {
            console.error('[AI分析] 所有替代URL均失败');
            return;
        }
        
        const self = this;
        const testImg = new Image();
        const url = this.processImageUrl(urls[index]);
        
        testImg.onload = function() {
            console.log('[AI分析] 找到有效的替代URL:', url);
            imgElement.src = url;
        };
        
        testImg.onerror = function() {
            console.log('[AI分析] 替代URL无效:', url);
            self.tryAlternativeUrls(imgElement, urls, index + 1);
        };
        
        testImg.src = url;
    },
    
    // 添加格式化分析结果的方法
    formatAnalysisResult: function(category, reason) {
        // 处理空类别
        if (!category || category === '') {
            category = '未检测到明显变化';
        }
        
        // 清理原因文本中可能的JSON格式和技术细节
        if (reason) {
            // 移除JSON标记和代码块标记
            reason = reason.replace(/```json/gi, '').replace(/```/g, '');
            // 移除可能的JSON格式说明
            reason = reason.replace(/{[\s\S]*?}/g, '');
            // 移除多余的空格和换行
            reason = reason.replace(/\s+/g, ' ').trim();
        } else {
            reason = '未提供分析原因';
        }
        
        return {
            category: category,
            reason: reason
        };
    },
    
    // 添加提取分析描述的方法
    extractAnalysisDescription: function(text) {
        if (!text) return '';
        
        // 尝试提取文本中的描述部分（通常在JSON后面）
        const jsonEndIndex = text.lastIndexOf('}');
        if (jsonEndIndex !== -1 && jsonEndIndex < text.length - 1) {
            // 提取JSON后面的文本
            let description = text.substring(jsonEndIndex + 1).trim();
            
            // 移除可能的代码块标记
            description = description.replace(/```json/gi, '').replace(/```/g, '');
            
            // 移除"最终答案为："等提示文本
            description = description.replace(/最终答案为：/g, '');
            
            // 清理文本
            description = description.trim();
            
            if (description) {
                return description;
            }
        }
        
        return '';
    }
};

document.addEventListener('DOMContentLoaded', function() {
    console.log('[AI分析] 初始化AI分析功能修复脚本...');
    
    // 获取DOM元素
    const startAnalysisBtn = document.getElementById('startAnalysisBtn');
    if (!startAnalysisBtn) {
        console.error('[AI分析] 未找到开始分析按钮，无法初始化');
        return;
    }
    
    // 覆盖开始分析按钮的点击事件
    startAnalysisBtn.addEventListener('click', function() {
        console.log('[AI分析] 点击开始分析按钮');
        AiAnalysisService.startAnalysis();
    });
    
    // 1. 修复updateAnalysisResult方法，确保正确处理分析结果
    AiAnalysisService.updateAnalysisResult = async function() {
        console.log('[AI分析] 开始更新分析结果，任务ID:', this.currentTaskId);
        if (!this.currentTaskId) {
            console.error('[AI分析] 无法更新分析结果：任务ID为空');
            return;
        }
        
        try {
            const requestUrl = `/api/ai/task/${this.currentTaskId}`;
            this.logRequest('GET', requestUrl);
            
            const response = await $.ajax({
                url: requestUrl,
                type: 'GET',
                xhrFields: {
                    withCredentials: true
                }
            });
            
            this.logResponse(requestUrl, response);
            
            if (response && response.code === 0 && response.data) {
                const task = response.data;
                console.log('[AI分析] 任务状态:', task.status, '进度:', task.progress + '%');
                
                // 处理分析统计数据
                if (task.status === 'completed' && task.analysis_stats) {
                    console.log('[AI分析] 任务已完成，原始分析统计数据:', JSON.stringify(task.analysis_stats));
                    
                    let category = '';
                    let reason = '';
                    let description = '';
                    
                    // 处理可能的JSON字符串格式
                    if (typeof task.analysis_stats === 'string') {
                        try {
                            // 提取可能的描述文本
                            description = this.extractAnalysisDescription(task.analysis_stats);
                            
                            // 使用增强的JSON解析方法
                            const parsedStats = this.extractAndParseJson(task.analysis_stats);
                            if (parsedStats) {
                                task.analysis_stats = parsedStats;
                                console.log('[AI分析] 已解析JSON字符串:', JSON.stringify(parsedStats));
                                
                                // 获取类别和原因
                                category = parsedStats['类别'] || parsedStats.category || '';
                                reason = parsedStats['原因'] || parsedStats.reason || '';
                            } else {
                                console.error('[AI分析] 无法解析分析统计数据JSON');
                                // 如果无法解析JSON，尝试直接使用原始字符串作为原因
                                reason = task.analysis_stats;
                            }
                        } catch (e) {
                            console.error('[AI分析] 解析JSON失败:', e);
                            reason = task.analysis_stats;
                        }
                    } else if (typeof task.analysis_stats === 'object') {
                        // 对象格式，直接获取类别和原因
                        category = task.analysis_stats['类别'] || task.analysis_stats.category || '';
                        reason = task.analysis_stats['原因'] || task.analysis_stats.reason || '';
                    }
                    
                    // 格式化分析结果
                    const formattedResult = this.formatAnalysisResult(category, reason);
                    
                    // 如果任务已完成，显示结果
                    document.getElementById('analysisResultContainer').style.display = 'block';
                    console.log('[AI分析] 显示结果容器');
                    
                    // 设置结果图像预览
                    if (task.result_images) {
                        console.log('[AI分析] 结果图像URLs:', JSON.stringify(task.result_images));
                        
                        // 前时相图像
                        const beforeImg = document.getElementById('beforeResultImage');
                        if (task.result_images.before_image) {
                            const beforeImgUrl = this.processImageUrl(task.result_images.before_image);
                            beforeImg.src = beforeImgUrl;
                            console.log('[AI分析] 设置前时相图像:', beforeImgUrl);
                            // 添加错误处理
                            beforeImg.onerror = () => this.handleImageError(beforeImg, 'before', this.currentTaskId);
                        }
                        
                        // 后时相图像
                        const afterImg = document.getElementById('afterResultImage');
                        if (task.result_images.after_image) {
                            const afterImgUrl = this.processImageUrl(task.result_images.after_image);
                            afterImg.src = afterImgUrl;
                            console.log('[AI分析] 设置后时相图像:', afterImgUrl);
                            // 添加错误处理
                            afterImg.onerror = () => this.handleImageError(afterImg, 'after', this.currentTaskId);
                        }
                        
                        // 变化检测结果图像 - 使用panorama字段
                        const panoramaImg = document.getElementById('panoramaResultImage');
                        if (task.result_images.panorama) {
                            const panoramaImgUrl = this.processImageUrl(task.result_images.panorama);
                            panoramaImg.src = panoramaImgUrl;
                            console.log('[AI分析] 设置变化检测图像:', panoramaImgUrl);
                            // 添加错误处理
                            panoramaImg.onerror = () => this.handleImageError(panoramaImg, 'panorama', this.currentTaskId);
                        } else if (task.result_images.result) {
                            // 尝试使用result字段作为备选
                            const resultImgUrl = this.processImageUrl(task.result_images.result);
                            panoramaImg.src = resultImgUrl;
                            console.log('[AI分析] 使用result字段设置变化检测图像:', resultImgUrl);
                            panoramaImg.onerror = () => this.handleImageError(panoramaImg, 'panorama', this.currentTaskId);
                        }
                    } else {
                        console.warn('[AI分析] 没有找到结果图像URLs');
                        // 尝试使用默认路径
                        this.setDefaultResultImages(this.currentTaskId);
                    }
                    
                    // 设置分析统计数据 - 使用格式化后的结果
                    // 更新表格内容
                    document.getElementById('changeCategory').textContent = formattedResult.category;
                    
                    // 处理原因显示
                    const reasonElement = document.getElementById('changeReason');
                    if (reasonElement) {
                        // 如果有提取的描述，优先使用描述
                        if (description) {
                            reasonElement.innerHTML = description.replace(/\n/g, '<br>');
                        } else {
                            reasonElement.textContent = formattedResult.reason;
                        }
                    }
                    
                    console.log('[AI分析] 设置分析结果 - 类别:', formattedResult.category, '原因:', formattedResult.reason);
                    
                    // 设置下载链接
                    if (task.result_paths && task.result_paths.result) {
                        const downloadUrl = this.processImageUrl(task.result_paths.result);
                        document.getElementById('downloadResultLink').href = downloadUrl;
                        console.log('[AI分析] 设置下载链接:', downloadUrl);
                    }
                    
                    // 隐藏进度条
                    document.getElementById('analysisProgress').style.display = 'none';
                    console.log('[AI分析] 隐藏进度条');
                    
                    // 任务已完成，停止定时刷新
                    if (this.statusCheckInterval) {
                        clearInterval(this.statusCheckInterval);
                        this.statusCheckInterval = null;
                        console.log('[AI分析] 停止状态轮询');
                    }
                } else if (task.status === 'failed') {
                    // 如果任务已失败，显示错误信息
                    console.error('[AI分析] 任务失败:', task.message);
                    document.getElementById('analysisProgress').style.display = 'block';
                    const progressText = document.querySelector('#analysisProgress .progress-text');
                    const progressBar = document.querySelector('#analysisProgress .progress-bar');
                    
                    progressText.textContent = `分析失败: ${task.message || '未知错误'}`;
                    progressBar.style.width = '100%';
                    progressBar.style.backgroundColor = '#dc3545';
                    
                    if (this.statusCheckInterval) {
                        clearInterval(this.statusCheckInterval);
                        this.statusCheckInterval = null;
                        console.log('[AI分析] 停止状态轮询');
                    }
                }
            }
        } catch (error) {
            this.logError(`/api/ai/task/${this.currentTaskId}`, error);
            // 显示错误信息
            document.getElementById('analysisProgress').style.display = 'block';
            const progressText = document.querySelector('#analysisProgress .progress-text');
            const progressBar = document.querySelector('#analysisProgress .progress-bar');
            
            progressText.textContent = `获取状态失败: ${error.message || '网络错误'}`;
            progressBar.style.width = '100%';
            progressBar.style.backgroundColor = '#dc3545';
        }
    };
    
    // 添加设置默认结果图像方法
    AiAnalysisService.setDefaultResultImages = function(taskId) {
        console.log('[AI分析] 尝试使用默认路径设置结果图像');
        
        const beforeImg = document.getElementById('beforeResultImage');
        const afterImg = document.getElementById('afterResultImage');
        const panoramaImg = document.getElementById('panoramaResultImage');
        
        // 尝试使用默认路径格式
        const basePath = `/static/results/ai/${taskId}`;
        
        // 设置图像并添加错误处理
        beforeImg.src = this.processImageUrl(`${basePath}/before.jpg`);
        beforeImg.onerror = () => this.handleImageError(beforeImg, 'before', taskId);
        
        afterImg.src = this.processImageUrl(`${basePath}/after.jpg`);
        afterImg.onerror = () => this.handleImageError(afterImg, 'after', taskId);
        
        panoramaImg.src = this.processImageUrl(`${basePath}/panorama.jpg`);
        panoramaImg.onerror = () => this.handleImageError(panoramaImg, 'panorama', taskId);
        
        console.log('[AI分析] 已使用默认路径设置结果图像');
    };
    
    // 2. 修复startAnalysis方法，确保正确处理上传响应
    AiAnalysisService.startAnalysis = async function() {
        console.log('[AI分析] 开始分析流程');
        
        function validateForm() {
            const beforeImageInput = document.getElementById('beforeImage');
            const afterImageInput = document.getElementById('afterImage');
            
            if (!beforeImageInput.files || beforeImageInput.files.length === 0) {
                alert('请选择前时相TIFF图像');
                console.error('[AI分析] 表单验证失败：未选择前时相图像');
                return false;
            }
            
            if (!afterImageInput.files || afterImageInput.files.length === 0) {
                alert('请选择后时相TIFF图像');
                console.error('[AI分析] 表单验证失败：未选择后时相图像');
                return false;
            }
            
            console.log('[AI分析] 表单验证通过');
            return true;
        }
        
        function showError(message) {
            const progressText = document.querySelector('#analysisProgress .progress-text');
            const progressBar = document.querySelector('#analysisProgress .progress-bar');
            
            progressText.textContent = message;
            progressBar.style.width = '100%';
            progressBar.style.backgroundColor = '#dc3545';
            console.error('[AI分析] 显示错误:', message);
        }
        
        if (!validateForm()) return;
        
        // 显示进度条
        document.getElementById('analysisProgress').style.display = 'block';
        const progressBar = document.querySelector('#analysisProgress .progress-bar');
        const progressText = document.querySelector('#analysisProgress .progress-text');
        progressBar.style.width = '0%';
        progressText.textContent = '正在上传图像...';
        progressBar.style.backgroundColor = '#4CAF50'; // 重置颜色
        console.log('[AI分析] 显示进度条，准备上传图像');
        
        // 隐藏结果容器
        document.getElementById('analysisResultContainer').style.display = 'none';
        
        // 创建FormData对象
        const formData = new FormData();
        const taskName = document.getElementById('aiTaskName').value;
        const beforeImageFile = document.getElementById('beforeImage').files[0];
        const afterImageFile = document.getElementById('afterImage').files[0];
        
        formData.append('taskName', taskName);
        formData.append('beforeImage', beforeImageFile);
        formData.append('afterImage', afterImageFile);
        
        console.log('[AI分析] 准备上传文件:');
        console.log('[AI分析] 任务名:', taskName);
        console.log('[AI分析] 前时相图像:', beforeImageFile.name, '大小:', beforeImageFile.size, '类型:', beforeImageFile.type);
        console.log('[AI分析] 后时相图像:', afterImageFile.name, '大小:', afterImageFile.size, '类型:', afterImageFile.type);
        
        try {
            // 发送请求
            const requestUrl = '/api/ai/analyze';
            this.logRequest('POST', requestUrl, {
                taskName: taskName,
                beforeImage: `${beforeImageFile.name} (${beforeImageFile.size} bytes)`,
                afterImage: `${afterImageFile.name} (${afterImageFile.size} bytes)`
            });
            
            const response = await $.ajax({
                url: requestUrl,
                type: 'POST',
                data: formData,
                processData: false,
                contentType: false,
                xhrFields: {
                    withCredentials: true
                }
            });
            
            this.logResponse(requestUrl, response);
            
            if (response && response.code === 0) {
                // 请求成功，开始轮询任务状态
                this.currentTaskId = response.data.task_id;
                console.log('[AI分析] 上传成功，任务ID:', this.currentTaskId);
                this.pollTaskStatus(response.data.task_id);
            } else {
                // 请求失败
                showError('上传失败: ' + response.message);
            }
        } catch (error) {
            this.logError('/api/ai/analyze', error);
            showError('上传失败: ' + (error.message || '网络错误'));
        }
    };
    
    // 3. 添加轮询任务状态方法
    AiAnalysisService.pollTaskStatus = function(taskId) {
        // 保存当前任务ID
        this.currentTaskId = taskId;
        console.log('[AI分析] 开始轮询任务状态，任务ID:', taskId);
        
        // 清除之前的轮询
        if (this.statusCheckInterval) {
            clearInterval(this.statusCheckInterval);
            console.log('[AI分析] 清除之前的轮询定时器');
        }
        
        const self = this; // 保存this引用
        const pollInterval = setInterval(() => {
            if (!self.currentTaskId) {
                clearInterval(pollInterval);
                console.log('[AI分析] 任务ID为空，停止轮询');
                return;
            }
            
            const requestUrl = `/api/ai/task/${taskId}`;
            self.logRequest('GET', requestUrl);
            
            $.ajax({
                url: requestUrl,
                type: 'GET',
                xhrFields: {
                    withCredentials: true
                }
            })
            .then(response => {
                self.logResponse(requestUrl, response);
                
                if (response.code === 0) {
                    const task = response.data;
                    
                    // 记录详细的任务状态信息
                    console.log('[AI分析] 任务详情:', JSON.stringify({
                        task_id: task.id || task.task_id,
                        status: task.status,
                        progress: task.progress,
                        message: task.message,
                        odm_task_id: task.odm_task_id,
                        odm_status: task.odm_status
                    }));
                    
                    // 更新进度条
                    const progressBar = document.querySelector('#analysisProgress .progress-bar');
                    const progressText = document.querySelector('#analysisProgress .progress-text');
                    progressBar.style.width = `${task.progress}%`;
                    progressText.textContent = task.message;
                    
                    // 任务完成或失败
                    if (task.status === 'completed') {
                        console.log('[AI分析] 任务已完成，停止轮询');
                        clearInterval(pollInterval);
                        self.updateAnalysisResult();
                    } else if (task.status === 'failed') {
                        console.log('[AI分析] 任务已失败，停止轮询');
                        clearInterval(pollInterval);
                        progressText.textContent = '分析失败: ' + task.message;
                        progressBar.style.width = '100%';
                        progressBar.style.backgroundColor = '#dc3545';
                    }
                } else {
                    console.error('[AI分析] 获取任务状态失败:', response.message);
                    clearInterval(pollInterval);
                    const progressText = document.querySelector('#analysisProgress .progress-text');
                    progressText.textContent = '获取任务状态失败: ' + response.message;
                }
            })
            .catch(error => {
                self.logError(requestUrl, error);
                // 出错时不立即停止轮询，继续尝试
            });
        }, 2000); // 每2秒轮询一次
        
        // 保存轮询间隔ID
        this.statusCheckInterval = pollInterval;
        console.log('[AI分析] 设置轮询定时器，间隔2秒');
    };
    
    console.log('[AI分析] AI分析功能修复已应用');
}); 