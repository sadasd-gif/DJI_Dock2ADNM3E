/**
 * GNSS UI模块 - 处理GNSS用户界面交互
 */

// 定义GNSS UI对象
const gnssUI = {
    // GNSS定位标记
    gnssMarker: null,
    // 轨迹点数组
    trackPoints: [],
    // 轨迹线
    trackLine: null,
    // 初始化状态
    isInitialized: false,
    
    /**
     * 初始化GNSS UI模块
     */
    init: function() {
        if (this.isInitialized) {
            return;
        }
        
        console.log('初始化GNSS UI模块');
        
        // 初始化GNSS服务
        if (window.gnssService) {
            gnssService.init({
                wsUrl: 'ws://localhost:8080/api/gnss/ws'
            });
            
            // 设置位置更新回调
            gnssService.onPositionUpdate(position => {
                this.updateGnssPosition(position);
            });
            
            // 设置状态更新回调
            gnssService.onStatusChange((status, message) => {
                this.updateGnssStatus(status, message);
            });
        } else {
            console.error('GNSS服务未加载');
            return;
        }
        
        // 绑定UI事件
        this.bindEvents();
        
        this.isInitialized = true;
    },
    
    /**
     * 绑定UI事件
     */
    bindEvents: function() {
        // 绑定GNSS按钮点击事件
        const gnssBtn = document.getElementById('gnssBtn');
        if (gnssBtn) {
            gnssBtn.addEventListener('click', () => {
                this.openGnssModal();
            });
        }
        
        // 绑定关闭按钮事件
        const gnssStatusClose = document.getElementById('gnssStatusClose');
        if (gnssStatusClose) {
            gnssStatusClose.addEventListener('click', () => {
                document.getElementById('gnssStatusModal').style.display = 'none';
            });
        }
        
        // 绑定开始定位按钮事件
        const startGnssBtn = document.getElementById('startGnssBtn');
        if (startGnssBtn) {
            startGnssBtn.addEventListener('click', () => {
                this.startGnss();
            });
        }
        
        // 绑定停止定位按钮事件
        const stopGnssBtn = document.getElementById('stopGnssBtn');
        if (stopGnssBtn) {
            stopGnssBtn.addEventListener('click', () => {
                this.stopGnss();
            });
        }
    },
    
    /**
     * 打开GNSS状态模态框
     */
    openGnssModal: function() {
        console.log('打开GNSS状态模态框');
        
        // 检查GNSS服务是否初始化
        if (!window.gnssService) {
            showMessage('GNSS服务未加载，请刷新页面重试');
            return;
        }
        
        // 显示模态框
        document.getElementById('gnssStatusModal').style.display = 'block';
        
        // 更新状态显示
        const status = gnssService.isActive() ? 'running' : 'stopped';
        this.updateGnssStatus(status);
        
        // 更新位置显示
        const position = gnssService.getLastPosition();
        if (position) {
            this.updateGnssPositionDisplay(position);
        }
    },
    
    /**
     * 启动GNSS服务
     */
    startGnss: function() {
        console.log('启动GNSS服务');
        
        // 禁用开始按钮，启用停止按钮
        document.getElementById('startGnssBtn').disabled = true;
        
        // 更新状态显示
        document.getElementById('gnssStatus').textContent = '连接中...';
        
        // 清除现有轨迹
        this.clearTrack();
        
        // 检查是否使用模拟数据
        const useSimulation = document.getElementById('useSimulation').checked;
        console.log('使用模拟数据模式:', useSimulation);
        
        // 启动GNSS服务
        gnssService.start(useSimulation)
            .then(() => {
                console.log('GNSS服务启动成功');
                document.getElementById('stopGnssBtn').disabled = false;
                // 显示成功消息
                showMessage('GNSS定位已启动，数据将实时显示在地图上');
            })
            .catch(error => {
                console.error('启动GNSS服务失败:', error);
                document.getElementById('startGnssBtn').disabled = false;
                document.getElementById('gnssStatus').textContent = '连接失败';
                showMessage('启动GNSS服务失败: ' + error.message);
            });
    },
    
    /**
     * 停止GNSS服务
     */
    stopGnss: function() {
        console.log('停止GNSS服务');
        
        // 禁用停止按钮
        document.getElementById('stopGnssBtn').disabled = true;
        
        // 清除地图上的轨迹和标记
        this.clearTrack();
        
        // 停止GNSS服务
        gnssService.stop()
            .then(() => {
                console.log('GNSS服务停止成功');
                document.getElementById('startGnssBtn').disabled = false;
                // 确保清除所有轨迹和标记
                this.clearTrack();
            })
            .catch(error => {
                console.error('停止GNSS服务失败:', error);
                document.getElementById('stopGnssBtn').disabled = false;
                showMessage('停止GNSS服务失败: ' + error.message);
                // 即使发生错误也尝试清理
                this.clearTrack();
            });
    },
    
    /**
     * 更新GNSS状态显示
     * @param {string} status 状态
     * @param {string} message 消息
     */
    updateGnssStatus: function(status, message) {
        const statusText = document.getElementById('gnssStatus');
        const useSimulation = document.getElementById('useSimulation').checked;
        
        switch (status) {
            case 'running':
            case 'started':
                if (useSimulation) {
                    statusText.textContent = '已连接（模拟模式），正在接收数据';
                } else {
                    statusText.textContent = '已连接，正在接收数据';
                }
                statusText.style.color = '#4CAF50'; // 绿色
                document.getElementById('startGnssBtn').disabled = true;
                document.getElementById('stopGnssBtn').disabled = false;
                
                // 清除错误详情显示
                const errorDetailsElem = document.getElementById('gnssErrorDetails');
                if (errorDetailsElem) {
                    errorDetailsElem.style.display = 'none';
                }
                break;
                
            case 'stopped':
                statusText.textContent = '已停止';
                statusText.style.color = '#f44336'; // 红色
                document.getElementById('startGnssBtn').disabled = false;
                document.getElementById('stopGnssBtn').disabled = true;
                break;
                
            case 'error':
                statusText.textContent = '错误: ' + (message || '未知错误');
                statusText.style.color = '#f44336'; // 红色
                document.getElementById('startGnssBtn').disabled = false;
                document.getElementById('stopGnssBtn').disabled = true;
                
                // 添加错误详情显示
                let errorDetails = document.getElementById('gnssErrorDetails');
                if (!errorDetails) {
                    errorDetails = document.createElement('div');
                    errorDetails.id = 'gnssErrorDetails';
                    errorDetails.style.marginTop = '10px';
                    errorDetails.style.padding = '8px';
                    errorDetails.style.backgroundColor = '#ffebee';
                    errorDetails.style.border = '1px solid #ffcdd2';
                    errorDetails.style.borderRadius = '4px';
                    errorDetails.style.fontSize = '12px';
                    document.getElementById('gnssStatusContent').appendChild(errorDetails);
                }
                
                errorDetails.innerHTML = `
                    <p><strong>错误详情:</strong></p>
                    <p>${message || '未知错误'}</p>
                    <p><strong>建议操作:</strong></p>
                    <ul>
                        <li>检查GNSS设备是否正确连接</li>
                        <li>确认COM端口号是否正确</li>
                        <li>尝试关闭其他可能占用串口的程序</li>
                        <li>如果使用模拟模式也失败，请联系管理员</li>
                    </ul>
                `;
                break;
                
            case 'disconnected':
                statusText.textContent = '连接已断开';
                statusText.style.color = '#ff9800'; // 橙色
                document.getElementById('startGnssBtn').disabled = false;
                document.getElementById('stopGnssBtn').disabled = true;
                break;
                
            default:
                statusText.textContent = status;
                statusText.style.color = '';
        }
    },
    
    /**
     * 更新GNSS位置显示
     * @param {Object} position 位置数据
     */
    updateGnssPositionDisplay: function(position) {
        if (!position) return;
        
        // 更新UI显示
        document.getElementById('gnssLongitude').textContent = position.longitude.toFixed(6);
        document.getElementById('gnssLatitude').textContent = position.latitude.toFixed(6);
        document.getElementById('gnssTimestamp').textContent = new Date(position.timestamp * 1000).toLocaleTimeString();
    },
    
    /**
     * 更新GNSS位置并在地图上显示
     * @param {Object} position 位置数据
     */
    updateGnssPosition: function(position) {
        if (!position || !position.latitude || !position.longitude) {
            console.error('位置数据无效:', position);
            return;
        }
        
        console.log('GNSS位置更新:', position);
        
        // 更新UI显示
        this.updateGnssPositionDisplay(position);
        
        // 在地图上显示位置
        this.updateMapPosition(position);
    },
    
    /**
     * 在地图上更新GNSS位置
     * @param {Object} position 位置数据
     */
    updateMapPosition: function(position) {
        if (!window.map) {
            console.error('地图对象未初始化');
            return;
        }
        
        try {
            // 创建位置点
            const lnglat = new T.LngLat(position.longitude, position.latitude);
            
            // 添加到轨迹点数组
            this.trackPoints.push(lnglat);
            
            // 更新轨迹线
            this.updateTrackLine();
            
            // 如果标记不存在，创建新标记
            if (!this.gnssMarker) {
                // 使用正确的路径访问static/images目录下的图片
                // 前端服务运行在localhost:8888，所以需要正确的路径
                const icon = new T.Icon({
                    iconUrl: '/static/images/car.png', // 以网站根目录开始的路径
                    iconSize: new T.Point(48, 48),     // 调整为两倍大小
                    iconAnchor: new T.Point(24, 24)    // 锚点应为图标中心
                });
                
                // 创建标记并添加到地图
                this.gnssMarker = new T.Marker(lnglat, { icon: icon });
                window.map.addOverLay(this.gnssMarker);
                
                // 确保图标在最上层显示
                if (this.gnssMarker._div) {
                    this.gnssMarker._div.style.zIndex = "10000";
                }
                
                // 添加点击事件
                this.gnssMarker.addEventListener("click", () => {
                    const infoWindow = new T.InfoWindow(`
                        <div style="padding:5px">
                            <h4>GNSS位置</h4>
                            <p>经度: ${position.longitude.toFixed(6)}</p>
                            <p>纬度: ${position.latitude.toFixed(6)}</p>
                            <p>时间: ${new Date(position.timestamp * 1000).toLocaleString()}</p>
                        </div>
                    `);
                    this.gnssMarker.openInfoWindow(infoWindow);
                });
                
                // 将地图中心移动到当前位置
                window.map.centerAndZoom(lnglat, 18);
            } else {
                // 更新标记位置
                try {
                    // 尝试使用setLngLat方法
                    if (typeof this.gnssMarker.setLngLat === 'function') {
                        this.gnssMarker.setLngLat(lnglat);
                    } 
                    // 如果失败，尝试setPosition方法
                    else if (typeof this.gnssMarker.setPosition === 'function') {
                        this.gnssMarker.setPosition(lnglat);
                    }
                    // 如果都不行，则移除旧标记并创建新的
                    else {
                        window.map.removeOverLay(this.gnssMarker);
                        const icon = this.gnssMarker.getIcon();
                        this.gnssMarker = new T.Marker(lnglat, { icon: icon });
                        window.map.addOverLay(this.gnssMarker);
                    }
                } catch (e) {
                    console.error('更新GNSS标记位置失败，重新创建标记', e);
                    try {
                        window.map.removeOverLay(this.gnssMarker);
                        
                        const icon = new T.Icon({
                            iconUrl: '/static/images/car.png', // 使用绝对路径
                            iconSize: new T.Point(48, 48),     // 调整为两倍大小
                            iconAnchor: new T.Point(24, 24)    // 锚点应为图标中心
                        });
                        this.gnssMarker = new T.Marker(lnglat, { icon: icon });
                        window.map.addOverLay(this.gnssMarker);
                    } catch (err) {
                        console.error('重新创建GNSS标记也失败', err);
                    }
                }
            }
        } catch (error) {
            console.error('更新GNSS位置失败:', error);
        }
    },
    
    /**
     * 更新轨迹线
     */
    updateTrackLine: function() {
        try {
            // 如果轨迹线已存在，先移除
            if (this.trackLine) {
                window.map.removeOverLay(this.trackLine);
            }
            
            // 需要至少2个点才能创建线
            if (this.trackPoints.length > 1) {
                // 创建轨迹线
                this.trackLine = new T.Polyline(this.trackPoints, {
                    color: "#FF9800",
                    weight: 3,
                    opacity: 0.8,
                    lineStyle: "solid"
                });
                
                // 添加到地图
                window.map.addOverLay(this.trackLine);
            }
        } catch (error) {
            console.error('更新GNSS轨迹线失败:', error);
        }
    },
    
    /**
     * 清除轨迹
     */
    clearTrack: function() {
        try {
            // 清除轨迹线
            if (this.trackLine) {
                window.map.removeOverLay(this.trackLine);
                this.trackLine = null;
            }
            
            // 清除轨迹点数组
            this.trackPoints = [];
            
            // 移除标记
            if (this.gnssMarker) {
                window.map.removeOverLay(this.gnssMarker);
                this.gnssMarker = null;
            }
        } catch (error) {
            console.error('清除GNSS轨迹失败:', error);
        }
    }
};

// 页面加载完成后初始化
document.addEventListener('DOMContentLoaded', function() {
    // 延迟初始化以确保依赖项已加载
    setTimeout(function() {
        gnssUI.init();
    }, 1000);
}); 