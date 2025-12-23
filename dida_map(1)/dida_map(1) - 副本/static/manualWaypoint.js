/**
 * 手动航线绘制功能
 * 使用天地图API在地图上绘制航点
 */

class ManualWaypointManager {
    constructor() {
        this.waypoints = []; // 存储航点数据 [{lng, lat, hoverTime}]
        this.waypointMarkers = []; // 存储地图上的航点标记
        this.isDrawingMode = false;
        this.mapClickListener = null;
        this.selectedDroneModel = 'M3D'; // 默认选择M3D
        this.MAX_WAYPOINT_DISTANCE = 5000; // 最大航点间距离（米）
        this.lastUploadedKmz = null; // 存储最后上传的KMZ文件信息
        
        this.init();
    }

    init() {
        // 绑定事件监听器
        this.bindEvents();
    }

    // 创建航点标记样式
    createWaypointMarker(lnglat, index) {
        // 创建自定义图标
        const icon = new T.Icon({
            iconUrl: 'data:image/svg+xml;base64,' + btoa(`
                <svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="8" fill="#E91E63" stroke="#ffffff" stroke-width="2"/>
                    <text x="12" y="16" text-anchor="middle" fill="white" font-size="10" font-weight="bold">${index + 1}</text>
                </svg>
            `),
            iconSize: new T.Point(24, 24),
            iconAnchor: new T.Point(12, 12)
        });

        const marker = new T.Marker(lnglat, { icon: icon });
        
        // 添加点击事件
        marker.addEventListener('click', () => {
            this.showWaypointInfo(index);
        });

        return marker;
    }

    // 绑定事件监听器
    bindEvents() {
        // 绑定手动添加航线按钮
        const manualWaypointBtn = document.getElementById('manualWaypointBtn');
        if (manualWaypointBtn) {
            manualWaypointBtn.addEventListener('click', () => {
                this.openManualWaypointPanel();
            });
        }

        // 绑定无人机型号选择
        document.addEventListener('change', (e) => {
            if (e.target.name === 'droneModel') {
                this.onDroneModelChange(e.target.value);
            }
        });

        // 绑定侧边栏内的按钮
        document.addEventListener('click', (e) => {
            if (e.target.id === 'clearWaypointsBtn') {
                this.clearWaypoints();
            } else if (e.target.id === 'finishDrawingBtn') {
                this.finishDrawing();
            } else if (e.target.id === 'backToDrawingBtn') {
                this.backToDrawing();
            } else if (e.target.id === 'uploadRouteBtn') {
                this.uploadRoute();
            } else if (e.target.classList.contains('close-btn')) {
                this.closePanel();
            }
        });
    }

    // 打开手动航线绘制侧边栏
    openManualWaypointPanel() {
        // 显示起飞前检查提示
        this.showPreFlightCheckDialog();
    }
    
    // 显示起飞前检查对话框
    showPreFlightCheckDialog() {
        const checkDialog = document.createElement('div');
        checkDialog.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.7);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
        `;
        
        checkDialog.innerHTML = `
            <div style="
                background: white;
                padding: 30px;
                border-radius: 10px;
                max-width: 500px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.3);
            ">
                <h2 style="color: #E91E63; margin-bottom: 20px; text-align: center;">
                    ⚠️ 起飞前安全检查
                </h2>
                <div style="margin-bottom: 20px; line-height: 1.8; color: #333;">
                    <p style="margin-bottom: 15px; font-weight: bold; color: #E91E63;">
                        请在开始航线规划前完成以下检查：
                    </p>
                    <ul style="list-style: none; padding-left: 0;">
                        <li style="margin-bottom: 10px; padding-left: 25px; position: relative;">
                            <span style="position: absolute; left: 0; color: #4CAF50;">✓</span>
                            确保无人机或机场已放置在<strong>开阔区域</strong>
                        </li>
                        <li style="margin-bottom: 10px; padding-left: 25px; position: relative;">
                            <span style="position: absolute; left: 0; color: #4CAF50;">✓</span>
                            检查周围<strong>无障碍物</strong>（建筑、树木、电线等）
                        </li>
                        <li style="margin-bottom: 10px; padding-left: 25px; position: relative;">
                            <span style="position: absolute; left: 0; color: #4CAF50;">✓</span>
                            确认<strong>电池电量充足</strong>（建议≥50%）
                        </li>
                        <li style="margin-bottom: 10px; padding-left: 25px; position: relative;">
                            <span style="position: absolute; left: 0; color: #4CAF50;">✓</span>
                            检查<strong>GPS信号良好</strong>（卫星数≥10）
                        </li>
                        <li style="margin-bottom: 10px; padding-left: 25px; position: relative;">
                            <span style="position: absolute; left: 0; color: #4CAF50;">✓</span>
                            确认<strong>天气条件适宜</strong>（无强风、降雨）
                        </li>
                        <li style="margin-bottom: 10px; padding-left: 25px; position: relative;">
                            <span style="position: absolute; left: 0; color: #4CAF50;">✓</span>
                            检查<strong>螺旋桨状态正常</strong>，无损坏
                        </li>
                    </ul>
                    <p style="margin-top: 20px; padding: 10px; background: #FFF3E0; border-left: 4px solid #FF9800; color: #E65100;">
                        <strong>重要提示：</strong>航点之间的距离不能超过<strong>5公里</strong>，系统会自动检测并提示。
                    </p>
                </div>
                <div style="display: flex; gap: 10px; justify-content: flex-end;">
                    <button id="cancelPreFlightCheck" style="
                        padding: 10px 20px;
                        background: #757575;
                        color: white;
                        border: none;
                        border-radius: 5px;
                        cursor: pointer;
                        font-size: 14px;
                    ">取消</button>
                    <button id="confirmPreFlightCheck" style="
                        padding: 10px 20px;
                        background: #4CAF50;
                        color: white;
                        border: none;
                        border-radius: 5px;
                        cursor: pointer;
                        font-size: 14px;
                        font-weight: bold;
                    ">已完成检查，开始规划</button>
                </div>
            </div>
        `;
        
        document.body.appendChild(checkDialog);
        
        // 绑定按钮事件
        document.getElementById('confirmPreFlightCheck').onclick = () => {
            document.body.removeChild(checkDialog);
            this.startManualWaypointPanel();
        };
        
        document.getElementById('cancelPreFlightCheck').onclick = () => {
            document.body.removeChild(checkDialog);
        };
    }
    
    // 实际打开航线绘制面板
    startManualWaypointPanel() {
        const panel = document.getElementById('manualWaypointPanel');
        panel.classList.add('active');
        this.showPhase('drawing');
        this.updateWaypointCount();
        this.updateProgressSteps(1); // 设置为第1步：输入航点
        // 自动开始绘制模式
        this.startDrawingMode();
    }

    // 关闭侧边栏
    closePanel() {
        const panel = document.getElementById('manualWaypointPanel');
        panel.classList.remove('active');
        this.stopDrawingMode();
        this.resetPanel();
    }

    // 处理无人机型号切换
    onDroneModelChange(selectedModel) {
        this.selectedDroneModel = selectedModel;
        console.log('选择的无人机型号:', selectedModel);
        
        if (selectedModel === 'M3D') {
            // M3D选中时显示现有功能
            this.enableM3DFeatures();
        } else if (selectedModel === 'M3E') {
            // M3E选中时启用M3E功能
            this.enableM3EFeatures();
        }
    }

    // 启用M3D功能
    enableM3DFeatures() {
        // M3D功能已经是默认实现，这里可以添加特定的M3D配置
        console.log('启用M3D无人机功能');
        // 确保所有功能按钮可用
        const drawingPhase = document.getElementById('drawingPhase');
        const hoverTimePhase = document.getElementById('hoverTimePhase');
        if (drawingPhase) drawingPhase.style.opacity = '1';
        if (hoverTimePhase) hoverTimePhase.style.opacity = '1';
    }

    // 启用M3E功能
    enableM3EFeatures() {
        // M3E功能与M3D基本相同，只是后端会生成不同的KMZ文件
        console.log('启用M3E无人机功能');
        // 确保所有功能按钮可用
        const drawingPhase = document.getElementById('drawingPhase');
        const hoverTimePhase = document.getElementById('hoverTimePhase');
        if (drawingPhase) drawingPhase.style.opacity = '1';
        if (hoverTimePhase) hoverTimePhase.style.opacity = '1';
    }

    // 显示M3E即将支持的提示（已弃用，保留以防需要）
    showM3EComingSoon() {
        console.log('M3E功能即将支持');
        // 暂时禁用功能按钮，显示提示
        alert('M3E无人机功能即将支持，敬请期待！');
        // 切换回M3D
        const m3dRadio = document.querySelector('input[name="droneModel"][value="M3D"]');
        if (m3dRadio) {
            m3dRadio.checked = true;
            this.selectedDroneModel = 'M3D';
        }
    }

    // 显示指定阶段
    showPhase(phase) {
        // 隐藏所有阶段
        document.getElementById('drawingPhase').style.display = 'none';
        document.getElementById('hoverTimePhase').style.display = 'none';
        document.getElementById('uploadPhase').style.display = 'none';
        
        // 显示指定阶段
        document.getElementById(phase + 'Phase').style.display = 'block';
    }

    // 开始绘制模式
    startDrawingMode() {
        if (!window.map) {
            alert('地图未初始化，请稍后再试');
            return;
        }

        this.isDrawingMode = true;
        this.lastClickTime = 0; // 添加防重复点击时间戳
        
        // 移除之前的监听器（如果存在）
        if (this.mapClickListener && window.map) {
            window.map.removeEventListener('click', this.mapClickListener);
            this.mapClickListener = null;
        }
        
        // 添加地图点击监听器
        this.mapClickListener = (e) => {
            console.log('地图点击事件触发', e);
            
            // 防重复点击：如果距离上次点击时间小于500ms，则忽略
            const currentTime = Date.now();
            if (currentTime - this.lastClickTime < 500) {
                console.log('忽略重复点击，时间间隔:', currentTime - this.lastClickTime);
                return;
            }
            this.lastClickTime = currentTime;
            
            if (this.isDrawingMode) {
                console.log('添加航点:', e.lnglat);
                this.addWaypoint(e.lnglat);
            }
        };
        
        window.map.addEventListener('click', this.mapClickListener);

        // 更改鼠标样式
        window.map.getContainer().style.cursor = 'crosshair';
        
        // 显示绘制指示器
        const indicator = document.getElementById('drawingIndicator');
        indicator.classList.add('active');
        
        // 更新UI
        this.showPhase('drawing');
    }

    // 停止绘制模式
    stopDrawingMode() {
        this.isDrawingMode = false;
        
        if (this.mapClickListener && window.map) {
            window.map.removeEventListener('click', this.mapClickListener);
            this.mapClickListener = null;
        }

        if (window.map) {
            window.map.getContainer().style.cursor = '';
        }

        // 隐藏绘制指示器
        const indicator = document.getElementById('drawingIndicator');
        indicator.classList.remove('active');
    }

    // 添加航点
    addWaypoint(lnglat) {
        console.log('addWaypoint方法被调用，当前航点数量:', this.waypoints.length);
        
        const waypoint = {
            lng: lnglat.lng,
            lat: lnglat.lat,
            hoverTime: 5, // 默认悬停时间5秒
            height: 100, // 默认高度100米
            pitchAngle: -90 // 默认俯仰角-90度
        };
        
        // 如果已有航点，检查与最后一个航点的距离
        if (this.waypoints.length > 0) {
            const lastWaypoint = this.waypoints[this.waypoints.length - 1];
            const distance = this.calculateDistance(
                lastWaypoint.lat, lastWaypoint.lng,
                waypoint.lat, waypoint.lng
            );
            
            console.log(`与上一个航点的距离: ${distance.toFixed(2)}米`);
            
            if (distance > this.MAX_WAYPOINT_DISTANCE) {
                // 显示警告提示
                this.showDistanceWarning(distance);
                return; // 不添加此航点
            }
            
            // 如果距离接近限制（4-5公里），显示提醒
            if (distance > 4000 && distance <= this.MAX_WAYPOINT_DISTANCE) {
                this.showDistanceReminder(distance);
            }
        }

        this.waypoints.push(waypoint);
        console.log('航点已添加到数组，新的航点数量:', this.waypoints.length);

        // 创建并添加标记到地图
        const marker = this.createWaypointMarker(lnglat, this.waypoints.length - 1);
        this.waypointMarkers.push(marker);
        window.map.addOverLay(marker);
        console.log('标记已添加到地图');

        // 更新界面
        this.updateWaypointCount();
        this.updateFinishButton();

        console.log(`添加航点 ${this.waypoints.length}: ${waypoint.lng.toFixed(6)}, ${waypoint.lat.toFixed(6)}`);
    }
    
    // 计算两点之间的距离（米）- 使用Haversine公式
    calculateDistance(lat1, lon1, lat2, lon2) {
        const R = 6371000; // 地球半径（米）
        const dLat = this.toRadians(lat2 - lat1);
        const dLon = this.toRadians(lon2 - lon1);
        
        const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
                  Math.cos(this.toRadians(lat1)) * Math.cos(this.toRadians(lat2)) *
                  Math.sin(dLon / 2) * Math.sin(dLon / 2);
        
        const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
        const distance = R * c;
        
        return distance;
    }
    
    // 角度转弧度
    toRadians(degrees) {
        return degrees * Math.PI / 180;
    }
    
    // 显示距离超限警告
    showDistanceWarning(distance) {
        const warningDiv = document.createElement('div');
        warningDiv.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.3);
            z-index: 10001;
            max-width: 400px;
            border-left: 5px solid #f44336;
        `;
        
        warningDiv.innerHTML = `
            <h3 style="color: #f44336; margin-bottom: 15px; display: flex; align-items: center;">
                <span style="font-size: 24px; margin-right: 10px;">⚠️</span>
                航点距离超限
            </h3>
            <p style="margin-bottom: 15px; line-height: 1.6; color: #333;">
                该航点与上一个航点的距离为 <strong style="color: #f44336;">${(distance / 1000).toFixed(2)}公里</strong>，
                超过了最大允许距离 <strong>5公里</strong>。
            </p>
            <p style="margin-bottom: 20px; padding: 10px; background: #FFF3E0; border-radius: 5px; font-size: 14px; color: #E65100;">
                💡 建议：请在两个航点之间添加中间航点，或选择距离更近的位置。
            </p>
            <button id="closeWarning" style="
                width: 100%;
                padding: 10px;
                background: #4CAF50;
                color: white;
                border: none;
                border-radius: 5px;
                cursor: pointer;
                font-size: 14px;
                font-weight: bold;
            ">我知道了</button>
        `;
        
        document.body.appendChild(warningDiv);
        
        document.getElementById('closeWarning').onclick = () => {
            document.body.removeChild(warningDiv);
        };
        
        // 3秒后自动关闭
        setTimeout(() => {
            if (document.body.contains(warningDiv)) {
                document.body.removeChild(warningDiv);
            }
        }, 5000);
    }
    
    // 显示距离接近限制的提醒
    showDistanceReminder(distance) {
        const reminderDiv = document.createElement('div');
        reminderDiv.style.cssText = `
            position: fixed;
            top: 100px;
            right: 20px;
            background: #FFF3E0;
            padding: 15px 20px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.2);
            z-index: 10001;
            max-width: 300px;
            border-left: 4px solid #FF9800;
            animation: slideIn 0.3s ease-out;
        `;
        
        reminderDiv.innerHTML = `
            <div style="display: flex; align-items: start;">
                <span style="font-size: 20px; margin-right: 10px;">⚡</span>
                <div>
                    <strong style="color: #E65100; display: block; margin-bottom: 5px;">距离提醒</strong>
                    <p style="margin: 0; font-size: 13px; color: #666;">
                        当前航点距离上一个航点 <strong>${(distance / 1000).toFixed(2)}公里</strong>，
                        接近5公里限制。
                    </p>
                </div>
            </div>
        `;
        
        // 添加动画样式
        const style = document.createElement('style');
        style.textContent = `
            @keyframes slideIn {
                from {
                    transform: translateX(400px);
                    opacity: 0;
                }
                to {
                    transform: translateX(0);
                    opacity: 1;
                }
            }
        `;
        document.head.appendChild(style);
        
        document.body.appendChild(reminderDiv);
        
        // 3秒后自动关闭
        setTimeout(() => {
            if (document.body.contains(reminderDiv)) {
                reminderDiv.style.animation = 'slideIn 0.3s ease-out reverse';
                setTimeout(() => {
                    if (document.body.contains(reminderDiv)) {
                        document.body.removeChild(reminderDiv);
                    }
                }, 300);
            }
        }, 3000);
    }

    // 显示航点信息
    showWaypointInfo(index) {
        const waypoint = this.waypoints[index];
        if (waypoint) {
            alert(`航点 ${index + 1}\n经度: ${waypoint.lng.toFixed(6)}\n纬度: ${waypoint.lat.toFixed(6)}\n悬停时间: ${waypoint.hoverTime}秒`);
        }
    }

    // 清除所有航点
    clearWaypoints() {
        // 从地图移除所有标记
        this.waypointMarkers.forEach(marker => {
            window.map.removeOverLay(marker);
        });

        this.waypoints = [];
        this.waypointMarkers = [];
        this.updateWaypointCount();
        this.updateFinishButton();
        console.log('已清除所有航点');
    }

    // 更新航点数量显示
    updateWaypointCount() {
        document.getElementById('waypointCount').textContent = this.waypoints.length;
        this.updateFinishButton();
    }

    // 更新绘制完成按钮状态
    updateFinishButton() {
        const finishBtn = document.getElementById('finishDrawingBtn');
        const count = this.waypoints.length;
        
        if (count === 0) {
            finishBtn.textContent = '完成绘制 (0个航点)';
            finishBtn.disabled = true;
        } else if (count === 1) {
            finishBtn.textContent = `完成绘制 (${count}个航点) - 至少需要2个`;
            finishBtn.disabled = true;
        } else {
            finishBtn.textContent = `完成绘制 (${count}个航点)`;
            finishBtn.disabled = false;
        }
    }

    // 完成绘制，进入悬停时间设置阶段
    finishDrawing() {
        if (this.waypoints.length === 0) {
            alert('请至少添加一个航点');
            return;
        }

        this.stopDrawingMode();
        
        // 切换到悬停时间设置界面
        this.showPhase('hoverTime');
        this.updateProgressSteps(2); // 设置为第2步：设置悬停时间
        
        this.createHoverTimeSettings();
    }

    // 创建悬停时间设置界面
    createHoverTimeSettings() {
        const container = document.getElementById('waypointTimeSettings');
        container.innerHTML = '';

        this.waypoints.forEach((waypoint, index) => {
            const settingDiv = document.createElement('div');
            settingDiv.className = 'waypoint-setting';
            
            // 根据无人机型号显示不同的设置选项
            if (this.selectedDroneModel === 'M3E') {
                settingDiv.innerHTML = `
                    <div class="waypoint-header">
                        <strong>航点 ${index + 1}</strong> 
                        <span class="coordinates">(${waypoint.lng.toFixed(6)}, ${waypoint.lat.toFixed(6)})</span>
                    </div>
                    <div class="setting-row">
                        <label>悬停时间:</label>
                        <input type="number" 
                               id="hoverTime_${index}" 
                               value="${waypoint.hoverTime}" 
                               min="1" 
                               max="300" 
                               step="1">
                        <span>秒</span>
                    </div>
                    <div class="setting-row">
                        <label>飞行高度:</label>
                        <input type="number" 
                               id="height_${index}" 
                               value="${waypoint.height}" 
                               min="10" 
                               max="500" 
                               step="1">
                        <span>米</span>
                    </div>
                    <div class="setting-row">
                        <label>云台俯仰角:</label>
                        <input type="number" 
                               id="pitchAngle_${index}" 
                               value="${waypoint.pitchAngle}" 
                               min="-90" 
                               max="30" 
                               step="1">
                        <span>度 (范围: -90° 到 +30°)</span>
                    </div>
                `;
            } else {
                // M3D机型显示悬停时间、高度和俯仰角设置
                settingDiv.innerHTML = `
                    <div class="waypoint-header">
                        <strong>航点 ${index + 1}</strong> 
                        <span class="coordinates">(${waypoint.lng.toFixed(6)}, ${waypoint.lat.toFixed(6)})</span>
                    </div>
                    <div class="setting-row">
                        <label>悬停时间:</label>
                        <input type="number" 
                               id="hoverTime_${index}" 
                               value="${waypoint.hoverTime}" 
                               min="1" 
                               max="300" 
                               step="1">
                        <span>秒</span>
                    </div>
                    <div class="setting-row">
                        <label>飞行高度:</label>
                        <input type="number" 
                               id="height_${index}" 
                               value="${waypoint.height}" 
                               min="10" 
                               max="500" 
                               step="1">
                        <span>米</span>
                    </div>
                    <div class="setting-row">
                        <label>云台俯仰角:</label>
                        <input type="number" 
                               id="pitchAngle_${index}" 
                               value="${waypoint.pitchAngle}" 
                               min="-90" 
                               max="30" 
                               step="1">
                        <span>度 (范围: -90° 到 +30°)</span>
                    </div>
                `;
            }
            
            container.appendChild(settingDiv);

            // 绑定悬停时间输入事件
            document.getElementById(`hoverTime_${index}`).addEventListener('change', (e) => {
                const time = parseInt(e.target.value);
                if (time >= 1 && time <= 300) {
                    this.waypoints[index].hoverTime = time;
                } else {
                    e.target.value = waypoint.hoverTime;
                    alert('悬停时间必须在1-300秒之间');
                }
            });

            // 为M3E和M3D机型绑定高度和俯仰角输入事件
            if (this.selectedDroneModel === 'M3E' || this.selectedDroneModel === 'M3D') {
                // 高度输入事件
                document.getElementById(`height_${index}`).addEventListener('change', (e) => {
                    const height = parseInt(e.target.value);
                    if (height >= 10 && height <= 500) {
                        this.waypoints[index].height = height;
                    } else {
                        e.target.value = waypoint.height;
                        alert('飞行高度必须在10-500米之间');
                    }
                });

                // 俯仰角输入事件
                document.getElementById(`pitchAngle_${index}`).addEventListener('change', (e) => {
                    const pitchAngle = parseInt(e.target.value);
                    if (pitchAngle >= -90 && pitchAngle <= 30) {
                        this.waypoints[index].pitchAngle = pitchAngle;
                    } else {
                        e.target.value = waypoint.pitchAngle;
                        alert('云台俯仰角必须在-90到30度之间');
                    }
                });
            }
        });
    }

    // 返回绘制阶段
    backToDrawing() {
        this.showPhase('drawing');
        this.updateProgressSteps(1); // 返回第1步：输入航点
        this.startDrawingMode();
    }

    // 上传航线数据
    async uploadRoute() {
        if (this.waypoints.length === 0) {
            alert('没有航点数据可上传');
            return;
        }

        // 显示上传进度
        this.showPhase('upload');
        this.updateProgressSteps(3); // 设置为第3步：上传

        try {
            // 准备上传数据，包含无人机型号信息
            const routeData = {
                droneModel: this.selectedDroneModel, // 添加无人机型号
                waypoints: this.waypoints.map(wp => ({
                    longitude: wp.lng,
                    latitude: wp.lat,
                    hoverTime: wp.hoverTime,
                    height: wp.height || 100, // 高度，默认100米
                    pitchAngle: wp.pitchAngle || -90 // 俯仰角，默认-90度
                }))
            };

            console.log('准备上传航线数据:', routeData);

            // 更新进度条
            const progressFill = document.querySelector('.progress-fill');
            if (progressFill) {
                progressFill.style.width = '50%';
            }

            // 发送到后端
            const response = await fetch('http://localhost:8080/api/manual_route/upload', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(routeData)
            });

            if (progressFill) {
                progressFill.style.width = '100%';
            }

            if (response.ok) {
                const result = await response.json();
                
                // 保存上传的KMZ文件信息
                this.lastUploadedKmz = {
                    filename: result.data.kmzFilename,
                    kmzPath: result.data.kmzPath,
                    downloadUrl: result.data.downloadUrl,
                    routeName: result.data.routeName,
                    droneModel: result.data.droneModel
                };
                
                // 显示成功消息和传输按钮
                this.showUploadSuccessWithTransfer(result.data);
            } else {
                const error = await response.text();
                throw new Error(`上传失败: ${error}`);
            }
        } catch (error) {
            console.error('上传航线失败:', error);
            alert(`上传失败: ${error.message}`);
            
            // 返回到悬停时间设置界面
            this.showPhase('hoverTime');
        }
    }

    // 显示上传成功消息和传输按钮
    showUploadSuccessWithTransfer(data) {
        const successDialog = document.createElement('div');
        successDialog.style.cssText = `
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.7);
            z-index: 10000;
            display: flex;
            align-items: center;
            justify-content: center;
        `;
        
        successDialog.innerHTML = `
            <div style="
                background: white;
                padding: 30px;
                border-radius: 10px;
                max-width: 500px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.3);
            ">
                <h2 style="color: #4CAF50; margin-bottom: 20px; text-align: center;">
                    ✅ 航线上传成功
                </h2>
                <div style="margin-bottom: 20px; line-height: 1.8; color: #333;">
                    <p><strong>无人机型号:</strong> ${data.droneModel}</p>
                    <p><strong>航点数量:</strong> ${data.waypointCount}</p>
                    <p><strong>KMZ文件:</strong> ${data.kmzFilename}</p>
                    ${data.uploadedToSikong2 ? '<p style="color: #4CAF50;"><strong>✓ 已上传到司空2平台</strong></p>' : ''}
                </div>
                <div style="display: flex; gap: 10px; justify-content: flex-end;">
                    <button id="closeSuccessDialog" style="
                        padding: 10px 20px;
                        background: #757575;
                        color: white;
                        border: none;
                        border-radius: 5px;
                        cursor: pointer;
                        font-size: 14px;
                    ">关闭</button>
                    <button id="transferKmzBtn" style="
                        padding: 10px 20px;
                        background: #FF6B6B;
                        color: white;
                        border: none;
                        border-radius: 5px;
                        cursor: pointer;
                        font-size: 14px;
                        font-weight: bold;
                    ">🚁 传输KMZ文件</button>
                </div>
            </div>
        `;
        
        document.body.appendChild(successDialog);
        
        // 绑定按钮事件
        document.getElementById('closeSuccessDialog').onclick = () => {
            document.body.removeChild(successDialog);
            this.closePanel();
        };
        
        document.getElementById('transferKmzBtn').onclick = () => {
            document.body.removeChild(successDialog);
            this.transferKmzFile();
        };
    }

    // 传输KMZ文件到接收方
    async transferKmzFile() {
        if (!this.lastUploadedKmz) {
            alert('没有可传输的KMZ文件，请先上传航线');
            return;
        }

        try {
            console.log('🚀 开始传输手动航线KMZ文件');
            console.log('   文件名:', this.lastUploadedKmz.filename);
            console.log('   文件路径:', this.lastUploadedKmz.kmzPath);
            
            // 使用文件路径而不是下载URL
            const kmzPath = this.lastUploadedKmz.kmzPath;
            
            // 显示加载提示
            const loadingMsg = document.createElement('div');
            loadingMsg.id = 'transferKMZLoading';
            loadingMsg.style.cssText = `
                position: fixed;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                background: rgba(0, 0, 0, 0.8);
                color: white;
                padding: 20px 40px;
                border-radius: 8px;
                z-index: 10002;
                font-size: 16px;
            `;
            loadingMsg.textContent = '正在传输KMZ文件到接收方...';
            document.body.appendChild(loadingMsg);
            
            // 通过后端API发送文件
            const sendUrl = 'http://localhost:8080/api/kmz/send';
            console.log(`📤 通过后端API发送: ${sendUrl}`);
            
            const response = await fetch(sendUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    kmz_path: kmzPath,  // 使用文件路径
                    cluster_id: 'manual_route',
                    filename: this.lastUploadedKmz.filename,
                    receiver_ip: '192.168.8.6',  // 接收方IP
                    receiver_port: 8080  // 接收方端口
                })
            });
            
            // 移除加载提示
            if (loadingMsg.parentNode) {
                loadingMsg.parentNode.removeChild(loadingMsg);
            }
            
            if (!response.ok) {
                throw new Error(`传输失败: HTTP ${response.status}`);
            }
            
            const result = await response.json();
            console.log('📥 接收方响应:', result);
            
            if (result.success) {
                alert(`✅ 手动航线已传输成功！\n\n航线名称: ${this.lastUploadedKmz.routeName}\n文件: ${this.lastUploadedKmz.filename}\n接收方: 192.168.8.6:8080`);
                this.closePanel();
            } else {
                throw new Error(result.message || '接收方返回失败');
            }
            
        } catch (error) {
            console.error('❌ 传输KMZ文件失败:', error);
            
            // 移除加载提示
            const loadingMsg = document.getElementById('transferKMZLoading');
            if (loadingMsg && loadingMsg.parentNode) {
                loadingMsg.parentNode.removeChild(loadingMsg);
            }
            
            alert(`❌ 传输失败: ${error.message}\n\n请检查:\n1. 接收方服务器是否启动 (192.168.8.6:8080)\n2. 网络连接是否正常\n3. 防火墙是否开放端口`);
        }
    }

    // 重置侧边栏状态
    resetPanel() {
        this.showPhase('drawing');
        this.clearWaypoints();
        document.getElementById('routeName').value = '';
        
        // 重置进度条
        const progressFill = document.querySelector('.progress-fill');
        if (progressFill) {
            progressFill.style.width = '0%';
        }
    }

    // 更新进度条状态
    updateProgressSteps(currentStep) {
        // 重置所有步骤状态
        for (let i = 1; i <= 3; i++) {
            const step = document.getElementById(`step${i}`);
            if (step) {
                step.classList.remove('active', 'completed');
                
                if (i < currentStep) {
                    step.classList.add('completed');
                } else if (i === currentStep) {
                    step.classList.add('active');
                }
            }
        }
    }
}

// 关闭侧边栏的全局函数（保持向后兼容）
function closeManualWaypointModal() {
    if (window.manualWaypointManager) {
        window.manualWaypointManager.closePanel();
    }
}

// 初始化手动航线管理器
document.addEventListener('DOMContentLoaded', function() {
    // 等待地图初始化完成后再创建管理器
    const checkMapReady = () => {
        if (window.map) {
            window.manualWaypointManager = new ManualWaypointManager();
            console.log('手动航线绘制功能已初始化');
        } else {
            setTimeout(checkMapReady, 100);
        }
    };
    
    checkMapReady();
});