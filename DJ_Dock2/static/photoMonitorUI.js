/**
 * 照片监控UI组件
 * 左侧固定面板，显示实时接收的照片
 */

class PhotoMonitorUI {
    constructor() {
        this.panel = null;
        this.isCollapsed = false;
        this.service = window.photoMonitorService;
        this.init();
    }
    
    /**
     * 初始化UI
     */
    init() {
        this.createPanel();
        this.bindEvents();
        this.registerServiceCallbacks();
    }
    
    /**
     * 创建面板
     */
    createPanel() {
        // 创建主面板
        this.panel = document.createElement('div');
        this.panel.id = 'photoMonitorPanel';
        this.panel.className = 'photo-monitor-panel';
        
        this.panel.innerHTML = `
            <div class="photo-monitor-header">
                <div class="header-left">
                    <span class="header-icon">📸</span>
                    <span class="header-title">照片监控</span>
                    <span class="connection-status" id="connectionStatus">
                        <span class="status-dot"></span>
                        <span class="status-text">未连接</span>
                    </span>
                </div>
                <div class="header-right">
                    <button class="btn-icon" id="btnRefresh" title="刷新">
                        🔄
                    </button>
                    <button class="btn-icon" id="btnClear" title="清空">
                        🗑️
                    </button>
                    <button class="btn-icon" id="btnToggle" title="折叠/展开">
                        ◀
                    </button>
                </div>
            </div>
            
            <div class="photo-monitor-stats" id="photoStats">
                <div class="stat-item">
                    <span class="stat-label">总数:</span>
                    <span class="stat-value" id="statTotal">0</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">已匹配:</span>
                    <span class="stat-value stat-matched" id="statMatched">0</span>
                </div>
                <div class="stat-item">
                    <span class="stat-label">未匹配:</span>
                    <span class="stat-value stat-unmatched" id="statUnmatched">0</span>
                </div>
            </div>
            
            <div class="photo-monitor-content" id="photoContent">
                <div class="empty-state">
                    <div class="empty-icon">📷</div>
                    <div class="empty-text">暂无照片</div>
                    <div class="empty-hint">等待照片上传...</div>
                </div>
            </div>
        `;
        
        document.body.appendChild(this.panel);
        this.addStyles();
    }
    
    /**
     * 添加样式
     */
    addStyles() {
        const style = document.createElement('style');
        style.textContent = `
            .photo-monitor-panel {
                position: fixed;
                left: 10px;
                top: 10px;
                width: 320px;
                max-height: calc(100vh - 20px);
                background: white;
                border-radius: 8px;
                box-shadow: 0 2px 12px rgba(0,0,0,0.15);
                z-index: 1000;
                display: flex;
                flex-direction: column;
                transition: transform 0.3s ease;
            }
            
            .photo-monitor-panel.collapsed {
                transform: translateX(-280px);
            }
            
            .photo-monitor-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                padding: 12px 15px;
                border-bottom: 1px solid #e0e0e0;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border-radius: 8px 8px 0 0;
            }
            
            .header-left {
                display: flex;
                align-items: center;
                gap: 8px;
            }
            
            .header-icon {
                font-size: 20px;
            }
            
            .header-title {
                font-size: 16px;
                font-weight: bold;
            }
            
            .connection-status {
                display: flex;
                align-items: center;
                gap: 5px;
                font-size: 12px;
                padding: 2px 8px;
                background: rgba(255,255,255,0.2);
                border-radius: 12px;
            }
            
            .status-dot {
                width: 8px;
                height: 8px;
                border-radius: 50%;
                background: #ff4444;
                animation: pulse 2s infinite;
            }
            
            .status-dot.connected {
                background: #00ff00;
            }
            
            @keyframes pulse {
                0%, 100% { opacity: 1; }
                50% { opacity: 0.5; }
            }
            
            .header-right {
                display: flex;
                gap: 5px;
            }
            
            .btn-icon {
                background: rgba(255,255,255,0.2);
                border: none;
                color: white;
                width: 28px;
                height: 28px;
                border-radius: 4px;
                cursor: pointer;
                font-size: 14px;
                display: flex;
                align-items: center;
                justify-content: center;
                transition: background 0.2s;
            }
            
            .btn-icon:hover {
                background: rgba(255,255,255,0.3);
            }
            
            .photo-monitor-stats {
                display: flex;
                justify-content: space-around;
                padding: 10px;
                background: #f5f5f5;
                border-bottom: 1px solid #e0e0e0;
            }
            
            .stat-item {
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 2px;
            }
            
            .stat-label {
                font-size: 11px;
                color: #666;
            }
            
            .stat-value {
                font-size: 18px;
                font-weight: bold;
                color: #333;
            }
            
            .stat-matched {
                color: #4CAF50;
            }
            
            .stat-unmatched {
                color: #ff9800;
            }
            
            .photo-monitor-content {
                flex: 1;
                overflow-y: auto;
                padding: 10px;
            }
            
            .empty-state {
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                height: 200px;
                color: #999;
            }
            
            .empty-icon {
                font-size: 48px;
                margin-bottom: 10px;
                opacity: 0.5;
            }
            
            .empty-text {
                font-size: 16px;
                margin-bottom: 5px;
            }
            
            .empty-hint {
                font-size: 12px;
            }
            
            .photo-group {
                margin-bottom: 15px;
            }
            
            .photo-group-header {
                display: flex;
                align-items: center;
                gap: 8px;
                padding: 8px;
                background: #f0f0f0;
                border-radius: 4px;
                margin-bottom: 8px;
                cursor: pointer;
                user-select: none;
            }
            
            .photo-group-header:hover {
                background: #e8e8e8;
            }
            
            .group-icon {
                font-size: 16px;
            }
            
            .group-title {
                flex: 1;
                font-weight: bold;
                font-size: 13px;
            }
            
            .group-count {
                background: #667eea;
                color: white;
                padding: 2px 8px;
                border-radius: 10px;
                font-size: 11px;
            }
            
            .group-toggle {
                font-size: 12px;
                transition: transform 0.2s;
            }
            
            .group-toggle.collapsed {
                transform: rotate(-90deg);
            }
            
            .photo-list {
                display: grid;
                grid-template-columns: repeat(2, 1fr);
                gap: 8px;
            }
            
            .photo-list.collapsed {
                display: none;
            }
            
            .photo-item {
                position: relative;
                background: white;
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                overflow: hidden;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
            }
            
            .photo-item:hover {
                transform: translateY(-2px);
                box-shadow: 0 4px 8px rgba(0,0,0,0.1);
            }
            
            .photo-item.matched {
                border-color: #4CAF50;
            }
            
            .photo-item.unmatched {
                border-color: #ff9800;
            }
            
            .photo-thumbnail {
                width: 100%;
                height: 100px;
                object-fit: cover;
                background: #f5f5f5;
            }
            
            .photo-info {
                padding: 6px;
                font-size: 11px;
            }
            
            .photo-filename {
                font-weight: bold;
                margin-bottom: 3px;
                overflow: hidden;
                text-overflow: ellipsis;
                white-space: nowrap;
            }
            
            .photo-meta {
                color: #666;
                display: flex;
                flex-direction: column;
                gap: 2px;
            }
            
            .photo-badge {
                position: absolute;
                top: 5px;
                right: 5px;
                background: rgba(0,0,0,0.7);
                color: white;
                padding: 2px 6px;
                border-radius: 3px;
                font-size: 10px;
            }
            
            .photo-badge.matched {
                background: #4CAF50;
            }
            
            .photo-badge.unmatched {
                background: #ff9800;
            }
            
            /* 滚动条样式 */
            .photo-monitor-content::-webkit-scrollbar {
                width: 6px;
            }
            
            .photo-monitor-content::-webkit-scrollbar-track {
                background: #f1f1f1;
            }
            
            .photo-monitor-content::-webkit-scrollbar-thumb {
                background: #888;
                border-radius: 3px;
            }
            
            .photo-monitor-content::-webkit-scrollbar-thumb:hover {
                background: #555;
            }
        `;
        document.head.appendChild(style);
    }
    
    /**
     * 绑定事件
     */
    bindEvents() {
        // 折叠/展开按钮
        document.getElementById('btnToggle').addEventListener('click', () => {
            this.togglePanel();
        });
        
        // 刷新按钮
        document.getElementById('btnRefresh').addEventListener('click', () => {
            this.refresh();
        });
        
        // 清空按钮
        document.getElementById('btnClear').addEventListener('click', () => {
            if (confirm('确定要清空所有照片记录吗？')) {
                this.clear();
            }
        });
    }
    
    /**
     * 注册服务回调
     */
    registerServiceCallbacks() {
        // 照片上传回调
        this.service.on('onPhotoUploaded', (photo) => {
            this.addPhoto(photo);
            this.updateStats();
        });
        
        // 连接状态回调
        this.service.on('onConnected', () => {
            this.updateConnectionStatus(true);
        });
        
        this.service.on('onDisconnected', () => {
            this.updateConnectionStatus(false);
        });
    }
    
    /**
     * 更新连接状态
     */
    updateConnectionStatus(connected) {
        const statusDot = document.querySelector('.status-dot');
        const statusText = document.querySelector('.status-text');
        
        if (connected) {
            statusDot.classList.add('connected');
            statusText.textContent = '已连接';
        } else {
            statusDot.classList.remove('connected');
            statusText.textContent = '未连接';
        }
    }
    
    /**
     * 更新统计信息
     */
    updateStats() {
        const stats = this.service.getStats();
        document.getElementById('statTotal').textContent = stats.total;
        document.getElementById('statMatched').textContent = stats.matched;
        document.getElementById('statUnmatched').textContent = stats.unmatched;
    }
    
    /**
     * 添加照片到UI
     */
    addPhoto(photo) {
        const content = document.getElementById('photoContent');
        
        // 移除空状态
        const emptyState = content.querySelector('.empty-state');
        if (emptyState) {
            emptyState.remove();
        }
        
        // 按图斑分组显示 (使用spot_code)
        if (photo.matched && photo.spot_code) {
            this.addPhotoToGroup(photo);
        } else {
            this.addPhotoToUnmatched(photo);
        }
    }
    
    /**
     * 添加照片到图斑分组
     */
    addPhotoToGroup(photo) {
        const content = document.getElementById('photoContent');
        const spotCode = photo.spot_code;  // 使用spot_code
        let group = content.querySelector(`[data-spot-code="${spotCode}"]`);
        
        // 如果分组不存在，创建新分组
        if (!group) {
            group = this.createPhotoGroup(spotCode, photo.cluster_id);
            content.insertBefore(group, content.firstChild);
        }
        
        // 添加照片到分组
        const photoList = group.querySelector('.photo-list');
        const photoItem = this.createPhotoItem(photo);
        photoList.appendChild(photoItem);
        
        // 更新分组计数
        const count = group.querySelector('.group-count');
        count.textContent = photoList.children.length;
    }
    
    /**
     * 创建照片分组
     */
    createPhotoGroup(spotCode, clusterId) {
        const group = document.createElement('div');
        group.className = 'photo-group';
        group.setAttribute('data-spot-code', spotCode);  // 使用spot_code
        
        group.innerHTML = `
            <div class="photo-group-header">
                <span class="group-icon">📁</span>
                <span class="group-title">${spotCode}</span>
                <span class="group-count">0</span>
                <span class="group-toggle">▼</span>
            </div>
            <div class="photo-list"></div>
        `;
        
        // 绑定折叠事件
        const header = group.querySelector('.photo-group-header');
        const photoList = group.querySelector('.photo-list');
        const toggle = group.querySelector('.group-toggle');
        
        header.addEventListener('click', () => {
            photoList.classList.toggle('collapsed');
            toggle.classList.toggle('collapsed');
        });
        
        return group;
    }
    
    /**
     * 创建照片项
     */
    createPhotoItem(photo) {
        const item = document.createElement('div');
        item.className = `photo-item ${photo.matched ? 'matched' : 'unmatched'}`;
        
        // 使用相对路径，自动适配当前服务器地址和端口
        const thumbnailUrl = photo.url;
        const badgeText = photo.matched ? `航点${photo.waypoint_index}` : '未匹配';
        const badgeClass = photo.matched ? 'matched' : 'unmatched';
        
        item.innerHTML = `
            <img class="photo-thumbnail" src="${thumbnailUrl}" alt="${photo.filename}" 
                 onerror="this.src='data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22100%22 height=%22100%22><rect fill=%22%23ddd%22 width=%22100%22 height=%22100%22/><text x=%2250%%22 y=%2250%%22 text-anchor=%22middle%22 dy=%22.3em%22 fill=%22%23999%22>📷</text></svg>'">
            <div class="photo-badge ${badgeClass}">${badgeText}</div>
            <div class="photo-info">
                <div class="photo-filename" title="${photo.filename}">${photo.filename}</div>
                <div class="photo-meta">
                    ${photo.matched ? `<div>距离: ${photo.distance?.toFixed(1)}m</div>` : ''}
                    ${photo.gps ? `<div>GPS: ${photo.gps.latitude?.toFixed(6)}, ${photo.gps.longitude?.toFixed(6)}</div>` : ''}
                </div>
            </div>
        `;
        
        // 点击查看大图
        item.addEventListener('click', () => {
            this.showPhotoModal(photo);
        });
        
        return item;
    }
    
    /**
     * 添加未匹配照片
     */
    addPhotoToUnmatched(photo) {
        // 类似addPhotoToGroup，但使用"未匹配"分组
        const content = document.getElementById('photoContent');
        let group = content.querySelector('[data-spot-code="unmatched"]');
        
        if (!group) {
            group = this.createPhotoGroup('未匹配照片', 'unmatched');
            content.appendChild(group);
        }
        
        const photoList = group.querySelector('.photo-list');
        const photoItem = this.createPhotoItem(photo);
        photoList.appendChild(photoItem);
        
        const count = group.querySelector('.group-count');
        count.textContent = photoList.children.length;
    }
    
    /**
     * 显示照片大图模态框
     */
    showPhotoModal(photo) {
        // 创建模态框
        const modal = document.createElement('div');
        modal.className = 'photo-modal';
        modal.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.9);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
            cursor: pointer;
        `;
        
        const img = document.createElement('img');
        // 使用相对路径，自动适配当前服务器地址和端口
        img.src = photo.url;
        img.style.cssText = `
            max-width: 90%;
            max-height: 90%;
            object-fit: contain;
        `;
        
        modal.appendChild(img);
        document.body.appendChild(modal);
        
        // 点击关闭
        modal.addEventListener('click', () => {
            modal.remove();
        });
    }
    
    /**
     * 折叠/展开面板
     */
    togglePanel() {
        this.isCollapsed = !this.isCollapsed;
        this.panel.classList.toggle('collapsed');
        
        const btnToggle = document.getElementById('btnToggle');
        btnToggle.textContent = this.isCollapsed ? '▶' : '◀';
    }
    
    /**
     * 刷新
     */
    refresh() {
        this.clear();
        this.updateStats();
        console.log('🔄 照片监控面板已刷新');
    }
    
    /**
     * 清空
     */
    clear() {
        const content = document.getElementById('photoContent');
        content.innerHTML = `
            <div class="empty-state">
                <div class="empty-icon">📷</div>
                <div class="empty-text">暂无照片</div>
                <div class="empty-hint">等待照片上传...</div>
            </div>
        `;
        
        this.service.clearPhotos();
        this.updateStats();
        console.log('🗑️ 照片监控面板已清空');
    }
}

// 页面加载时初始化
document.addEventListener('DOMContentLoaded', () => {
    console.log('🚀 照片监控UI初始化');
    window.photoMonitorUI = new PhotoMonitorUI();
});