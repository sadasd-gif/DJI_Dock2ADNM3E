/**
 * GNSS服务模块 - 处理实时GNSS位置数据
 */

// 定义GNSS服务对象
const gnssService = {
    // WebSocket连接
    webSocket: null,
    // 心跳计时器
    heartbeatTimer: null,
    // 心跳间隔（毫秒）
    heartbeatInterval: 30000, // 30秒
    // 重连尝试次数
    reconnectAttempts: 0,
    // 最大重连尝试次数
    maxReconnectAttempts: 5,
    // 重连间隔基数（毫秒）
    reconnectInterval: 2000,
    // GNSS服务状态
    isRunning: false,
    // 最后接收的位置
    lastPosition: null,
    // 位置更新回调函数
    positionCallback: null,
    // 状态变更回调函数
    statusCallback: null,
    
    /**
     * 初始化GNSS服务
     * @param {Object} config 配置对象
     */
    init: function(config) {
        console.log('初始化GNSS服务');
        this.config = config || {};
        this.wsUrl = this.config.wsUrl || 'ws://localhost:8080/api/gnss/ws';
    },
    
    /**
     * 连接到GNSS WebSocket
     * @returns {Promise} 连接成功或失败的Promise
     */
    connect: function() {
        return new Promise((resolve, reject) => {
            if (this.webSocket && this.webSocket.readyState === WebSocket.OPEN) {
                console.log('GNSS WebSocket已经连接');
                resolve();
                return;
            }
            
            console.log('连接GNSS WebSocket:', this.wsUrl);
            
            try {
                this.webSocket = new WebSocket(this.wsUrl);
                
                // 连接打开事件
                this.webSocket.onopen = () => {
                    console.log('GNSS WebSocket连接已建立');
                    this.reconnectAttempts = 0;
                    this.startHeartbeat();
                    resolve();
                };
                
                // 接收消息事件
                this.webSocket.onmessage = (event) => {
                    this.handleMessage(event);
                };
                
                // 连接关闭事件
                this.webSocket.onclose = (event) => {
                    console.log('GNSS WebSocket连接已关闭:', event.code, event.reason);
                    this.stopHeartbeat();
                    this.handleReconnect();
                    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
                        reject(new Error('WebSocket连接失败，达到最大重试次数'));
                    }
                };
                
                // 连接错误事件
                this.webSocket.onerror = (error) => {
                    console.error('GNSS WebSocket错误:', error);
                    // onclose事件会在之后触发，重连逻辑在onclose中处理
                };
            } catch (error) {
                console.error('创建GNSS WebSocket连接失败:', error);
                reject(error);
            }
        });
    },
    
    /**
     * 断开WebSocket连接
     */
    disconnect: function() {
        console.log('断开GNSS WebSocket连接');
        this.stopHeartbeat();
        
        if (this.webSocket) {
            // 如果连接处于打开状态，先发送停止命令
            if (this.webSocket.readyState === WebSocket.OPEN) {
                try {
                    this.webSocket.send(JSON.stringify({ action: 'stop_gnss' }));
                } catch (e) {
                    console.error('发送停止GNSS命令失败:', e);
                }
            }
            
            try {
                this.webSocket.close();
            } catch (e) {
                console.error('关闭WebSocket连接失败:', e);
            }
            
            this.webSocket = null;
        }
        
        this.isRunning = false;
        if (this.statusCallback) {
            this.statusCallback('disconnected');
        }
    },
    
    /**
     * 启动GNSS服务
     * @param {boolean} simulation 是否使用模拟数据
     * @returns {Promise} 启动结果的Promise
     */
    start: function(simulation = true) {
        return new Promise((resolve, reject) => {
            if (this.isRunning) {
                console.log('GNSS服务已经在运行');
                resolve();
                return;
            }
            
            this.connect()
                .then(() => {
                    console.log('发送启动GNSS服务命令，模拟模式: ' + simulation);
                    this.webSocket.send(JSON.stringify({ 
                        action: 'start_gnss',
                        simulation: simulation 
                    }));
                    
                    // 设置超时以防止长时间等待
                    const timeout = setTimeout(() => {
                        reject(new Error('启动GNSS服务超时'));
                    }, 10000);
                    
                    // 创建一次性消息处理函数来检测启动响应
                    const checkStartResponse = (event) => {
                        try {
                            const message = JSON.parse(event.data);
                            
                            if (message.type === 'gnss_status') {
                                // 清除监听器和超时
                                this.webSocket.removeEventListener('message', checkStartResponse);
                                clearTimeout(timeout);
                                
                                if (message.status === 'started' || message.status === 'running') {
                                    this.isRunning = true;
                                    if (this.statusCallback) {
                                        this.statusCallback('running');
                                    }
                                    resolve();
                                } else {
                                    this.isRunning = false;
                                    reject(new Error(`启动GNSS服务失败: ${message.message || '未知错误'}`));
                                }
                            }
                        } catch (e) {
                            console.error('解析启动响应失败:', e);
                        }
                    };
                    
                    // 添加临时消息监听器
                    this.webSocket.addEventListener('message', checkStartResponse);
                })
                .catch(reject);
        });
    },
    
    /**
     * 停止GNSS服务
     */
    stop: function() {
        return new Promise((resolve, reject) => {
            if (!this.isRunning) {
                console.log('GNSS服务未在运行');
                resolve();
                return;
            }
            
            if (!this.webSocket || this.webSocket.readyState !== WebSocket.OPEN) {
                console.error('WebSocket连接未建立，无法停止GNSS服务');
                reject(new Error('WebSocket连接未建立'));
                return;
            }
            
            console.log('发送停止GNSS服务命令');
            this.webSocket.send(JSON.stringify({ action: 'stop_gnss' }));
            
            // 设置超时以防止长时间等待
            const timeout = setTimeout(() => {
                reject(new Error('停止GNSS服务超时'));
            }, 5000);
            
            // 创建一次性消息处理函数来检测停止响应
            const checkStopResponse = (event) => {
                try {
                    const message = JSON.parse(event.data);
                    
                    if (message.type === 'gnss_status') {
                        // 清除监听器和超时
                        this.webSocket.removeEventListener('message', checkStopResponse);
                        clearTimeout(timeout);
                        
                        if (message.status === 'stopped') {
                            this.isRunning = false;
                            if (this.statusCallback) {
                                this.statusCallback('stopped');
                            }
                            resolve();
                        } else {
                            reject(new Error(`停止GNSS服务失败: ${message.message || '未知错误'}`));
                        }
                    }
                } catch (e) {
                    console.error('解析停止响应失败:', e);
                }
            };
            
            // 添加临时消息监听器
            this.webSocket.addEventListener('message', checkStopResponse);
        });
    },
    
    /**
     * 处理WebSocket消息
     * @param {MessageEvent} event WebSocket消息事件
     */
    handleMessage: function(event) {
                    try {
                const message = JSON.parse(event.data);
                
                switch (message.type) {
                    case 'gnss_position':
                        // 处理位置更新
                        this.handlePositionUpdate(message.data);
                        break;
                        
                    case 'gnss_status':
                        // 处理状态更新
                        this.handleStatusUpdate(message.status, message.message);
                        break;
                        
                    case 'heartbeat':
                        // 处理心跳响应
                        console.log('收到GNSS服务心跳响应');
                        break;
                        
                    case 'status':
                        // 处理服务状态更新
                        if (message.status === 'serial_connected') {
                            console.log(`串口已连接: ${message.port} @ ${message.baudrate}波特率`);
                            this.handleStatusUpdate('running', `串口${message.port}已连接`);
                        } else if (message.status === 'retry_max_reached') {
                            console.warn(`串口连接重试达到上限(${message.retry_count}次)，${message.next_retry}秒后再次尝试`);
                            this.handleStatusUpdate('error', `串口连接失败，${message.next_retry}秒后再试`);
                        }
                        break;
                        
                    case 'error':
                        // 处理错误
                        console.error(`GNSS错误(${message.error}): ${message.message}`);
                        if (message.error === 'serial_error') {
                            this.handleStatusUpdate('error', `串口错误: ${message.message}`);
                            // 显示用户友好的错误消息
                            if (typeof showMessage === 'function') {
                                showMessage(`GNSS串口错误: ${message.message}`);
                            }
                        }
                        break;
                        
                    default:
                        if (message.error) {
                            console.error('GNSS服务错误:', message.error);
                        } else {
                            console.log('收到未知类型的GNSS消息:', message);
                        }
                }
        } catch (e) {
            console.error('处理GNSS WebSocket消息失败:', e);
        }
    },
    
    /**
     * 处理位置更新
     * @param {Object} position 位置数据
     */
    handlePositionUpdate: function(position) {
        if (!position) return;
        
        console.log('GNSS位置更新:', position);
        this.lastPosition = position;
        
        // 调用位置更新回调
        if (this.positionCallback) {
            this.positionCallback(position);
        }
    },
    
    /**
     * 处理状态更新
     * @param {string} status 状态
     * @param {string} message 消息
     */
    handleStatusUpdate: function(status, message) {
        console.log(`GNSS状态更新: ${status}, ${message || ''}`);
        
        switch (status) {
            case 'started':
            case 'running':
                this.isRunning = true;
                break;
                
            case 'stopped':
            case 'error':
                this.isRunning = false;
                break;
        }
        
        // 调用状态更新回调
        if (this.statusCallback) {
            this.statusCallback(status, message);
        }
    },
    
    /**
     * 启动心跳发送
     */
    startHeartbeat: function() {
        this.stopHeartbeat();
        
        this.heartbeatTimer = setInterval(() => {
            if (this.webSocket && this.webSocket.readyState === WebSocket.OPEN) {
                try {
                    this.webSocket.send(JSON.stringify({ action: 'heartbeat' }));
                } catch (e) {
                    console.error('发送心跳包失败:', e);
                }
            }
        }, this.heartbeatInterval);
    },
    
    /**
     * 停止心跳发送
     */
    stopHeartbeat: function() {
        if (this.heartbeatTimer) {
            clearInterval(this.heartbeatTimer);
            this.heartbeatTimer = null;
        }
    },
    
    /**
     * 处理重连逻辑
     */
    handleReconnect: function() {
        if (this.reconnectAttempts >= this.maxReconnectAttempts) {
            console.log('达到最大重连尝试次数，停止重连');
            return;
        }
        
        this.reconnectAttempts++;
        
        // 使用指数退避策略计算重连延迟
        const delay = this.reconnectInterval * Math.pow(1.5, this.reconnectAttempts - 1);
        console.log(`将在 ${delay}ms 后尝试第 ${this.reconnectAttempts} 次重连`);
        
        setTimeout(() => {
            console.log(`正在尝试第 ${this.reconnectAttempts} 次重连...`);
            this.connect()
                .then(() => {
                    console.log('重连成功');
                    // 如果之前在运行中，则重新启动
                    if (this.isRunning) {
                        this.start().catch(e => console.error('重启GNSS服务失败:', e));
                    }
                })
                .catch(e => console.error('重连失败:', e));
        }, delay);
    },
    
    /**
     * 设置位置更新回调函数
     * @param {Function} callback 回调函数
     */
    onPositionUpdate: function(callback) {
        this.positionCallback = callback;
    },
    
    /**
     * 设置状态更新回调函数
     * @param {Function} callback 回调函数
     */
    onStatusChange: function(callback) {
        this.statusCallback = callback;
    },
    
    /**
     * 获取最后收到的位置
     * @returns {Object|null} 位置数据
     */
    getLastPosition: function() {
        return this.lastPosition;
    },
    
    /**
     * 获取GNSS服务运行状态
     * @returns {boolean} 是否运行中
     */
    isActive: function() {
        return this.isRunning;
    }
};

// 暴露GNSS服务给window对象
window.gnssService = gnssService; 