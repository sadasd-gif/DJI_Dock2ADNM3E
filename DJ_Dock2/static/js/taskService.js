/**
 * 图斑任务服务
 * 处理图斑任务的获取和展示
 */

class TaskService {
    constructor() {
        this.apiBaseUrl = '';  // 使用相对路径
        console.log('TaskService初始化完成，API基础URL:', this.apiBaseUrl);
    }

    /**
     * 获取图斑任务列表
     * @param {Object} filters 筛选条件
     * @param {number} page 页码
     * @param {number} pageSize 每页记录数
     * @returns {Promise<Object>} 任务列表数据
     */
    async getTaskList(filters, page = 1, pageSize = 20) {
        try {
            console.log(`TaskService.getTaskList - 开始获取任务列表: 页码=${page}, 每页记录数=${pageSize}, 筛选条件=`, filters);
            
            const url = `${this.apiBaseUrl}/api/task/query`;  // 更新API路径
            const requestBody = {
                district: filters.district || '',
                operator: filters.operator || '',
                page: page,
                pageSize: pageSize
            };
            
            console.log(`TaskService.getTaskList - 请求URL: ${url}, 请求体:`, requestBody);
            
            const response = await fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestBody)
            });

            console.log(`TaskService.getTaskList - 响应状态码: ${response.status}`);
            
            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }

            const data = await response.json();
            console.log('TaskService.getTaskList - 响应数据:', data);
            
            // 确保总记录数是数字
            if (data && typeof data.total === 'string') {
                data.total = parseInt(data.total);
            }
            
            return data;
        } catch (error) {
            console.error('TaskService.getTaskList - 获取图斑任务失败:', error);
            throw error;
        }
    }

    /**
     * 将任务数据格式化为HTML
     * @param {Array} tasks 任务数据数组
     * @returns {string} HTML字符串
     */
    formatTasksToHtml(tasks) {
        console.log('TaskService.formatTasksToHtml - 开始格式化任务数据:', tasks);
        
        if (!tasks || tasks.length === 0) {
            console.log('TaskService.formatTasksToHtml - 没有任务数据');
            return '<div class="info-message"><p>没有找到匹配的任务数据</p></div>';
        }

        let html = `
            <table class="table table-striped">
                <thead class="table-dark">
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

        tasks.forEach(task => {
            // 确保tbbsm和xzqdm字段存在
            const tbbsm = task.tbbsm || '';
            const xzqdm = task.xzqdm || '';
            
            html += `
                <tr>
                    <td>${task.index || '-'}</td>
                    <td>${task.spot_code || '-'}</td>
                    <td>${task.district || '-'}</td>
                    <td>${task.operators || '-'}</td>
                    <td>${task.createTime || '-'}</td>
                    <td><span class="badge bg-${this._getStatusClass(task.status)}">${this._getStatusText(task.status)}</span></td>
                    <td>
                        <button class="btn btn-sm btn-primary" onclick="window.waypointExtractor.extractWaypoints('${task.id}', '${task.spot_code}', '${tbbsm}', '${xzqdm}')">提取航点</button>
                    </td>
                </tr>
            `;
        });

        html += `
                </tbody>
            </table>
        `;

        console.log('TaskService.formatTasksToHtml - 格式化完成，生成表格');
        return html;
    }

    /**
     * 获取状态文本
     * @param {string} status 状态代码
     * @returns {string} 状态文本
     */
    _getStatusText(status) {
        const statusMap = {
            'pending': '待处理',
            'processing': '处理中',
            'completed': '已完成',
            'failed': '失败'
        };
        return statusMap[status] || status || '未知';
    }

    /**
     * 获取状态样式类
     * @param {string} status 状态代码
     * @returns {string} Bootstrap样式类
     */
    _getStatusClass(status) {
        const statusClassMap = {
            'pending': 'warning',
            'processing': 'info',
            'completed': 'success',
            'failed': 'danger'
        };
        return statusClassMap[status] || 'secondary';
    }
}

// 创建全局实例
window.taskService = new TaskService();