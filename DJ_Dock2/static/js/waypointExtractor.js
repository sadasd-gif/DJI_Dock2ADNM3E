/**
 * 航点提取器
 * 负责提取图斑航点、计算最小外包矩形、生成航线
 */

class WaypointExtractor {
    constructor() {
        this.apiBaseUrl = '';  // 使用相对路径
        console.log('WaypointExtractor初始化完成，API基础URL:', this.apiBaseUrl);
    }

    /**
     * 提取航点
     * @param {string} taskId 任务ID
     * @param {string} spotCode 图斑编码
     * @param {string} tbbsm 图斑标识码
     * @param {string} xzqdm 行政区代码
     */
    async extractWaypoints(taskId, spotCode, tbbsm, xzqdm) {
        try {
            console.log(`提取航点: taskId=${taskId}, spotCode=${spotCode}, tbbsm=${tbbsm}, xzqdm=${xzqdm}`);
            
            // 显示进度提示
            this.showProgress('正在提取航点...');
            
            const url = `${this.apiBaseUrl}/api/waypoint/extract`;
            const requestBody = {
                taskId: taskId,
                spotCode: spotCode,
                tbbsm: tbbsm,
                xzqdm: xzqdm
            };
            
            console.log(`请求URL: ${url}, 请求体:`, requestBody);
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestBody)
            });

            console.log(`航点提取响应状态码: ${response.status}`);
            
            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }

            const data = await response.json();
            console.log('航点提取响应数据:', data);
            
            this.hideProgress();
            
            if (data && data.success) {
                if (data.data && data.data.rings) {
                    // 计算最小外包矩形
                    await this.calculateMBR(data.data.rings, taskId, spotCode);
                } else {
                    this.showError('航点数据为空');
                }
            } else {
                this.showError(data.message || '提取航点失败');
            }
        } catch (error) {
            console.error('提取航点失败:', error);
            this.hideProgress();
            this.showError(`提取航点失败: ${error.message}`);
        }
    }

    /**
     * 计算最小外包矩形
     * @param {string} ringsData 航点数据
     * @param {string} taskId 任务ID
     * @param {string} spotCode 图斑编码
     */
    async calculateMBR(ringsData, taskId, spotCode) {
        try {
            console.log('计算最小外包矩形:', ringsData);
            
            this.showProgress('正在计算最小外包矩形...');
            
            const url = `${this.apiBaseUrl}/api/waypoint/calculate_mbr`;
            const requestBody = {
                rings: ringsData
            };
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestBody)
            });

            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }

            const data = await response.json();
            console.log('MBR计算响应数据:', data);
            
            if (data && data.success) {
                // 生成航线
                await this.generateRoute(data.data, taskId, spotCode);
            } else {
                this.hideProgress();
                this.showError(data.message || '计算最小外包矩形失败');
            }
        } catch (error) {
            console.error('计算最小外包矩形失败:', error);
            this.hideProgress();
            this.showError(`计算最小外包矩形失败: ${error.message}`);
        }
    }

    /**
     * 生成航线
     * @param {Object} mbrData MBR数据
     * @param {string} taskId 任务ID
     * @param {string} spotCode 图斑编码
     */
    async generateRoute(mbrData, taskId, spotCode) {
        try {
            console.log('生成航线:', mbrData);
            
            this.showProgress('正在生成航线...');
            
            const url = `${this.apiBaseUrl}/api/waypoint/generate_route`;
            const requestBody = {
                mbr: mbrData,
                route_name: `图斑航线-${spotCode}`
            };
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestBody)
            });

            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }

            const data = await response.json();
            console.log('航线生成响应数据:', data);
            
            this.hideProgress();
            
            if (data && data.success) {
                this.showSuccess('航线生成成功！', data.data);
            } else {
                this.showError(data.message || '生成航线失败');
            }
        } catch (error) {
            console.error('生成航线失败:', error);
            this.hideProgress();
            this.showError(`生成航线失败: ${error.message}`);
        }
    }

    /**
     * 显示进度提示
     * @param {string} message 提示消息
     */
    showProgress(message) {
        // 创建或显示进度提示
        let progressModal = document.getElementById('waypointProgressModal');
        if (!progressModal) {
            progressModal = this.createProgressModal();
        }
        
        const messageElement = progressModal.querySelector('.progress-message');
        if (messageElement) {
            messageElement.textContent = message;
        }
        
        progressModal.style.display = 'block';
    }

    /**
     * 隐藏进度提示
     */
    hideProgress() {
        const progressModal = document.getElementById('waypointProgressModal');
        if (progressModal) {
            progressModal.style.display = 'none';
        }
    }

    /**
     * 显示错误信息
     * @param {string} message 错误消息
     */
    showError(message) {
        alert(`错误: ${message}`);
    }

    /**
     * 显示成功信息
     * @param {string} message 成功消息
     * @param {Object} data 数据
     */
    showSuccess(message, data) {
        let successMessage = message;
        if (data && data.kmz_file) {
            successMessage += `\n\nKMZ文件: ${data.kmz_file.name}`;
            successMessage += `\n下载链接: ${data.kmz_file.url}`;
        }
        
        if (data && data.qr_codes && data.qr_codes.length > 0) {
            successMessage += `\n\n已生成 ${data.qr_codes.length} 个导航二维码`;
        }
        
        alert(successMessage);
        
        // 如果有KMZ文件，可以自动下载
        if (data && data.kmz_file && data.kmz_file.url) {
            const confirmed = confirm('是否立即下载KMZ文件？');
            if (confirmed) {
                const link = document.createElement('a');
                link.href = data.kmz_file.url;
                link.download = data.kmz_file.name;
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
            }
        }
    }

    /**
     * 创建进度提示模态框
     */
    createProgressModal() {
        const modalHtml = `
            <div id="waypointProgressModal" class="modal" style="display: none;">
                <div class="modal-dialog modal-dialog-centered">
                    <div class="modal-content">
                        <div class="modal-body text-center">
                            <div class="spinner-border text-primary mb-3" role="status">
                                <span class="visually-hidden">Loading...</span>
                            </div>
                            <p class="progress-message">正在处理...</p>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        const modalContainer = document.createElement('div');
        modalContainer.innerHTML = modalHtml;
        document.body.appendChild(modalContainer.firstElementChild);
        
        return document.getElementById('waypointProgressModal');
    }
}

// 创建全局实例
window.waypointExtractor = new WaypointExtractor();