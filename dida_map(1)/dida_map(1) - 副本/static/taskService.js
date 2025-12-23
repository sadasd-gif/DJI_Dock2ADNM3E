/**
 * 图斑任务服务
 * 处理图斑任务的获取和展示
 */

class TaskService {
    constructor() {
        this.apiBaseUrl = 'http://localhost:8080';
        this.selectedTasks = new Map(); // 使用Map存储选中的任务（key: taskId, value: taskData）
        console.log('TaskService初始化完成，API基础URL:', this.apiBaseUrl);
    }

    /**
     * 切换任务选中状态
     * @param {string} taskId 任务ID
     * @param {Object} taskData 任务数据
     */
    toggleTaskSelection(taskId, taskData) {
        if (this.selectedTasks.has(taskId)) {
            this.selectedTasks.delete(taskId);
            console.log('取消选中任务:', taskId);
        } else {
            this.selectedTasks.set(taskId, taskData);
            console.log('选中任务:', taskId, taskData);
        }
        this.updateBatchButtonState();
        console.log('当前选中任务数:', this.selectedTasks.size);
    }

    /**
     * 全选/取消全选
     * @param {boolean} checked 是否选中
     * @param {Array} tasks 任务列表
     */
    toggleAllTasks(checked, tasks) {
        if (checked) {
            tasks.forEach(task => {
                this.selectedTasks.set(task.id, task);
            });
        } else {
            this.selectedTasks.clear();
        }
        
        // 更新所有复选框状态
        document.querySelectorAll('.task-checkbox').forEach(checkbox => {
            checkbox.checked = checked;
        });
        
        this.updateBatchButtonState();
        console.log('全选状态:', checked, '选中任务数:', this.selectedTasks.size);
    }

    /**
     * 更新批量操作按钮状态
     */
    updateBatchButtonState() {
        const batchBtn = document.getElementById('batchGenerateRouteBtn');
        if (batchBtn) {
            batchBtn.disabled = this.selectedTasks.size === 0;
            batchBtn.textContent = `生成航线 (${this.selectedTasks.size}个图斑)`;
        }
    }

    /**
     * 获取选中的任务列表
     * @returns {Array} 选中的任务数组
     */
    getSelectedTasks() {
        return Array.from(this.selectedTasks.values());
    }

    /**
     * 清空选中状态
     */
    clearSelection() {
        this.selectedTasks.clear();
        document.querySelectorAll('.task-checkbox').forEach(checkbox => {
            checkbox.checked = false;
        });
        this.updateBatchButtonState();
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
            
            const url = `${this.apiBaseUrl}/api/task/query`;
            const requestBody = {
                district: filters.district || '',
                operator: filters.operator || '',
                page: page,
                pageSize: pageSize
            };
            
            console.log(`🔍 TaskService.getTaskList - 请求URL: ${url}`);
            console.log(`🔍 TaskService.getTaskList - 请求体:`, requestBody);
            console.log(`🔍 TaskService.getTaskList - operator值: '${requestBody.operator}', 长度: ${requestBody.operator.length}`);
            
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
            <div style="margin-bottom: 15px; display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <label style="display: inline-flex; align-items: center; cursor: pointer;">
                        <input type="checkbox" id="selectAllTasks" style="margin-right: 8px; width: 18px; height: 18px; cursor: pointer;">
                        <span style="font-weight: bold;">全选</span>
                    </label>
                    <span id="selectedCount" style="margin-left: 15px; color: #666;">已选中: 0 个</span>
                </div>
                <button id="batchGenerateRouteBtn" class="btn" style="background-color: #FF9800;" disabled>
                    生成航线 (0个图斑)
                </button>
            </div>
            <table class="route-table">
                <thead>
                    <tr>
                        <th style="width: 50px;">选择</th>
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
            const isLocalShp = task.is_local_shp || false;
            const shpFile = task.shp_file || '';
            
            // 添加调试信息
            console.log(`Task ${task.index}: tbbsm=${tbbsm}, xzqdm=${xzqdm}, is_local_shp=${isLocalShp}, shp_file=${shpFile}, task data:`, task);
            
            // 创建任务数据的JSON字符串（用于存储在checkbox的data属性中）
            const taskDataJson = JSON.stringify({
                id: task.id,
                spot_code: task.spot_code,
                tbbsm: tbbsm,
                xzqdm: xzqdm,
                district: task.district,
                operators: task.operators,
                is_local_shp: isLocalShp,
                shp_file: shpFile
            }).replace(/"/g, '&quot;');
            
            // 如果是本地SHP数据,添加特殊样式
            const rowStyle = isLocalShp ? 'background-color: #e3f2fd;' : '';
            const buttonText = isLocalShp ? '生成航线(本地SHP)' : '提取航点';
            const buttonStyle = isLocalShp ? 'background-color: #2196F3;' : '';
            
            html += `
                <tr style="${rowStyle}">
                    <td style="text-align: center;">
                        <input type="checkbox" class="task-checkbox"
                               data-task-id="${task.id}"
                               data-task='${taskDataJson}'
                               style="width: 18px; height: 18px; cursor: pointer;">
                    </td>
                    <td>${task.index || '-'}</td>
                    <td>${task.spot_code || '-'}${isLocalShp ? ' 🏠' : ''}</td>
                    <td>${task.district || '-'}</td>
                    <td>${task.operators || '-'}</td>
                    <td>${task.createTime || '-'}</td>
                    <td>${this._getStatusText(task.status)}</td>
                    <td>
                        <button class="extract-waypoints-btn"
                                style="${buttonStyle}"
                                data-task-id="${task.id}"
                                data-spot-code="${task.spot_code}"
                                data-tbbsm="${tbbsm}"
                                data-xzqdm="${xzqdm}"
                                data-is-local-shp="${isLocalShp}"
                                data-shp-file="${shpFile}"
                                class="extract-waypoints-btn">${buttonText}</button>
                    </td>
                </tr>
            `;
        });

        html += `
                </tbody>
            </table>
        `;

        console.log('TaskService.formatTasksToHtml - 格式化完成，生成表格');
        
        // 延迟绑定事件（等待DOM渲染完成）
        setTimeout(() => this.bindCheckboxEvents(tasks), 100);
        
        return html;
    }

    /**
     * 绑定复选框事件
     * @param {Array} tasks 任务列表
     */
    bindCheckboxEvents(tasks) {
        // 绑定全选复选框
        const selectAllCheckbox = document.getElementById('selectAllTasks');
        if (selectAllCheckbox) {
            selectAllCheckbox.addEventListener('change', (e) => {
                this.toggleAllTasks(e.target.checked, tasks);
            });
        }

        // 绑定单个任务复选框
        document.querySelectorAll('.task-checkbox').forEach(checkbox => {
            checkbox.addEventListener('change', (e) => {
                const taskData = JSON.parse(e.target.getAttribute('data-task').replace(/&quot;/g, '"'));
                this.toggleTaskSelection(taskData.id, taskData);
                
                // 更新选中计数显示
                const selectedCount = document.getElementById('selectedCount');
                if (selectedCount) {
                    selectedCount.textContent = `已选中: ${this.selectedTasks.size} 个`;
                }
                
                // 更新全选复选框状态
                if (selectAllCheckbox) {
                    const allCheckboxes = document.querySelectorAll('.task-checkbox');
                    const checkedCount = document.querySelectorAll('.task-checkbox:checked').length;
                    selectAllCheckbox.checked = checkedCount === allCheckboxes.length && checkedCount > 0;
                }
            });
        });

        // 绑定提取航点按钮
        document.querySelectorAll('.extract-waypoints-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                const btn = e.target;
                const taskId = btn.getAttribute('data-task-id');
                const spotCode = btn.getAttribute('data-spot-code');
                const tbbsm = btn.getAttribute('data-tbbsm');
                const xzqdm = btn.getAttribute('data-xzqdm');
                const isLocalShp = btn.getAttribute('data-is-local-shp') === 'true';
                const shpFile = btn.getAttribute('data-shp-file');
                
                console.log('按钮点击参数:', { taskId, spotCode, tbbsm, xzqdm, isLocalShp, shpFile });
                
                if (window.waypointExtractor) {
                    window.waypointExtractor.extractWaypoints(taskId, spotCode, tbbsm, xzqdm, isLocalShp, shpFile);
                }
            });
        });

        // 绑定批量生成航线按钮
        const batchBtn = document.getElementById('batchGenerateRouteBtn');
        if (batchBtn) {
            batchBtn.addEventListener('click', () => {
                this.batchGenerateRoute();
            });
        }

        console.log('复选框事件绑定完成');
    }

    /**
     * 批量生成航线
     */
    async batchGenerateRoute() {
        const selectedTasks = this.getSelectedTasks();
        
        if (selectedTasks.length === 0) {
            alert('请先选择要生成航线的图斑任务');
            return;
        }

        console.log('开始批量生成航线，选中任务数:', selectedTasks.length);
        console.log('选中的任务:', selectedTasks);
        
        // 调试信息
        console.log('🔍 检查 window.waypointExtractor:', window.waypointExtractor);
        console.log('🔍 检查 window.waypointExtractor.batchShowPolygons:', window.waypointExtractor ? window.waypointExtractor.batchShowPolygons : 'waypointExtractor不存在');

        // 调用waypointExtractor的批量显示方法
        if (window.waypointExtractor && window.waypointExtractor.batchShowPolygons) {
            await window.waypointExtractor.batchShowPolygons(selectedTasks);
        } else {
            alert('批量显示功能未就绪，请刷新页面后重试');
        }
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
}

// 创建全局实例
window.taskService = new TaskService();