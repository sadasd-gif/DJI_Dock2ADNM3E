// ODM处理服务模块
console.log('ODM处理服务模块已加载');

// ODM处理服务模块
const odmProcessingService = {
    // 上传图片并创建ODM任务
    uploadImages: function(taskName, files) {
        console.log('上传图片并创建ODM任务:', taskName, '文件数量:', files.length);
        
        return new Promise((resolve, reject) => {
            // 创建FormData对象
            const formData = new FormData();
            
            // 添加任务名称
            formData.append('taskName', taskName);
            
            // 添加文件
            for (let i = 0; i < files.length; i++) {
                formData.append('files', files[i]);
                console.log(`添加文件 ${i+1}/${files.length}: ${files[i].name}, 大小: ${files[i].size} 字节`);
            }
            
            console.log('准备发AJAX', formData);
            console.log('开始发送上传请求...');
            
            // 使用原生 fetch API 代替 $.ajax，以获得更明确的错误信息
            fetch('http://localhost:8080/api/odm/upload', {
                method: 'POST',
                body: formData,
                credentials: 'include' // 等同于 withCredentials: true
            })
            .then(response => {
                // 如果HTTP响应状态码不是2xx，则也认为是错误
                if (!response.ok) {
                    // 尝试读取响应体文本以获得更详细的错误信息
                    return response.text().then(text => {
                        throw new Error(`HTTP 错误! 状态: ${response.status}, 信息: ${text}`);
                    });
                }
                return response.json(); // 假设服务器总是返回JSON
            })
            .then(data => {
                // 请求成功并得到JSON数据
                console.log('上传成功，服务器响应:', data);
                if (data && data.code === 0 && data.data && data.data.task_id) {
                    console.log('成功解析任务ID:', data.data.task_id);
                    resolve(data);
                } else {
                    console.error('响应格式不正确:', data);
                    reject(new Error('服务器响应格式不正确: ' + (data.message || '未知错误')));
                }
            })
            .catch(error => {
                // 网络错误或上面抛出的错误会在这里被捕获
                console.error('上传失败:', error);
                reject(error);
            });
        });
    },
    
    // 获取任务状态
    getTaskStatus: function(taskId) {
        console.log('获取任务状态:', taskId);
        
        // 使用 fetch API 替换 $.ajax
        return fetch(`http://localhost:8080/api/odm/task/${taskId}`, {
            method: 'GET',
            cache: 'no-cache', // 禁止浏览器缓存此请求
            credentials: 'include'
        })
        .then(response => {
            if (!response.ok) {
                // 对于查询失败的情况（如任务不存在），我们不应该中断轮询，
                // 而是返回一个可识别的空状态，让UI忽略此次更新。
                console.error(`获取任务状态失败，HTTP状态: ${response.status}`);
                return null; // 返回null，UI将忽略此轮询周期
            }
            return response.json();
        })
        .then(data => {
            if (!data) return null; // 如果上一步返回了null，直接传递下去

            console.log('获取任务状态成功，原始响应:', data);
            
            // 严格按照规范：检查 code === 0 和 data.status 是否存在
            if (data && data.code === 0 && data.data && data.data.status) {
                console.log('任务状态解析成功:', data.data.status, '进度:', data.data.progress, '%');
                return data.data; // 只返回核心的data对象
            } else {
                console.warn('响应不符合最终规范，将忽略此轮询:', data);
                return null;
            }
        })
        .catch(error => {
            console.error('获取任务状态的请求失败:', error);
            // 即使网络请求失败，也返回null，让UI能继续轮询
            return null; 
        });
    },
    
    // 下载结果
    downloadResult: function(taskId, resultType = 'orthophoto') {
        console.log('下载结果:', taskId, resultType);
        
        let url;
        switch (resultType) {
            case 'orthophoto':
                url = `http://localhost:8080/static/results/${taskId}/odm_orthophoto.tif`;
                break;
            case 'preview':
                url = `http://localhost:8080/static/results/${taskId}/preview.jpg`;
                break;
            case 'zip':
                url = `http://localhost:8080/api/odm/download/${taskId}?type=zip`;
                break;
            default:
                url = `http://localhost:8080/static/results/${taskId}/odm_orthophoto.tif`;
        }
        
        console.log('打开下载链接:', url);
        // 打开下载链接
        window.open(url, '_blank');
    }
};

// 导出模块
window.odmProcessingService = odmProcessingService;