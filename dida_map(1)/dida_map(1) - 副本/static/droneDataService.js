// 无人机数据服务 - 天地图版本
console.log('✅ 无人机数据服务模块已加载');

const droneDataService = {
    ws: null,
    connected: false,
    droneMarker: null,
    droneVisible: false,
    latestData: null,
    callbacks: [],
    
    // 航点相关
    waypoints: [],
    waypointMarkers: [],
    waypointStatus: {},  // 记录每个航点的状态和照片
    
    // 配置
    config: {
        wsUrl: 'ws://localhost:8080/api/drone/data/ws',
        reconnectInterval: 3000,
        heartbeatInterval: 5000
    },
    
    // 初始化
    init: function(map) {
        console.log('🚁 初始化无人机数据服务');
        this.map = map;
        this.createDroneMarker();
    },
    
    // 创建无人机图标（天地图版本）
    createDroneMarker: function() {
        if (!this.map) {
            console.warn('⚠️  地图未初始化，无法创建无人机图标');
            return;
        }
        
        try {
            // 创建无人机图标（使用天地图API）
            const icon = new T.Icon({
                iconUrl: 'static/images/dji_flight.png',
                iconSize: new T.Point(40, 40),
                iconAnchor: new T.Point(20, 20)
            });
            
            // 初始位置（隐藏在地图外）
            this.droneMarker = new T.Marker(new T.LngLat(0, 0), {
                icon: icon,
                title: '无人机'
            });
            
            this.map.addOverLay(this.droneMarker);
            
            console.log('✅ 无人机图标已创建');
        } catch (e) {
            console.error('❌ 创建无人机图标失败:', e);
        }
    },
    
    // 连接WebSocket
    connect: function() {
        if (this.ws && this.ws.readyState === WebSocket.OPEN) {
            console.log('⚠️  WebSocket已连接');
            return;
        }
        
        console.log('🔌 连接无人机数据WebSocket:', this.config.wsUrl);
        
        try {
            this.ws = new WebSocket(this.config.wsUrl);
            
            this.ws.onopen = () => {
                console.log('✅ 无人机数据WebSocket连接成功');
                this.connected = true;
                this.startHeartbeat();
                this.notifyCallbacks('connected', null);
            };
            
            this.ws.onmessage = (event) => {
                console.log('🔍 [调试] 收到WebSocket原始消息:', event.data);
                try {
                    const message = JSON.parse(event.data);
                    console.log('🔍 [调试] 解析后的消息:', message);
                    this.handleMessage(message);
                } catch (e) {
                    console.error('❌ 解析消息失败:', e);
                }
            };
            
            this.ws.onerror = (error) => {
                console.error('❌ WebSocket错误:', error);
                this.connected = false;
            };
            
            this.ws.onclose = () => {
                console.log('🔌 WebSocket连接关闭');
                this.connected = false;
                this.stopHeartbeat();
                
                // 自动重连
                setTimeout(() => {
                    console.log('🔄 尝试重新连接...');
                    this.connect();
                }, this.config.reconnectInterval);
            };
            
        } catch (e) {
            console.error('❌ 创建WebSocket失败:', e);
        }
    },
    
    // 处理消息
    handleMessage: function(message) {
        const type = message.type;
        const data = message.data;
        
        console.log(`📨 [handleMessage] 处理消息类型: ${type}`);
        
        if (type === 'connected') {
            console.log('📡 收到连接确认');
        } else if (type === 'drone_data') {
            console.log('📍 收到无人机数据，准备更新位置');
            this.updateDronePosition(data);
            this.latestData = data;
            this.notifyCallbacks('data', data);
        } else if (type === 'status') {
            // 处理状态响应（包含GPS数据）
            console.log('📊 收到状态响应，包含GPS数据');
            if (data && data.latitude && data.longitude) {
                this.updateDronePosition(data);
                this.latestData = data;
                this.notifyCallbacks('data', data);
            }
        } else if (type === 'test_waypoints') {
            console.log('📍 收到测试航线数据');
            this.displayWaypoints(message.waypoints);
        } else if (type === 'waypoint_reached') {
            console.log(`✅ 航点 ${message.waypoint_index} 已到达`);
            this.markWaypointReached(message.waypoint_index);
        } else if (type === 'waypoint_photo') {
            console.log(`📸 航点 ${message.waypoint_index} 照片: ${message.photo_url}`);
            // 🔥 保存照片URL
            this.setWaypointPhoto(message.waypoint_index, message.photo_url);
            // 🔥 关键修复：将航点标记为绿色
            this.markWaypointReached(message.waypoint_index);
        } else if (type === 'pong') {
            // 心跳响应 - 静默处理
        } else {
            console.warn(`⚠️  未知消息类型: ${type}`, message);
        }
    },
    
    // 显示航点
    displayWaypoints: function(waypoints) {
        if (!this.map || !waypoints || waypoints.length === 0) {
            return;
        }
        
        // 清除旧航点
        this.clearWaypoints();
        
        this.waypoints = waypoints;
        
        // 创建航点标记
        waypoints.forEach((wp, index) => {
            try {
                const lngLat = new T.LngLat(wp.longitude, wp.latitude);
                
                // 创建航点图标（灰色圆圈）
                const marker = new T.Marker(lngLat, {
                    icon: new T.Icon({
                        iconUrl: 'data:image/svg+xml;base64,' + btoa(`
                            <svg width="30" height="30" xmlns="http://www.w3.org/2000/svg">
                                <circle cx="15" cy="15" r="12" fill="gray" stroke="white" stroke-width="2"/>
                                <text x="15" y="20" font-size="12" fill="white" text-anchor="middle">${index}</text>
                            </svg>
                        `),
                        iconSize: new T.Point(30, 30),
                        iconAnchor: new T.Point(15, 15)
                    }),
                    title: `航点 ${index}\n(${wp.latitude.toFixed(6)}, ${wp.longitude.toFixed(6)})`
                });
                
                // 使用闭包保存当前index，添加点击事件
                const self = this;
                const currentIndex = index;
                marker.addEventListener('click', function() {
                    self.showWaypointPhoto(currentIndex);
                });
                
                this.map.addOverLay(marker);
                this.waypointMarkers.push(marker);
                
                // 初始化航点状态
                this.waypointStatus[index] = {
                    reached: false,
                    photo: null
                };
                
            } catch (e) {
                console.error(`创建航点 ${index} 失败:`, e);
            }
        });
        
        console.log(`✅ 已显示 ${waypoints.length} 个航点`);
    },
    
    // 标记航点已到达
    markWaypointReached: function(index) {
        if (index < 0 || index >= this.waypointMarkers.length) {
            return;
        }
        
        try {
            const marker = this.waypointMarkers[index];
            const wp = this.waypoints[index];
            
            // 更新为绿色图标
            marker.setIcon(new T.Icon({
                iconUrl: 'data:image/svg+xml;base64,' + btoa(`
                    <svg width="30" height="30" xmlns="http://www.w3.org/2000/svg">
                        <circle cx="15" cy="15" r="12" fill="green" stroke="white" stroke-width="2"/>
                        <text x="15" y="20" font-size="12" fill="white" text-anchor="middle">${index}</text>
                    </svg>
                `),
                iconSize: new T.Point(30, 30),
                iconAnchor: new T.Point(15, 15)
            }));
            
            this.waypointStatus[index].reached = true;
            
            console.log(`✅ 航点 ${index} 标记为已到达`);
        } catch (e) {
            console.error(`标记航点 ${index} 失败:`, e);
        }
    },
    
    // 设置航点照片
    setWaypointPhoto: function(index, photoUrl) {
        if (index < 0 || index >= this.waypointMarkers.length) {
            console.warn(`⚠️  航点索引 ${index} 超出范围`);
            return;
        }
        
        // 保存照片URL到航点状态
        this.waypointStatus[index].photo = photoUrl;
        
        console.log(`📸 航点 ${index} 照片已设置: ${photoUrl}`);
    },
    
    // 显示航点照片
    showWaypointPhoto: function(index) {
        console.log(`🖼️  点击航点 ${index}，准备显示照片`);
        console.log(`📊 当前航点状态:`, this.waypointStatus);
        
        const status = this.waypointStatus[index];
        console.log(`📊 航点 ${index} 状态:`, status);
        
        if (!status || !status.photo) {
            console.warn(`⚠️  航点 ${index} 暂无照片`);
            alert(`航点 ${index} 暂无照片`);
            return;
        }
        
        // 创建照片弹窗
        const photoUrl = `http://localhost:8080${status.photo}`;
        console.log(`🖼️  显示照片URL: ${photoUrl}`);
        
        const popup = window.open('', '_blank', 'width=800,height=600');
        popup.document.write(`
            <html>
            <head>
                <title>航点 ${index} 照片</title>
                <style>
                    body { margin: 0; padding: 20px; background: #000; display: flex; flex-direction: column; justify-content: center; align-items: center; height: 100vh; }
                    img { max-width: 100%; max-height: 90%; object-fit: contain; }
                    .info { color: white; margin-top: 10px; font-family: monospace; }
                </style>
            </head>
            <body>
                <img src="${photoUrl}" alt="航点 ${index} 照片" onerror="this.style.border='2px solid red'" />
                <div class="info">航点 ${index}: ${status.photo}</div>
            </body>
            </html>
        `);
    },
    
    // 清除航点
    clearWaypoints: function() {
        this.waypointMarkers.forEach(marker => {
            try {
                this.map.removeOverLay(marker);
            } catch (e) {
                console.error('移除航点标记失败:', e);
            }
        });
        this.waypointMarkers = [];
        this.waypoints = [];
        this.waypointStatus = {};
    },
    
    // 更新无人机位置（天地图版本）
    updateDronePosition: function(data) {
        console.log('🔧 [updateDronePosition] 开始更新位置');
        console.log('   droneMarker存在:', !!this.droneMarker);
        console.log('   map存在:', !!this.map);
        
        if (!this.droneMarker || !this.map) {
            console.warn('⚠️  无人机标记或地图不存在，无法更新位置');
            console.log('   尝试重新创建无人机标记...');
            if (this.map && !this.droneMarker) {
                this.createDroneMarker();
            }
            return;
        }
        
        const lon = data.longitude;
        const lat = data.latitude;
        
        console.log(`   GPS坐标: (${lat}, ${lon})`);
        
        if (!lon || !lat || lon === 0 || lat === 0) {
            console.warn('⚠️  GPS坐标无效');
            return;
        }
        
        try {
            // 更新位置（天地图使用LngLat）
            const lngLat = new T.LngLat(lon, lat);
            console.log('   创建LngLat对象:', lngLat);
            
            this.droneMarker.setLngLat(lngLat);
            console.log('   ✓ 无人机标记位置已更新');
            
            // 如果无人机之前不可见，让地图居中到无人机位置
            if (!this.droneVisible) {
                console.log('   首次显示无人机，地图居中到无人机位置');
                this.map.panTo(lngLat, 15);
                this.droneVisible = true;
            }
            
            console.log(`📍 无人机位置更新: (${lat.toFixed(6)}, ${lon.toFixed(6)}), 高度: ${data.altitude || 0}m`);
        } catch (e) {
            console.error('❌ 更新无人机位置失败:', e);
            console.error('   错误详情:', e.stack);
        }
    },
    
    // 启动心跳
    startHeartbeat: function() {
        this.stopHeartbeat();
        this.heartbeatTimer = setInterval(() => {
            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                this.ws.send(JSON.stringify({ type: 'ping' }));
            }
        }, this.config.heartbeatInterval);
        
        // 同时启动状态轮询（每1秒请求一次状态）
        this.statusPollTimer = setInterval(() => {
            if (this.ws && this.ws.readyState === WebSocket.OPEN) {
                this.ws.send(JSON.stringify({ type: 'get_status' }));
            }
        }, 1000);
    },
    
    // 停止心跳
    stopHeartbeat: function() {
        if (this.heartbeatTimer) {
            clearInterval(this.heartbeatTimer);
            this.heartbeatTimer = null;
        }
        if (this.statusPollTimer) {
            clearInterval(this.statusPollTimer);
            this.statusPollTimer = null;
        }
    },
    
    // 断开连接
    disconnect: function() {
        console.log('🔌 断开无人机数据连接');
        this.stopHeartbeat();
        if (this.ws) {
            this.ws.close();
            this.ws = null;
        }
        this.connected = false;
    },
    
    // 添加回调
    addCallback: function(callback) {
        if (typeof callback === 'function') {
            this.callbacks.push(callback);
        }
    },
    
    // 移除回调
    removeCallback: function(callback) {
        const index = this.callbacks.indexOf(callback);
        if (index > -1) {
            this.callbacks.splice(index, 1);
        }
    },
    
    // 通知回调
    notifyCallbacks: function(event, data) {
        this.callbacks.forEach(callback => {
            try {
                callback(event, data);
            } catch (e) {
                console.error('❌ 回调执行失败:', e);
            }
        });
    },
    
    // 获取最新数据
    getLatestData: function() {
        return this.latestData;
    },
    
    // 检查连接状态
    isConnected: function() {
        return this.connected;
    }
};

// 全局暴露
window.droneDataService = droneDataService;

console.log('✅ 无人机数据服务已准备就绪');