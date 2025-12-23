/**
 * 照片监控服务
 * 通过WebSocket接收照片上传通知
 */

class PhotoMonitorService {
    constructor() {
        this.ws = null;
        this.isConnected = false;
        this.reconnectInterval = 5000; // 5秒重连
        this.reconnectTimer = null;
        this.callbacks = {
            onPhotoUploaded: [],
            onConnected: [],
            onDisconnected: [],
            onError: []
        };
        
        // 照片存储
        this.photos = [];
        this.photosByPlot = {}; // 按图斑分组的照片
        this.currentTask = null;
    }
    
    /**
     * 连接WebSocket
     */
    connect() {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            console.log('📡 WebSocket已连接');
            return;
        }
        
        // 连接到后端服务器的WebSocket (固定8080端口)
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        // 使用当前访问的hostname，如果是localhost则使用192.168.8.17
        let hostname = window.location.hostname;
        if (hostname === 'localhost' || hostname === '127.0.0.1') {
            hostname = '192.168.8.17';
        }
        const wsUrl = `${protocol}//${hostname}:8080/api/drone/data/ws`;
        console.log('📡 正在连接WebSocket:', wsUrl);
        
        try {
            this.ws = new WebSocket(wsUrl);
            
            this.ws.onopen = () => {
                console.log('✅ WebSocket连接成功');
                this.isConnected = true;
                this.clearReconnectTimer();
                this.triggerCallbacks('onConnected');
            };
            
            this.ws.onmessage = (event) => {
                console.log('🔔 [PhotoMonitor] WebSocket原始消息:', event.data);
                try {
                    const data = JSON.parse(event.data);
                    this.handleMessage(data);
                } catch (error) {
                    console.error('❌ [PhotoMonitor] 解析WebSocket消息失败:', error, event.data);
                }
            };
            
            this.ws.onerror = (error) => {
                console.error('❌ WebSocket错误:', error);
                this.triggerCallbacks('onError', error);
            };
            
            this.ws.onclose = () => {
                console.log('🔌 WebSocket连接关闭');
                this.isConnected = false;
                this.triggerCallbacks('onDisconnected');
                this.scheduleReconnect();
            };
            
        } catch (error) {
            console.error('❌ 创建WebSocket失败:', error);
            this.scheduleReconnect();
        }
    }
    
    /**
     * 处理WebSocket消息
     */
    handleMessage(data) {
        console.log('📨 [PhotoMonitor] 收到WebSocket消息:', data.type, data);
        
        switch (data.type) {
            case 'connected':
                console.log('✅ [PhotoMonitor] 服务器确认连接');
                break;
                
            case 'photo_uploaded':
                console.log('📸 [PhotoMonitor] 收到照片上传通知:', data.photo);
                this.handlePhotoUploaded(data.photo);
                break;
                
            case 'drone_data':
                // 无人机数据，可以忽略或处理
                console.log('🚁 [PhotoMonitor] 收到无人机数据（忽略）');
                break;
                
            case 'waypoint_reached':
                console.log('🎯 [PhotoMonitor] 到达航点:', data.waypoint_index);
                break;
                
            case 'waypoint_photo':
                console.log('📸 [PhotoMonitor] 航点照片:', data.waypoint_index, data.photo_url);
                break;
                
            default:
                console.log('📨 [PhotoMonitor] 未知消息类型:', data.type, '完整数据:', data);
        }
    }
    
    /**
     * 处理照片上传通知
     */
    handlePhotoUploaded(photo) {
        // 添加到照片列表
        this.photos.push(photo);
        
        // 按图斑分组 (使用spot_code)
        if (photo.matched && photo.spot_code) {
            if (!this.photosByPlot[photo.spot_code]) {
                this.photosByPlot[photo.spot_code] = [];
            }
            this.photosByPlot[photo.spot_code].push(photo);
        }
        
        // 触发回调
        this.triggerCallbacks('onPhotoUploaded', photo);
        
        console.log('📊 照片统计:', {
            总数: this.photos.length,
            已匹配: this.photos.filter(p => p.matched).length,
            未匹配: this.photos.filter(p => !p.matched).length,
            图斑数: Object.keys(this.photosByPlot).length
        });
    }
    
    /**
     * 断开连接
     */
    disconnect() {
        this.clearReconnectTimer();
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }
        this.isConnected = false;
    }
    
    /**
     * 安排重连
     */
    scheduleReconnect() {
        this.clearReconnectTimer();
        console.log(`⏰ ${this.reconnectInterval/1000}秒后尝试重连...`);
        this.reconnectTimer = setTimeout(() => {
            console.log('🔄 尝试重新连接...');
            this.connect();
        }, this.reconnectInterval);
    }
    
    /**
     * 清除重连定时器
     */
    clearReconnectTimer() {
        if (this.reconnectTimer) {
            clearTimeout(this.reconnectTimer);
            this.reconnectTimer = null;
        }
    }
    
    /**
     * 注册回调
     */
    on(event, callback) {
        if (this.callbacks[event]) {
            this.callbacks[event].push(callback);
        }
    }
    
    /**
     * 移除回调
     */
    off(event, callback) {
        if (this.callbacks[event]) {
            const index = this.callbacks[event].indexOf(callback);
            if (index > -1) {
                this.callbacks[event].splice(index, 1);
            }
        }
    }
    
    /**
     * 触发回调
     */
    triggerCallbacks(event, data) {
        if (this.callbacks[event]) {
            this.callbacks[event].forEach(callback => {
                try {
                    callback(data);
                } catch (error) {
                    console.error(`❌ 回调执行失败 [${event}]:`, error);
                }
            });
        }
    }
    
    /**
     * 获取所有照片
     */
    getAllPhotos() {
        return this.photos;
    }
    
    /**
     * 获取指定图斑的照片
     */
    getPhotosByPlot(plotId) {
        return this.photosByPlot[plotId] || [];
    }
    
    /**
     * 获取照片统计
     */
    getStats() {
        return {
            total: this.photos.length,
            matched: this.photos.filter(p => p.matched).length,
            unmatched: this.photos.filter(p => !p.matched).length,
            plots: Object.keys(this.photosByPlot).length,
            photosByPlot: this.photosByPlot
        };
    }
    
    /**
     * 清空照片数据
     */
    clearPhotos() {
        this.photos = [];
        this.photosByPlot = {};
        console.log('🗑️ 照片数据已清空');
    }
    
    /**
     * 设置当前任务
     */
    setCurrentTask(taskInfo) {
        this.currentTask = taskInfo;
        console.log('📝 设置当前任务:', taskInfo);
    }
    
    /**
     * 获取当前任务
     */
    getCurrentTask() {
        return this.currentTask;
    }
}

// 创建全局实例
window.photoMonitorService = new PhotoMonitorService();

// 页面加载时自动连接
document.addEventListener('DOMContentLoaded', () => {
    console.log('🚀 [PhotoMonitor] 照片监控服务初始化');
    console.log('🚀 [PhotoMonitor] photoMonitorService对象:', window.photoMonitorService);
    window.photoMonitorService.connect();
    console.log('🚀 [PhotoMonitor] 连接已调用');
});