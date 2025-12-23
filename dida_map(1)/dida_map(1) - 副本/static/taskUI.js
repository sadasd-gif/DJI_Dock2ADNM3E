/**
 * 图斑任务UI
 * 处理图斑任务的UI交互
 */

class TaskUI {
    constructor() {
        this.initElements();
        this.bindEvents();
        this.currentPage = 1;
        this.pageSize = 20;
        this.totalPages = 0;
        this.totalRecords = 0;
    }

    /**
     * 初始化页面元素
     */
    initElements() {
        // 获取任务按钮
        this.getTaskBtn = document.getElementById('getTaskBtn');
        
        // 任务模态框
        this.taskModal = document.getElementById('taskModal');
        this.closeTaskModalBtn = document.getElementById('closeTaskModal');
        
        // 筛选条件
        this.districtSelect = document.getElementById('districtSelect');
        this.operatorInput = document.getElementById('operatorInput');
        this.queryBtn = document.getElementById('queryTasksBtn');
        
        // 结果区域
        this.taskLoader = document.getElementById('taskLoader');
        this.taskResultContainer = document.getElementById('taskResultContainer');
        this.taskResultContent = document.getElementById('taskResultContent');
        this.paginationContainer = document.getElementById('paginationContainer');
        
        // 如果分页容器不存在，创建一个
        if (!this.paginationContainer) {
            this.paginationContainer = document.createElement('div');
            this.paginationContainer.id = 'paginationContainer';
            this.paginationContainer.style.marginTop = '15px';
            this.paginationContainer.style.padding = '10px';
            this.paginationContainer.style.borderTop = '1px solid #eee';
            
            if (this.taskResultContainer) {
                this.taskResultContainer.appendChild(this.paginationContainer);
            }
        }
        
        // 创建任务详情模态框
        this.createTaskDetailsModal();
        
        console.log('TaskUI初始化完成，分页容器:', this.paginationContainer);
    }

    /**
     * 创建任务详情模态框
     */
    createTaskDetailsModal() {
        // 检查是否已存在
        if (document.getElementById('taskDetailsModal')) {
            return;
        }
        
        // 创建模态框HTML
        const modalHtml = `
            <div id="taskDetailsModal" class="modal">
                <div class="modal-content large-modal">
                    <div class="modal-header">
                        <h2>图斑任务详情</h2>
                        <span id="closeTaskDetailsModal" class="close">&times;</span>
                    </div>
                    <div class="modal-body">
                        <div id="taskDetailsLoader" class="loader" style="display: none;"></div>
                        <div id="taskDetailsContent"></div>
                    </div>
                </div>
            </div>
        `;
        
        // 添加到文档
        const modalContainer = document.createElement('div');
        modalContainer.innerHTML = modalHtml;
        document.body.appendChild(modalContainer.firstElementChild);
        
        // 绑定关闭按钮事件
        document.getElementById('closeTaskDetailsModal').addEventListener('click', () => {
            document.getElementById('taskDetailsModal').style.display = 'none';
        });
        
        // 点击模态框外部关闭
        const detailsModal = document.getElementById('taskDetailsModal');
        window.addEventListener('click', (event) => {
            if (event.target === detailsModal) {
                detailsModal.style.display = 'none';
            }
        });
    }

    /**
     * 绑定事件处理函数
     */
    bindEvents() {
        if (this.getTaskBtn) {
            this.getTaskBtn.addEventListener('click', () => this.openTaskModal());
        }
        
        if (this.closeTaskModalBtn) {
            this.closeTaskModalBtn.addEventListener('click', () => this.closeTaskModal());
        }
        
        if (this.queryBtn) {
            this.queryBtn.addEventListener('click', () => {
                this.currentPage = 1; // 重置为第一页
                this.queryTasks();
            });
        }

        // 点击模态框外部关闭
        window.addEventListener('click', (event) => {
            if (event.target === this.taskModal) {
                this.closeTaskModal();
            }
        });
        
        console.log('TaskUI事件绑定完成');
    }

    /**
     * 打开任务模态框
     */
    openTaskModal() {
        if (this.taskModal) {
            this.taskModal.style.display = 'block';
        }
    }

    /**
     * 关闭任务模态框
     */
    closeTaskModal() {
        if (this.taskModal) {
            this.taskModal.style.display = 'none';
        }
    }

    /**
     * 查询任务数据
     */
    async queryTasks() {
        try {
            console.log(`开始查询任务数据: 页码=${this.currentPage}, 每页记录数=${this.pageSize}`);
            
            this.taskLoader.style.display = 'block';
            this.taskResultContainer.style.display = 'block';
            this.taskResultContent.innerHTML = '';
            
            // 清空分页容器
            if (this.paginationContainer) {
                this.paginationContainer.innerHTML = '';
            } else {
                console.error('分页容器不存在');
                // 如果不存在，创建一个
                this.paginationContainer = document.createElement('div');
                this.paginationContainer.id = 'paginationContainer';
                this.taskResultContainer.appendChild(this.paginationContainer);
            }
            
            const filters = {
                district: this.districtSelect.value,
                operator: this.operatorInput.value
            };
            
            console.log('🔍 前端查询条件:', filters);
            console.log('🔍 作业人员输入框值:', this.operatorInput.value);
            console.log('🔍 作业人员值长度:', this.operatorInput.value.length);
            console.log('🔍 作业人员值编码:', encodeURIComponent(this.operatorInput.value));
            
            try {
                // 直接调用服务获取数据
                const response = await window.taskService.getTaskList(filters, this.currentPage, this.pageSize);
                console.log('API响应数据:', response);
                
                this.taskLoader.style.display = 'none';
                
                if (response && response.success) {
                    // 更新总记录数和总页数
                    this.totalRecords = parseInt(response.total) || 0;
                    this.totalPages = Math.max(1, Math.ceil(this.totalRecords / this.pageSize));
                    
                    console.log(`总记录数: ${this.totalRecords}, 总页数: ${this.totalPages}`);
                    
                    if (response.data && response.data.length > 0) {
                        const tasksHtml = window.taskService.formatTasksToHtml(response.data);
                        this.taskResultContent.innerHTML = tasksHtml;
                        
                        // 添加分页控件 - 即使只有一页也显示
                        this.renderPagination();
                    } else {
                        this.taskResultContent.innerHTML = `<div class="info-message">
                            <p>没有找到匹配的任务数据</p>
                            ${response.message ? `<p>系统消息: ${response.message}</p>` : ''}
                        </div>`;
                        
                        // 即使没有数据也显示分页信息
                        this.renderPagination();
                    }
                } else {
                    this.taskResultContent.innerHTML = `<div class="error-message">
                        <p>查询失败: ${response.message || '未知错误'}</p>
                        ${response.error_code ? `<p>错误代码: ${response.error_code}</p>` : ''}
                        <button class="retry-btn" onclick="window.taskUI.queryTasks()">重试</button>
                    </div>`;
                }
            } catch (fetchError) {
                console.error('获取任务数据失败:', fetchError);
                this.taskLoader.style.display = 'none';
                
                // 检查是否是授权错误
                if (fetchError.status === 401) {
                    this.taskResultContent.innerHTML = `<div class="error-message">
                        <h4>授权错误</h4>
                        <p>访问令牌已过期，系统正在自动获取新的令牌，请稍后再试</p>
                        <p>如果问题持续存在，请联系管理员</p>
                        <button class="retry-btn" onclick="window.taskUI.queryTasks()">重试</button>
                    </div>`;
                } else {
                    this.taskResultContent.innerHTML = `<div class="error-message">
                        <h4>请求错误</h4>
                        <p>${fetchError.message}</p>
                        <p>请检查网络连接或联系管理员</p>
                        <button class="retry-btn" onclick="window.taskUI.queryTasks()">重试</button>
                    </div>`;
                }
            }
        } catch (error) {
            console.error('查询任务数据时发生错误:', error);
            this.taskLoader.style.display = 'none';
            this.taskResultContent.innerHTML = `<div class="error-message">
                <h4>系统错误</h4>
                <p>${error.message}</p>
                <button class="retry-btn" onclick="window.taskUI.queryTasks()">重试</button>
            </div>`;
        }
    }

    /**
     * 渲染分页控件
     */
    renderPagination() {
        console.log(`开始渲染分页控件: 总页数=${this.totalPages}`);
        
        // 创建分页容器
        const pagination = document.createElement('div');
        pagination.className = 'pagination';
        
        // 上一页按钮
        const prevBtn = document.createElement('button');
        prevBtn.innerText = '上一页';
        prevBtn.className = 'pagination-btn';
        prevBtn.disabled = this.currentPage === 1;
        prevBtn.addEventListener('click', () => this.goToPage(this.currentPage - 1));
        pagination.appendChild(prevBtn);
        
        // 页码按钮
        const startPage = Math.max(1, this.currentPage - 2);
        const endPage = Math.min(this.totalPages, startPage + 4);
        
        for (let i = startPage; i <= endPage; i++) {
            const pageBtn = document.createElement('button');
            pageBtn.innerText = i;
            pageBtn.className = i === this.currentPage ? 'pagination-btn active' : 'pagination-btn';
            pageBtn.addEventListener('click', () => this.goToPage(i));
            pagination.appendChild(pageBtn);
        }
        
        // 下一页按钮
        const nextBtn = document.createElement('button');
        nextBtn.innerText = '下一页';
        nextBtn.className = 'pagination-btn';
        nextBtn.disabled = this.currentPage === this.totalPages;
        nextBtn.addEventListener('click', () => this.goToPage(this.currentPage + 1));
        pagination.appendChild(nextBtn);
        
        // 页码信息
        const pageInfo = document.createElement('span');
        pageInfo.className = 'pagination-info';
        pageInfo.innerText = `第 ${this.currentPage} 页，共 ${this.totalPages} 页，总计 ${this.totalRecords} 条记录`;
        pagination.appendChild(pageInfo);
        
        // 清空并添加分页控件
        if (this.paginationContainer) {
            this.paginationContainer.innerHTML = '';
            this.paginationContainer.appendChild(pagination);
            
            // 确保分页容器可见
            this.paginationContainer.style.display = 'block';
            console.log('分页控件已渲染');
        } else {
            console.error('分页容器不存在，无法渲染分页控件');
        }
    }

    /**
     * 跳转到指定页
     * @param {number} page 页码
     */
    goToPage(page) {
        if (page < 1 || page > this.totalPages) {
            return;
        }
        
        console.log(`跳转到第 ${page} 页`);
        this.currentPage = page;
        this.queryTasks();
    }

    /**
     * 查看任务详情
     * @param {string} taskId 任务ID
     * @param {string} spotCode 图斑编码
     */
    viewTaskDetails(taskId, spotCode) {
        console.log('查看任务详情:', taskId, spotCode);
        
        // 获取详情模态框
        const detailsModal = document.getElementById('taskDetailsModal');
        const detailsContent = document.getElementById('taskDetailsContent');
        const detailsLoader = document.getElementById('taskDetailsLoader');
        
        if (!detailsModal || !detailsContent || !detailsLoader) {
            console.error('任务详情模态框元素不存在');
            alert('无法显示任务详情，请刷新页面后重试');
            return;
        }
        
        // 显示加载中
        detailsLoader.style.display = 'block';
        detailsContent.innerHTML = '';
        detailsModal.style.display = 'block';
        
        // 模拟加载详情数据
        setTimeout(() => {
            detailsLoader.style.display = 'none';
            
            // 显示详情内容
            detailsContent.innerHTML = `
                <div class="task-details">
                    <div class="detail-item">
                        <span class="detail-label">图斑编码:</span>
                        <span class="detail-value">${spotCode}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">任务ID:</span>
                        <span class="detail-value">${taskId}</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">状态:</span>
                        <span class="detail-value">待处理</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">创建时间:</span>
                        <span class="detail-value">2025-07-24 13:00:00</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">备注:</span>
                        <span class="detail-value">这里是任务的详细说明，包含更多信息。</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">图斑面积:</span>
                        <span class="detail-value">2500平方米</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">地块类型:</span>
                        <span class="detail-value">农用地</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">所属项目:</span>
                        <span class="detail-value">2025年度变更</span>
                    </div>
                    <div class="detail-item">
                        <span class="detail-label">坐标信息:</span>
                        <span class="detail-value">经度: 114.61723, 纬度: 30.45763</span>
                    </div>
                </div>
                <div class="task-actions">
                    <button class="btn" onclick="window.taskUI.closeTaskDetails()">关闭</button>
                </div>
            `;
        }, 500);
    }
    
    /**
     * 关闭任务详情
     */
    closeTaskDetails() {
        const detailsModal = document.getElementById('taskDetailsModal');
        if (detailsModal) {
            detailsModal.style.display = 'none';
        }
    }
}

// 在DOM加载完成后初始化UI
document.addEventListener('DOMContentLoaded', () => {
    console.log('DOM加载完成，初始化TaskUI');
    window.taskUI = new TaskUI();
});