// AI分析服务模块
console.log('AI分析服务模块已加载');

const aiAnalysisService = {
    // 发起大模型分析请求
    startAnalysis: function(taskId, analysisType) {
        console.log('发起大模型分析请求:', taskId, analysisType);
        
        return new Promise((resolve, reject) => {
            const requestData = {
                task_id: taskId,
                analysis_type: analysisType
            };
            
            $.ajax({
                url: 'http://localhost:8080/api/ai/analyze',
                type: 'POST',
                contentType: 'application/json',
                data: JSON.stringify(requestData),
                xhrFields: {
                    withCredentials: true // 启用凭证
                },
                success: function(response) {
                    console.log('AI分析请求已提交:', response);
                    if (response.code === 0 && response.data) {
                        resolve(response.data);
                    } else {
                        reject(new Error(response.message || '分析请求提交失败'));
                    }
                },
                error: function(xhr, status, error) {
                    console.error('AI分析请求提交失败:', error);
                    const errorMsg = (xhr.responseJSON && xhr.responseJSON.message) ? xhr.responseJSON.message : error;
                    reject(new Error(errorMsg || '分析请求提交失败'));
                }
            });
        });
    },
    
    // 获取分析状态
    getAnalysisStatus: function(analysisId) {
        console.log('获取分析状态:', analysisId);
        
        return new Promise((resolve, reject) => {
            $.ajax({
                url: `http://localhost:8080/api/ai/task/${analysisId}`,
                type: 'GET',
                cache: false,
                xhrFields: {
                    withCredentials: true // 启用凭证
                },
                success: function(response) {
                    console.log('获取分析状态成功:', response);
                    if (response.code === 0 && response.data) {
                        resolve(response.data);
                    } else {
                        reject(new Error(response.message || '获取分析状态失败'));
                    }
                },
                error: function(xhr, status, error) {
                    console.error('获取分析状态失败:', error);
                    const errorMsg = (xhr.responseJSON && xhr.responseJSON.message) ? xhr.responseJSON.message : error;
                    reject(new Error(errorMsg || '获取分析状态失败'));
                }
            });
        });
    },
    
    // 获取分析结果
    getAnalysisResult: function(analysisId) {
        console.log('获取分析结果:', analysisId);
        
        return new Promise((resolve, reject) => {
            $.ajax({
                url: `http://localhost:8080/api/ai/result/${analysisId}`,
                type: 'GET',
                cache: false,
                xhrFields: {
                    withCredentials: true // 启用凭证
                },
                success: function(response) {
                    console.log('获取分析结果成功:', response);
                    if (response.code === 0 && response.data) {
                        resolve(response.data);
                    } else {
                        reject(new Error(response.message || '获取分析结果失败'));
                    }
                },
                error: function(xhr, status, error) {
                    console.error('获取分析结果失败:', error);
                    const errorMsg = (xhr.responseJSON && xhr.responseJSON.message) ? xhr.responseJSON.message : error;
                    reject(new Error(errorMsg || '获取分析结果失败'));
                }
            });
        });
    },
    
    // 获取分析结果下载链接
    getDownloadUrl: function(analysisId, format = 'zip') {
        return `http://localhost:8080/api/ai/download/${analysisId}?format=${format}`;
    }
};

window.aiAnalysisService = aiAnalysisService; 