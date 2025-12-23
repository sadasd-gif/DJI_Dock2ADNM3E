/**
 * 航点提取服务
 * 处理图斑航点的获取和展示
 */

class WaypointExtractor {
    constructor() {
        // 基础API地址
        this.apiBaseUrl = 'http://localhost:8080';
        // 后端静态资源URL
        this.staticBaseUrl = 'http://localhost:8080';
        // KMZ接收方配置
        this.receiverConfig = {
            ip: '192.168.8.6',
            port: 8080,
            endpoint: '/api/receive_kmz'
        };
        // 当前航点数据
        this.currentWaypoints = null;
        // 模态框状态
        this.isMinimized = false;
        // 当前任务标识（用于检测任务切换）
        this.currentTaskKey = null;
        // 批量图斑数据存储
        this.batchPolygonsData = [];
        // 编辑后的航点数据（按聚类存储）
        this.editedWaypoints = {};
        // 航点标记对象（用于更新和删除）
        this.waypointMarkers = {};
        // 航点编辑模式
        this.isEditMode = false;
        // 当前编辑的航点
        this.currentEditingWaypoint = null;
        // 地图点击处理器
        this.mapClickHandler = null;
        // 初始化
        console.log('WaypointExtractor初始化完成，API基础URL:', this.apiBaseUrl);
        this.createWaypointsModal();
        this.createRouteOptionsModal(); // 添加新的模态框
        this.createCancelPreviewButton(); // 添加取消预览按钮
        this.createWaypointEditDialog(); // 创建航点编辑对话框
    }

    /**
     * 发送KMZ文件（带航点数据）- 从保存的结果中提取
     * @param {number} clusterIndex 聚类索引
     */
    async sendKMZWithWaypoints(clusterIndex) {
        if (!this.currentRouteResults || !this.currentRouteResults[clusterIndex]) {
            console.error('❌ 找不到聚类数据:', clusterIndex);
            alert('找不到航线数据，请重新生成航线');
            return;
        }
        
        const result = this.currentRouteResults[clusterIndex];
        const kmzFile = result.kmz_file || {};
        const kmzUrl = kmzFile.url || '';
        const clusterId = result.cluster_id || `cluster${clusterIndex + 1}`;
        const filename = kmzFile.name || kmzFile.filename || `${clusterId}.kmz`;
        const waypoints = result.waypoints || [];
        
        console.log(`📤 准备发送聚类 ${clusterIndex + 1} 的KMZ文件`);
        console.log(`   航点数量: ${waypoints.length}`);
        
        // 调用原始的发送方法
        await this.sendKMZToReceiver(kmzUrl, clusterId, filename, waypoints);
    }

    /**
     * 发送KMZ文件到接收方
     * @param {string} kmzUrl KMZ文件URL
     * @param {string} clusterId 聚类ID
     * @param {string} filename 文件名
     * @param {Array} waypoints 航点数据数组
     */
    async sendKMZToReceiver(kmzUrl, clusterId, filename, waypoints = null) {
        try {
            console.log(`🚀 开始发送KMZ文件到接收方`);
            console.log(`   文件URL: ${kmzUrl}`);
            console.log(`   聚类ID: ${clusterId}`);
            console.log(`   接收方: ${this.receiverConfig.ip}:${this.receiverConfig.port}`);
            
            // 显示加载提示
            const loadingMsg = document.createElement('div');
            loadingMsg.id = 'sendKMZLoading';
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
            loadingMsg.textContent = '正在发送KMZ文件到接收方...';
            document.body.appendChild(loadingMsg);
            
            // 🎯 设置照片上传服务的任务信息（必须在启用拍照之前）
            if (waypoints && waypoints.length > 0) {
                console.log(`📸 设置照片服务任务信息，航点数量: ${waypoints.length}`);
                
                try {
                    // 🔥 新的映射逻辑：利用 center 字段建立图斑-航点映射
                    const plot_waypoint_mapping = {};
                    
                    console.log('🔍 开始建立图斑-航点映射...');
                    console.log('   centerToPlotMap:', this.centerToPlotMap);
                    
                    waypoints.forEach((wp, index) => {
                        // 跳过聚类中心点（center为null或undefined）
                        if (!wp.center) {
                            console.log(`   航点${index}: 聚类中心点，跳过`);
                            return;
                        }
                        
                        // 根据 center 坐标查找对应的 spot_code（可能是数组）
                        const centerKey = `${wp.center[0]},${wp.center[1]}`;
                        const plotIds = this.centerToPlotMap[centerKey];
                        
                        if (plotIds) {
                            // 🔥 支持一个center对应多个spotCode的情况（数组）
                            const plotIdArray = Array.isArray(plotIds) ? plotIds : [plotIds];
                            
                            plotIdArray.forEach(plotId => {
                                if (!plot_waypoint_mapping[plotId]) {
                                    plot_waypoint_mapping[plotId] = [];
                                }
                                plot_waypoint_mapping[plotId].push(index);
                                console.log(`   航点${index}: center=${centerKey} → plot_id=${plotId}`);
                            });
                        } else {
                            console.warn(`   航点${index}: 未找到匹配的图斑，center=${centerKey}`);
                        }
                    });
                    
                    console.log(`📊 图斑-航点映射完成:`, plot_waypoint_mapping);
                    
                    // 调用设置任务信息API
                    const taskResponse = await fetch(`${this.apiBaseUrl}/api/photo/set_task`, {
                        method: 'POST',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({
                            task_info: {
                                cluster_id: clusterId,
                                task_name: filename
                            },
                            waypoints: waypoints.map(wp => ({
                                lng: wp.lng || wp.longitude,
                                lat: wp.lat || wp.latitude,
                                alt: wp.alt || wp.altitude || 135
                            })),
                            plot_waypoint_mapping: plot_waypoint_mapping
                        })
                    });
                    
                    if (taskResponse.ok) {
                        const taskResult = await taskResponse.json();
                        if (taskResult.success) {
                            console.log(`✅ 照片服务任务信息已设置成功`);
                        } else {
                            console.warn(`⚠️ 设置照片服务任务信息失败: ${taskResult.message}`);
                        }
                    } else {
                        console.warn(`⚠️ 照片服务任务信息API调用失败: HTTP ${taskResponse.status}`);
                    }
                } catch (photoTaskError) {
                    console.error('❌ 设置照片服务任务信息失败:', photoTaskError);
                    // 不中断主流程，继续执行
                }
            }
            
            // 🎯 启用航点自动拍照功能
            if (waypoints && waypoints.length > 0) {
                console.log(`📸 启用航点自动拍照，航点数量: ${waypoints.length}`);
                
                try {
                    // 转换航点格式为后端需要的格式
                    const formattedWaypoints = waypoints.map(wp => ({
                        longitude: wp.lng || wp.longitude,
                        latitude: wp.lat || wp.latitude,
                        altitude: wp.alt || wp.altitude || 135
                    }));
                    
                    // 固定的RTSP URL
                    const rtspUrl = 'rtsp://djiuser:123456@192.168.8.6:8554/streaming/live/1';
                    
                    console.log(`📤 调用航点拍照API，RTSP URL: ${rtspUrl}`);
                    console.log(`📍 航点坐标:`, formattedWaypoints);
                    
                    const photoResponse = await fetch(`${this.apiBaseUrl}/api/waypoint_photo/enable`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({
                            rtsp_url: rtspUrl,
                            waypoints: formattedWaypoints,
                            distance_threshold: 5.0  // 5米距离阈值
                        })
                    });
                    
                    if (photoResponse.ok) {
                        const photoResult = await photoResponse.json();
                        if (photoResult.success) {
                            console.log(`✅ 航点自动拍照已启用，航点数: ${photoResult.waypoint_count}`);
                        } else {
                            console.warn(`⚠️ 启用航点拍照失败: ${photoResult.message}`);
                        }
                    } else {
                        console.warn(`⚠️ 航点拍照API调用失败: HTTP ${photoResponse.status}`);
                    }
                } catch (photoError) {
                    console.error('❌ 启用航点拍照失败:', photoError);
                    // 不中断主流程，继续发送KMZ文件
                }
            }
            
            // 通过后端API发送文件（避免CORS问题）
            const sendUrl = `${this.apiBaseUrl}/api/kmz/send`;
            console.log(`📤 通过后端API发送: ${sendUrl}`);
            
            const response = await fetch(sendUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    kmz_url: kmzUrl,
                    cluster_id: clusterId,
                    filename: filename,
                    receiver_ip: this.receiverConfig.ip,
                    receiver_port: this.receiverConfig.port
                })
            });
            
            // 移除加载提示
            if (loadingMsg.parentNode) {
                loadingMsg.parentNode.removeChild(loadingMsg);
            }
            
            if (!response.ok) {
                throw new Error(`发送失败: HTTP ${response.status}`);
            }
            
            const result = await response.json();
            console.log('📥 接收方响应:', result);
            
            if (result.success) {
                const message = waypoints && waypoints.length > 0
                    ? `✅ 航线任务已发送成功！\n\n聚类: ${clusterId}\n文件: ${filename}\n接收方: ${this.receiverConfig.ip}:${this.receiverConfig.port}\n\n📸 航点自动拍照已启用\n航点数量: ${waypoints.length}`
                    : `✅ 航线任务已发送成功！\n\n聚类: ${clusterId}\n文件: ${filename}\n接收方: ${this.receiverConfig.ip}:${this.receiverConfig.port}`;
                alert(message);
            } else {
                throw new Error(result.message || '接收方返回失败');
            }
            
        } catch (error) {
            console.error('❌ 发送KMZ文件失败:', error);
            
            // 移除加载提示
            const loadingMsg = document.getElementById('sendKMZLoading');
            if (loadingMsg && loadingMsg.parentNode) {
                loadingMsg.parentNode.removeChild(loadingMsg);
            }
            
            alert(`❌ 发送失败: ${error.message}\n\n请检查:\n1. 接收方服务器是否启动 (${this.receiverConfig.ip}:${this.receiverConfig.port})\n2. 网络连接是否正常\n3. 防火墙是否开放端口`);
        }
    }

    /**
     * 批量显示多个图斑
     * @param {Array} tasks 任务列表
     */
    async batchShowPolygons(tasks) {
        console.log('🎯 开始批量显示图斑，任务数:', tasks.length);
        
        // 清理之前的显示
        this.clearMapDisplay();
        this.batchPolygonsData = [];
        
        // 显示加载提示
        const loadingMsg = document.createElement('div');
        loadingMsg.id = 'batchLoadingMsg';
        loadingMsg.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(0, 0, 0, 0.8);
            color: white;
            padding: 20px 40px;
            border-radius: 10px;
            z-index: 10000;
            font-size: 16px;
        `;
        loadingMsg.innerHTML = `
            <div style="text-align: center;">
                <div class="loader" style="margin: 0 auto 15px;"></div>
                <p>正在加载图斑数据...</p>
                <p id="loadingProgress">0 / ${tasks.length}</p>
            </div>
        `;
        document.body.appendChild(loadingMsg);
        
        try {
            // 批量获取图斑边界数据
            let successCount = 0;
            let failCount = 0;
            const failedTasks = []; // 记录失败的图斑
            
            for (let i = 0; i < tasks.length; i++) {
                const task = tasks[i];
                const progressEl = document.getElementById('loadingProgress');
                if (progressEl) {
                    progressEl.textContent = `${i + 1} / ${tasks.length}`;
                }
                
                try {
                    // 🔧 检查是否已经有rings_data（来自processLocalShpBatch）
                    if (task.rings_data) {
                        console.log(`📦 使用预加载的图斑数据: ${task.spot_code}`);
                        this.batchPolygonsData.push({
                            task: task,
                            rings: task.rings_data,
                            tbbsm: task.tbbsm
                        });
                        successCount++;
                        continue;  // 跳过API调用
                    }
                    
                    // 检查是否为本地SHP
                    const isLocalShp = task.is_local_shp || false;
                    const shpFile = task.shp_file || '';
                    
                    // 根据是否为本地SHP选择不同的API端点
                    const apiEndpoint = isLocalShp ? '/api/task/process_local_shp' : '/api/waypoint/extract';
                    
                    console.log(`🔍 正在获取图斑 ${task.spot_code} (tbbsm=${task.tbbsm}, xzqdm=${task.xzqdm}, isLocalShp=${isLocalShp}, shpFile=${shpFile})`);
                    console.log(`🔍 使用API端点: ${apiEndpoint}`);
                    
                    // 构建请求体
                    const requestBody = {
                        taskId: task.id,
                        spotCode: task.spot_code,
                        tbbsm: task.tbbsm,
                        xzqdm: task.xzqdm
                    };
                    
                    // 如果是本地SHP，添加shp_file参数
                    if (isLocalShp && shpFile) {
                        requestBody.shp_file = shpFile;
                    }
                    
                    const response = await fetch(`${this.apiBaseUrl}${apiEndpoint}`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify(requestBody)
                    });
                    
                    if (response.ok) {
                        const data = await response.json();
                        console.log(`📥 图斑 ${task.spot_code} API响应:`, data);
                        
                        // 检查rings字段是否存在且不为空
                        if (data.success && data.data && data.data.rings && data.data.rings.trim() !== '') {
                            // 🔧 如果是本地SHP，需要解析rings并拆分为多个任务
                            if (isLocalShp) {
                                const ringsData = JSON.parse(data.data.rings);
                                console.log(`📊 本地SHP包含 ${ringsData.rings.length} 个图斑`);
                                
                                // 将每个ring作为独立任务添加
                                ringsData.rings.forEach((ring, index) => {
                                    this.batchPolygonsData.push({
                                        task: {
                                            ...task,
                                            spot_code: `${task.spot_code}_图斑${index + 1}`,
                                            tbbsm: `${task.tbbsm}_图斑${index + 1}`
                                        },
                                        rings: JSON.stringify({rings: [ring]}),
                                        tbbsm: `${task.tbbsm}_图斑${index + 1}`
                                    });
                                });
                                successCount += ringsData.rings.length;
                                console.log(`✅ 成功将 ${task.spot_code} 拆分为 ${ringsData.rings.length} 个独立图斑`);
                            } else {
                                // 普通任务，直接添加
                                this.batchPolygonsData.push({
                                    task: task,
                                    rings: data.data.rings,
                                    tbbsm: data.data.tbbsm
                                });
                                successCount++;
                                console.log(`✅ 成功获取图斑 ${task.spot_code} 的边界数据`);
                            }
                        } else {
                            failCount++;
                            const reason = !data.success ? `请求失败: ${data.message || '未知原因'}` :
                                          !data.data ? '无数据' :
                                          !data.data.rings ? '无rings字段' :
                                          '边界数据为空';
                            console.warn(`⚠️ 跳过图斑 ${task.spot_code} (tbbsm=${task.tbbsm}): ${reason}`);
                            failedTasks.push({
                                spotCode: task.spot_code,
                                tbbsm: task.tbbsm,
                                xzqdm: task.xzqdm,
                                reason: reason
                            });
                        }
                    } else {
                        failCount++;
                        const errorText = await response.text();
                        console.error(`❌ 获取图斑 ${task.spot_code} 失败: HTTP ${response.status}, ${errorText}`);
                        failedTasks.push({
                            spotCode: task.spot_code,
                            tbbsm: task.tbbsm,
                            xzqdm: task.xzqdm,
                            reason: `HTTP ${response.status}`
                        });
                    }
                } catch (error) {
                    failCount++;
                    console.error(`❌ 获取图斑 ${task.spot_code} 异常:`, error);
                    failedTasks.push({
                        spotCode: task.spot_code,
                        tbbsm: task.tbbsm,
                        xzqdm: task.xzqdm,
                        reason: error.message
                    });
                }
            }
            
            // 输出失败图斑的详细信息
            if (failedTasks.length > 0) {
                console.group('❌ 失败的图斑详情');
                failedTasks.forEach(failed => {
                    console.log(`图斑: ${failed.spotCode}, tbbsm: ${failed.tbbsm}, xzqdm: ${failed.xzqdm}, 原因: ${failed.reason}`);
                });
                console.groupEnd();
            }
            
            // 移除加载提示
            const loadingMsgEl = document.getElementById('batchLoadingMsg');
            if (loadingMsgEl && loadingMsgEl.parentNode) {
                document.body.removeChild(loadingMsgEl);
            }
            
            // 显示结果
            if (successCount === 0) {
                alert('未能获取任何图斑数据，请检查网络连接或联系管理员');
                return;
            }
            
            // 在地图上绘制所有图斑和航点连线
            this.drawBatchPolygonsWithWaypoints();
            
            // 显示结果提示
            alert(`成功加载 ${successCount} 个图斑\n${failCount > 0 ? `失败 ${failCount} 个` : ''}\n已生成图斑中心航点并连线`);
            
            // 显示取消预览按钮
            const cancelPreviewContainer = document.getElementById('cancelPreviewContainer');
            if (cancelPreviewContainer) {
                cancelPreviewContainer.style.display = 'block';
            }
            
        } catch (error) {
            // 移除加载提示
            const loadingMsgEl = document.getElementById('batchLoadingMsg');
            if (loadingMsgEl && loadingMsgEl.parentNode) {
                document.body.removeChild(loadingMsgEl);
            }
            
            console.error('❌ 批量显示图斑失败:', error);
            alert('批量显示图斑失败: ' + error.message);
        }
    }

    /**
     * 在地图上绘制批量图斑并生成中心航点连线（带聚类）
     */
    drawBatchPolygonsWithWaypoints() {
        console.log('🎨 开始绘制批量图斑和航点，数量:', this.batchPolygonsData.length);
        
        // 保存无人机标记
        let savedDroneMarker = null;
        if (window.droneDataService && window.droneDataService.droneMarker) {
            savedDroneMarker = window.droneDataService.droneMarker;
            console.log('💾 [drawBatch] 保存无人机标记');
        }
        
        // 清除地图上的现有图层
        if (window.map) {
            window.map.clearOverLays();
        }
        
        // 恢复无人机标记
        if (savedDroneMarker && window.map) {
            window.map.addOverLay(savedDroneMarker);
            console.log('✅ [drawBatch] 无人机标记已恢复');
        }
        
        // 用于计算所有图斑的边界
        let allLngs = [];
        let allLats = [];
        
        // 存储所有图斑的中心点（带原始数据）
        const centerPointsWithData = [];
        
        // 第一步：计算所有图斑的中心点
        this.batchPolygonsData.forEach((polygonData, index) => {
            try {
                const ringsData = JSON.parse(polygonData.rings);
                
                if (!ringsData.rings || !ringsData.rings.length) {
                    console.warn(`图斑 ${polygonData.task.spot_code} 数据格式有误`);
                    return;
                }
                
                // 收集坐标用于计算边界
                ringsData.rings.forEach(ring => {
                    if (ring && ring.length > 0) {
                        ring.forEach(coord => {
                            if (Array.isArray(coord) && coord.length >= 2) {
                                allLngs.push(coord[0]);
                                allLats.push(coord[1]);
                            }
                        });
                    }
                });
                
                // 计算图斑中心点
                if (ringsData.rings[0] && ringsData.rings[0].length > 0) {
                    const center = this.calculatePolygonCenter(ringsData.rings[0]);
                    if (center) {
                        centerPointsWithData.push({
                            lng: center.lng,
                            lat: center.lat,
                            spotCode: polygonData.task.spot_code,
                            polygonData: polygonData,
                            ringsData: ringsData,
                            originalIndex: index
                        });
                    }
                }
                
            } catch (error) {
                console.error(`处理图斑 ${polygonData.task.spot_code} 失败:`, error);
            }
        });
        
        // 第二步：对中心点进行智能聚类（基于实际飞行距离）
        const clusters = this.smartClusterByFlightDistance(centerPointsWithData);
        console.log(`📊 智能聚类完成，共 ${clusters.length} 个聚类`);
        
        // 保存聚类数据供后续使用
        this.currentClusters = clusters;
        
        // 第三步：为每个聚类分配颜色并绘制
        const clusterColors = [
            '#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A',
            '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E2',
            '#FF8C94', '#A8E6CF', '#FFD3B6', '#FFAAA5'
        ];
        
        clusters.forEach((cluster, clusterIndex) => {
            const clusterColor = clusterColors[clusterIndex % clusterColors.length];
            console.log(`🎨 绘制聚类 ${clusterIndex + 1}，包含 ${cluster.points.length} 个图斑，颜色: ${clusterColor}`);
            
            // 绘制该聚类中的所有图斑
            cluster.points.forEach((point, pointIndex) => {
                console.log(`   📍 绘制图斑 ${pointIndex + 1}/${cluster.points.length}: ${point.spotCode}`);
                console.log(`      中心坐标: [${point.lng}, ${point.lat}]`);
                console.log(`      rings数量: ${point.ringsData.rings.length}`);
                
                // 绘制图斑多边形（带悬浮标签）
                point.ringsData.rings.forEach((ring, ringIndex) => {
                    if (ring && ring.length > 0) {
                        console.log(`      绘制ring ${ringIndex + 1}: ${ring.length}个坐标点`);
                        // 输出前3个坐标点用于调试
                        console.log(`      前3个坐标: ${JSON.stringify(ring.slice(0, 3))}`);
                        this.drawPolygonOnMap(ring, clusterColor, `${clusterIndex}-${pointIndex}-${ringIndex}`, point.spotCode);
                    }
                });
            });
            
            // 不再绘制图斑间的连线，只显示图斑本身
            // 移除了 drawCenterWaypointsAndLines 调用
            console.log(`✅ 聚类 ${clusterIndex + 1} 的图斑已绘制（无连线）`);
        });
        
        // 调整地图视野以显示所有图斑
        if (allLngs.length > 0 && allLats.length > 0) {
            const minLng = Math.min(...allLngs);
            const maxLng = Math.max(...allLngs);
            const minLat = Math.min(...allLats);
            const maxLat = Math.max(...allLats);
            
            // 添加边距
            const lngPadding = (maxLng - minLng) * 0.1;
            const latPadding = (maxLat - minLat) * 0.1;
            
            const sw = new T.LngLat(minLng - lngPadding, minLat - latPadding);
            const ne = new T.LngLat(maxLng + lngPadding, maxLat + latPadding);
            const bounds = new T.LngLatBounds(sw, ne);
            
            window.map.setViewport(bounds);
            console.log('✅ 地图视野已调整');
        }
        
        // 显示聚类统计信息（带生成航线按钮）
        this.showClusterStatistics(clusters);
        
        // 🔥 自动生成航线（无需用户再次点击）
        console.log('🚀 自动开始生成航线...');
        setTimeout(() => {
            this.generateBatchRoutes();
        }, 500); // 延迟500ms，确保统计面板已显示
    }

    /**
     * 智能聚类算法（基于实际飞行距离）
     * @param {Array} points 中心点数组
     * @returns {Array} 聚类结果
     */
    smartClusterByFlightDistance(points) {
        if (points.length === 0) return [];
        
        const MAX_FLIGHT_DISTANCE = 18; // 最大飞行距离18km
        const NEIGHBOR_DISTANCE = 5; // 邻近距离5km（图斑之间的距离阈值）
        
        console.log(`🔍 开始智能聚类，点数: ${points.length}`);
        console.log(`📏 限制条件: 最大航线距离=${MAX_FLIGHT_DISTANCE}km, 邻近距离=${NEIGHBOR_DISTANCE}km`);
        console.log(`✨ 优化策略: 计算实际角点航线距离`);
        
        const clusters = [];
        const assigned = new Set();
        
        // 全局中心点仅用于选择种子点
        const globalCenter = this.calculateGeometricCenter(points);
        console.log(`🌍 全局中心: (${globalCenter.lng.toFixed(6)}, ${globalCenter.lat.toFixed(6)})`);
        
        // 贪心聚类：优先处理离全局中心近的图斑
        while (assigned.size < points.length) {
            // 找到未分配且离起飞点最近的点作为种子
            let seedIndex = -1;
            let minDistToStart = Infinity;
            
            for (let i = 0; i < points.length; i++) {
                if (assigned.has(i)) continue;
                const dist = this.calculateDistance(
                    globalCenter.lng, globalCenter.lat,
                    points[i].lng, points[i].lat
                );
                if (dist < minDistToStart) {
                    minDistToStart = dist;
                    seedIndex = i;
                }
            }
            
            if (seedIndex === -1) break;
            
            // 创建新聚类
            const cluster = {
                points: [points[seedIndex]],
                center: { lng: points[seedIndex].lng, lat: points[seedIndex].lat },
                totalDistance: 0,
                efficiency: 0
            };
            assigned.add(seedIndex);
            
            // 贪心添加邻近点 - 每个聚类独立计算飞行距离
            let continueAdding = true;
            while (continueAdding && assigned.size < points.length) {
                let bestPoint = null;
                let bestIndex = -1;
                let bestDistance = Infinity;
                let bestTotalDist = Infinity;
                
                // 找到最近的未分配点
                for (let i = 0; i < points.length; i++) {
                    if (assigned.has(i)) continue;
                    
                    // 计算到聚类中任意点的最小距离
                    let minDist = Infinity;
                    for (const clusterPoint of cluster.points) {
                        const dist = this.calculateDistance(
                            points[i].lng, points[i].lat,
                            clusterPoint.lng, clusterPoint.lat
                        );
                        minDist = Math.min(minDist, dist);
                    }
                    
                    // 只考虑邻近距离内的点
                    if (minDist <= NEIGHBOR_DISTANCE) {
                        // 临时添加该点，计算实际航线距离（包含所有角点）
                        const tempPoints = [...cluster.points, points[i]];
                        const actualFlightDist = this.calculateActualFlightDistance(tempPoints);
                        
                        // 如果实际距离不超限，且距离更优，记录为候选
                        if (actualFlightDist <= MAX_FLIGHT_DISTANCE && minDist < bestDistance) {
                            bestPoint = points[i];
                            bestIndex = i;
                            bestDistance = minDist;
                            bestTotalDist = actualFlightDist;
                        }
                    }
                }
                
                // 如果找到合适的点，加入聚类
                if (bestPoint !== null) {
                    cluster.points.push(bestPoint);
                    assigned.add(bestIndex);
                    console.log(`  ✅ 添加图斑到聚类 ${clusters.length + 1}，当前: ${cluster.points.length}个图斑, 累计距离: ${bestTotalDist.toFixed(2)}km`);
                } else {
                    continueAdding = false; // 没有合适的点可以添加
                }
            }
            
            // 计算该聚类的实际起飞点（聚类中心）
            const clusterStartPoint = this.calculateGeometricCenter(cluster.points);
            console.log(`  🚁 聚类 ${clusters.length + 1} 起飞点: (${clusterStartPoint.lng.toFixed(6)}, ${clusterStartPoint.lat.toFixed(6)})`);
            
            // 优化聚类内的路径顺序
            cluster.points = this.optimizeRoute(cluster.points, clusterStartPoint);
            
            // 计算实际飞行距离（包含所有角点）
            cluster.totalDistance = this.calculateActualFlightDistance(cluster.points);
            cluster.efficiency = cluster.points.length / cluster.totalDistance;
            cluster.startPoint = clusterStartPoint; // 保存起飞点
            
            clusters.push(cluster);
            console.log(`✅ 聚类 ${clusters.length}: ${cluster.points.length}个图斑, 实际航线距离=${cluster.totalDistance.toFixed(2)}km, 效率=${cluster.efficiency.toFixed(3)}`);
        }
        
        // 按效率排序（效率高的优先飞）
        clusters.sort((a, b) => b.efficiency - a.efficiency);
        console.log(`📊 聚类已按效率排序，最高效率: ${clusters[0] ? clusters[0].efficiency.toFixed(3) : 'N/A'}`);
        
        // 输出详细的聚类结果
        console.group('📊 聚类详细结果');
        clusters.forEach((cluster, index) => {
            const spotCodes = cluster.points.map(p => p.spotCode).join(', ');
            console.log(`聚类 ${index + 1}: ${cluster.points.length}个图斑 [${spotCodes}], 总航线距离=${cluster.totalDistance.toFixed(2)}km, 效率=${cluster.efficiency.toFixed(3)}`);
        });
        console.groupEnd();
        
        return clusters;
    }

    /**
     * 计算几何中心点
     */
    calculateGeometricCenter(points) {
        const sumLng = points.reduce((sum, p) => sum + p.lng, 0);
        const sumLat = points.reduce((sum, p) => sum + p.lat, 0);
        return {
            lng: sumLng / points.length,
            lat: sumLat / points.length
        };
    }

    /**
     * 优化路径顺序（贪心最近邻算法）
     */
    optimizeRoute(points, startPoint) {
        if (points.length <= 1) return points;
        
        const optimized = [];
        const remaining = [...points];
        let current = startPoint;
        
        // 贪心：每次选择最近的未访问点
        while (remaining.length > 0) {
            let nearestIndex = 0;
            let nearestDist = this.calculateDistance(
                current.lng, current.lat,
                remaining[0].lng, remaining[0].lat
            );
            
            for (let i = 1; i < remaining.length; i++) {
                const dist = this.calculateDistance(
                    current.lng, current.lat,
                    remaining[i].lng, remaining[i].lat
                );
                if (dist < nearestDist) {
                    nearestDist = dist;
                    nearestIndex = i;
                }
            }
            
            const nearest = remaining.splice(nearestIndex, 1)[0];
            optimized.push(nearest);
            current = nearest;
        }
        
        return optimized;
    }

    /**
     * 计算总飞行距离（起飞→所有点→返回）
     */
    calculateTotalFlightDistance(points, startPoint) {
        if (points.length === 0) return 0;
        
        let totalDist = 0;
        
        // 起飞点到第一个点
        totalDist += this.calculateDistance(
            startPoint.lng, startPoint.lat,
            points[0].lng, points[0].lat
        );
        
        // 点与点之间
        for (let i = 0; i < points.length - 1; i++) {
            totalDist += this.calculateDistance(
                points[i].lng, points[i].lat,
                points[i + 1].lng, points[i + 1].lat
            );
        }
        
        // 最后一个点返回起飞点
        totalDist += this.calculateDistance(
            points[points.length - 1].lng, points[points.length - 1].lat,
            startPoint.lng, startPoint.lat
        );
        
        return totalDist;
    }

    /**
     * 计算两点之间的距离（km）
     * 使用Haversine公式
     */
    calculateDistance(lng1, lat1, lng2, lat2) {
        const R = 6371; // 地球半径（km）
        const dLat = (lat2 - lat1) * Math.PI / 180;
        const dLng = (lng2 - lng1) * Math.PI / 180;
        
        const a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
                  Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
                  Math.sin(dLng / 2) * Math.sin(dLng / 2);
        
        const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
        const distance = R * c;
        
        return distance;
    }
    /**
     * 计算实际飞行距离（模拟后端角点生成逻辑）
     * 包含：聚类中心 → 所有图斑的角点 → 返回聚类中心
     */
    calculateActualFlightDistance(points) {
        if (points.length === 0) return 0;
        
        // 1. 计算聚类中心（起飞点）
        const clusterCenter = this.calculateGeometricCenter(points);
        
        // 2. 收集所有航点（聚类中心 + 每个图斑的角点）
        const allWaypoints = [];
        
        // 添加聚类中心作为第一个航点
        allWaypoints.push({ lng: clusterCenter.lng, lat: clusterCenter.lat });
        
        // 3. 为每个图斑估算角点数量和位置
        for (const point of points) {
            // 根据图斑的polygonData估算角点数量
            let cornerCount = 5; // 默认5个角点
            
            if (point.polygonData && point.polygonData.rings) {
                try {
                    // 解析rings JSON字符串
                    const ringsData = typeof point.polygonData.rings === 'string'
                        ? JSON.parse(point.polygonData.rings)
                        : point.polygonData.rings;
                    
                    if (ringsData.rings && ringsData.rings[0]) {
                        const ring = ringsData.rings[0];
                        const ringLength = ring.length;
                        
                        // 计算图斑面积（粗略）
                        const lngs = ring.map(coord => coord[0]);
                        const lats = ring.map(coord => coord[1]);
                        const width = (Math.max(...lngs) - Math.min(...lngs)) * 111; // km
                        const height = (Math.max(...lats) - Math.min(...lats)) * 111; // km
                        const area = width * height;
                        
                        // 根据面积决定角点数量（模拟后端逻辑）
                        if (area < 0.1) {
                            cornerCount = 4; // 小图斑：4个角点
                        } else if (area < 0.3) {
                            cornerCount = 5; // 中图斑：5个角点
                        } else {
                            cornerCount = 9; // 大图斑：1中心 + 8角点
                        }
                        
                        // 简化：取ring中均匀分布的点作为角点
                        const step = Math.max(1, Math.floor(ringLength / cornerCount));
                        for (let i = 0; i < ringLength && allWaypoints.length - 1 < points.length * 10; i += step) {
                            if (i < ring.length) {
                                allWaypoints.push({
                                    lng: ring[i][0],
                                    lat: ring[i][1]
                                });
                            }
                        }
                    }
                } catch (error) {
                    console.warn('解析图斑rings数据失败:', error);
                    // 如果解析失败，使用图斑中心点
                    allWaypoints.push({ lng: point.lng, lat: point.lat });
                }
            } else {
                // 如果没有polygonData，使用图斑中心点
                allWaypoints.push({ lng: point.lng, lat: point.lat });
            }
        }
        
        // 4. 计算总飞行距离
        let totalDist = 0;
        
        // 起飞点到第一个航点
        if (allWaypoints.length > 1) {
            totalDist += this.calculateDistance(
                allWaypoints[0].lng, allWaypoints[0].lat,
                allWaypoints[1].lng, allWaypoints[1].lat
            );
        }
        
        // 航点之间的距离
        for (let i = 1; i < allWaypoints.length - 1; i++) {
            totalDist += this.calculateDistance(
                allWaypoints[i].lng, allWaypoints[i].lat,
                allWaypoints[i + 1].lng, allWaypoints[i + 1].lat
            );
        }
        
        // 最后一个航点返回起飞点
        if (allWaypoints.length > 1) {
            totalDist += this.calculateDistance(
                allWaypoints[allWaypoints.length - 1].lng, allWaypoints[allWaypoints.length - 1].lat,
                allWaypoints[0].lng, allWaypoints[0].lat
            );
        }
        
        return totalDist;
    }


    /**
     * 显示聚类统计信息
     */
    showClusterStatistics(clusters) {
        let statsHtml = '<div style="position: fixed; top: 80px; right: 20px; background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.2); z-index: 1000; max-width: 300px;">';
        statsHtml += '<h4 style="margin: 0 0 10px 0; color: #333;">📊 聚类统计</h4>';
        statsHtml += `<p style="margin: 5px 0;"><strong>总图斑数:</strong> ${this.batchPolygonsData.length}</p>`;
        statsHtml += `<p style="margin: 5px 0;"><strong>聚类数量:</strong> ${clusters.length}</p>`;
        statsHtml += '<hr style="margin: 10px 0; border: none; border-top: 1px solid #eee;">';
        
        clusters.forEach((cluster, index) => {
            const clusterColors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E2'];
            const color = clusterColors[index % clusterColors.length];
            statsHtml += `<p style="margin: 5px 0;"><span style="display: inline-block; width: 12px; height: 12px; background: ${color}; border-radius: 50%; margin-right: 5px;"></span><strong>聚类 ${index + 1}:</strong> ${cluster.points.length} 个图斑, ${cluster.totalDistance.toFixed(1)}km</p>`;
        });
        
        statsHtml += '<hr style="margin: 10px 0; border: none; border-top: 1px solid #eee;">';
        statsHtml += '<button id="generateBatchRoutesBtn" style="margin-top: 10px; width: 100%; padding: 8px; background: #4CAF50; color: white; border: none; border-radius: 4px; cursor: pointer; font-weight: bold;">🚁 生成航线</button>';
        statsHtml += '<button onclick="document.getElementById(\'clusterStats\').remove()" style="margin-top: 10px; width: 100%; padding: 5px; background: #f44336; color: white; border: none; border-radius: 4px; cursor: pointer;">关闭</button>';
        statsHtml += '</div>';
        
        // 移除旧的统计信息
        const oldStats = document.getElementById('clusterStats');
        if (oldStats) {
            oldStats.remove();
        }
        
        // 添加新的统计信息
        const statsDiv = document.createElement('div');
        statsDiv.id = 'clusterStats';
        statsDiv.innerHTML = statsHtml;
        document.body.appendChild(statsDiv);
        
        // 绑定生成航线按钮事件
        const generateBtn = document.getElementById('generateBatchRoutesBtn');
        if (generateBtn) {
            generateBtn.addEventListener('click', () => this.generateBatchRoutes());
        }
    }

    /**
     * 计算多边形中心点
     * @param {Array} coordinates 坐标数组
     * @returns {Object} 中心点 {lng, lat}
     */
    calculatePolygonCenter(coordinates) {
        if (!coordinates || coordinates.length === 0) {
            return null;
        }
        
        let sumLng = 0;
        let sumLat = 0;
        let validCount = 0;
        
        coordinates.forEach(coord => {
            if (Array.isArray(coord) && coord.length >= 2) {
                sumLng += coord[0];
                sumLat += coord[1];
                validCount++;
            }
        });
        
        if (validCount === 0) return null;
        
        return {
            lng: sumLng / validCount,
            lat: sumLat / validCount
        };
    }

    /**
     * 绘制中心航点和连线
     * @param {Array} centerPoints 中心点数组
     * @param {number} clusterIndex 聚类索引（用于标识）
     */
    drawCenterWaypointsAndLines(centerPoints, clusterIndex = 1) {
        console.log(`🎯 开始绘制聚类 ${clusterIndex} 的航点和连线，航点数: ${centerPoints.length}`);
        
        if (!window.map || centerPoints.length === 0) {
            return;
        }
        
        // 使用聚类的颜色
        const lineColor = centerPoints[0].color;
        
        // 绘制连线（按顺序连接所有航点）
        if (centerPoints.length > 1) {
            const linePoints = centerPoints.map(point => new T.LngLat(point.lng, point.lat));
            
            const polyline = new T.Polyline(linePoints, {
                color: lineColor,
                weight: 4,
                opacity: 0.8,
                lineStyle: 'solid'
            });
            
            window.map.addOverLay(polyline);
            console.log(`✅ 聚类 ${clusterIndex} 航点连线已绘制`);
        }
        
        // 绘制每个中心航点标记
        centerPoints.forEach((point, index) => {
            const marker = new T.Marker(new T.LngLat(point.lng, point.lat), {
                icon: new T.Icon({
                    iconUrl: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`
                        <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36">
                            <circle cx="18" cy="18" r="15" fill="${point.color}" stroke="white" stroke-width="3"/>
                            <text x="18" y="23" text-anchor="middle" fill="white" font-size="14" font-weight="bold">${point.index}</text>
                        </svg>
                    `),
                    iconSize: new T.Point(36, 36),
                    iconAnchor: new T.Point(18, 18)
                })
            });
            
            window.map.addOverLay(marker);
            
            console.log(`✅ 聚类 ${clusterIndex} 航点 ${point.index} (${point.spotCode}) 已绘制`);
        });
        
        console.log(`✅ 聚类 ${clusterIndex} 所有航点和连线绘制完成`);
    }

    /**
     * 在图斑中心添加标签
     * @param {Array} coordinates 坐标数组
     * @param {string} label 标签文本
     * @param {string} color 颜色
     */
    addPolygonLabel(coordinates, label, color) {
        if (!window.map || !coordinates || coordinates.length === 0) {
            return;
        }
        
        // 计算多边形中心点（简单平均）
        let sumLng = 0;
        let sumLat = 0;
        let validCount = 0;
        
        coordinates.forEach(coord => {
            if (Array.isArray(coord) && coord.length >= 2) {
                sumLng += coord[0];
                sumLat += coord[1];
                validCount++;
            }
        });
        
        if (validCount === 0) return;
        
        const centerLng = sumLng / validCount;
        const centerLat = sumLat / validCount;
        
        // 创建标签
        const labelHtml = `
            <div style="
                background: ${color};
                color: white;
                padding: 4px 8px;
                border-radius: 4px;
                font-size: 12px;
                font-weight: bold;
                white-space: nowrap;
                box-shadow: 0 2px 4px rgba(0,0,0,0.3);
            ">
                ${label}
            </div>
        `;
        
        const labelMarker = new T.Label({
            text: labelHtml,
            position: new T.LngLat(centerLng, centerLat),
            offset: new T.Point(0, 0)
        });
        
        window.map.addOverLay(labelMarker);
    }

    /**
     * 创建航点显示模态框
     */
    createWaypointsModal() {
        // 检查是否已存在
        if (document.getElementById('waypointsModal')) {
            return;
        }
        
        // 创建模态框HTML
        const modalHtml = `
            <div id="waypointsModal" class="modal">
                <div class="modal-content large-modal">
                    <div class="modal-header">
                        <h2>航点信息</h2>
                        <span id="minimizeWaypointsModal" title="最小化" style="margin-right: 15px; cursor: pointer;">_</span>
                        <span id="closeWaypointsModal" class="close">&times;</span>
                    </div>
                    <div class="modal-body">
                        <div id="waypointsLoader" class="loader" style="display: none;"></div>
                        <div id="waypointsContent"></div>
                        <div id="waypointsActions" style="margin-top: 20px; text-align: right;">
                            <button id="generateRouteBtn" class="btn" style="margin-right: 10px;">生成航线</button>
                            <button id="downloadWaypointsBtn" class="btn" style="margin-right: 10px; display: none;">下载航点</button>
                            <button id="closeWaypointsBtn" class="btn">关闭</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // 添加到文档
        const modalContainer = document.createElement('div');
        modalContainer.innerHTML = modalHtml;
        document.body.appendChild(modalContainer.firstElementChild);
        
        // 绑定关闭按钮事件
        document.getElementById('closeWaypointsModal').addEventListener('click', () => this.closeWaypointsModal());
        document.getElementById('closeWaypointsBtn').addEventListener('click', () => this.closeWaypointsModal());
        document.getElementById('downloadWaypointsBtn').addEventListener('click', () => this.downloadWaypoints());
        document.getElementById('generateRouteBtn').addEventListener('click', () => this.openRouteOptionsModal());
        document.getElementById('minimizeWaypointsModal').addEventListener('click', () => this.minimizeModal());
        
        // 点击模态框外部关闭
        const waypointsModal = document.getElementById('waypointsModal');
        window.addEventListener('click', (event) => {
            if (event.target === waypointsModal) {
                this.closeWaypointsModal();
            }
        });
        
        console.log('航点模态框创建完成');
    }

    /**
     * 创建航线选项模态框
     */
    createRouteOptionsModal() {
        // 检查是否已存在
        if (document.getElementById('routeOptionsModal')) {
            return;
        }
        
        // 创建模态框HTML
        const modalHtml = `
            <div id="routeOptionsModal" class="modal">
                <div class="modal-content">
                    <div class="modal-header">
                        <h2>航线选项</h2>
                        <span id="minimizeRouteOptionsModal" title="最小化" style="margin-right: 15px; cursor: pointer;">_</span>
                        <span id="closeRouteOptionsModal" class="close">&times;</span>
                    </div>
                    <div class="modal-body">
                        <div style="display: flex; justify-content: space-around; margin: 30px 0;">
                            <button id="viewPolygonBtn" class="btn">查看图斑</button>
                            <button id="viewRouteBtn" class="btn">查看航线</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // 添加到文档
        const modalContainer = document.createElement('div');
        modalContainer.innerHTML = modalHtml;
        document.body.appendChild(modalContainer.firstElementChild);
        
        // 绑定按钮事件
        document.getElementById('closeRouteOptionsModal').addEventListener('click', () => this.closeRouteOptionsModal());
        document.getElementById('minimizeRouteOptionsModal').addEventListener('click', () => this.minimizeRouteOptionsModal());
        document.getElementById('viewPolygonBtn').addEventListener('click', () => this.showPolygonOnMap());
        document.getElementById('viewRouteBtn').addEventListener('click', () => this.showRouteOnMap());
        
        // 点击模态框外部关闭
        const routeOptionsModal = document.getElementById('routeOptionsModal');
        window.addEventListener('click', (event) => {
            if (event.target === routeOptionsModal) {
                this.minimizeRouteOptionsModal();
            }
        });
        
        console.log('航线选项模态框创建完成');
    }

    /**
     * 创建取消预览按钮
     */
    createCancelPreviewButton() {
        // 检查是否已存在
        if (document.getElementById('cancelPreviewBtn')) {
            return;
        }
        
        // 创建按钮HTML
        const buttonHtml = `
            <div id="cancelPreviewContainer" style="position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); z-index: 1000; display: none;">
                <button id="cancelPreviewBtn" class="btn" style="background-color: #ff4444; color: white;">取消预览</button>
            </div>
        `;
        
        // 添加到文档
        const buttonContainer = document.createElement('div');
        buttonContainer.innerHTML = buttonHtml;
        document.body.appendChild(buttonContainer.firstElementChild);
        
        // 绑定按钮事件
        document.getElementById('cancelPreviewBtn').addEventListener('click', () => this.cancelPreview());
        
        console.log('取消预览按钮创建完成');
    }

    /**
     * 打开航线选项模态框
     */
    openRouteOptionsModal() {
        const routeOptionsModal = document.getElementById('routeOptionsModal');
        if (routeOptionsModal) {
            routeOptionsModal.style.display = 'block';
        }
    }

    /**
     * 最小化航线选项模态框
     */
    minimizeRouteOptionsModal() {
        const routeOptionsModal = document.getElementById('routeOptionsModal');
        if (routeOptionsModal) {
            routeOptionsModal.style.display = 'none';
            this.isMinimized = true;
        }
    }

    /**
     * 关闭航线选项模态框
     */
    closeRouteOptionsModal() {
        const routeOptionsModal = document.getElementById('routeOptionsModal');
        if (routeOptionsModal) {
            routeOptionsModal.style.display = 'none';
            this.isMinimized = false;
        }
    }

    /**
     * 最小化模态框
     */
    minimizeModal() {
        const waypointsModal = document.getElementById('waypointsModal');
        if (waypointsModal) {
            waypointsModal.style.display = 'none';
            this.isMinimized = true;
        }
    }

    /**
     * 清理地图显示（不清理数据）
     */
    clearMapDisplay() {
        try {
            console.log('🧹 清理地图显示...');
            
            // 保存无人机标记（如果存在）
            let savedDroneMarker = null;
            if (window.droneDataService && window.droneDataService.droneMarker) {
                savedDroneMarker = window.droneDataService.droneMarker;
                console.log('💾 已保存无人机标记，准备清理其他图层');
            }
            
            // 清除地图上所有的图层
            if (window.map) {
                window.map.clearOverLays();
                console.log('✅ 所有地图图层已清除');
            }
            
            // 恢复无人机标记
            if (savedDroneMarker && window.map) {
                window.map.addOverLay(savedDroneMarker);
                console.log('✅ 无人机标记已恢复到地图上');
            }
            
            // 清理全局变量中的航线数据
            if (window.currentRouteMarkers) {
                window.currentRouteMarkers = [];
            }
            if (window.currentRouteLine) {
                window.currentRouteLine = null;
            }
            if (window.currentRouteArrows) {
                window.currentRouteArrows = [];
            }
            if (window.currentRouteLayer) {
                window.currentRouteLayer = null;
            }
            
            // 清理航线预览状态
            if (window.isRoutePreviewActive) {
                window.isRoutePreviewActive = false;
            }
            if (window.currentPreviewRouteId) {
                window.currentPreviewRouteId = null;
            }
            
            // 隐藏取消预览按钮
            const cancelPreviewContainer = document.getElementById('cancelPreviewContainer');
            if (cancelPreviewContainer) {
                cancelPreviewContainer.style.display = 'none';
            }
            
            console.log('✅ 地图显示清理完成');
            
        } catch (error) {
            console.error('❌ 清理地图显示时出错:', error);
        }
    }

    /**
     * 清理之前的地图数据，防止缓存问题（包括数据）
     */
    clearPreviousMapData() {
        try {
            console.log('🧹 清理之前的地图数据...');
            
            // 先清理地图显示
            this.clearMapDisplay();
            
            // 清理实例的数据
            this.currentWaypoints = null;
            this.currentRouteData = null;
            this.currentTaskKey = null;
            
            console.log('✅ 地图数据清理完成');
            
        } catch (error) {
            console.error('❌ 清理地图数据时出错:', error);
        }
    }

    /**
     * 取消地图预览
     */
    cancelPreview() {
        this.clearPreviousMapData();
    }

    /**
     * 在地图上显示图斑多边形
     */
    async showPolygonOnMap() {
        console.log('准备在地图上显示图斑');
        
        try {
            // 检查是否有航点数据
            if (!this.currentWaypoints || !this.currentWaypoints.rings) {
                alert('没有可用的图斑数据');
                return;
            }
            
            // 获取最小外包矩形
            const mbr = await this.getMinimumBoundingRectangle();
            
            if (!mbr || !mbr.success) {
                alert('获取最小外包矩形失败');
                return;
            }
            
            console.log('获取到最小外包矩形数据:', mbr);
            console.log('原始rings数据:', this.currentWaypoints.rings);
            
            // 最小化模态框而不是关闭
            this.minimizeRouteOptionsModal();
            this.minimizeModal();
            
            // 解析rings数据以显示原始多边形
            try {
                const ringsData = JSON.parse(this.currentWaypoints.rings);
                
                if (!ringsData.rings || !ringsData.rings.length) {
                    alert('图斑数据格式有误');
                    return;
                }
                
                console.log('解析后的rings数据:', ringsData);
                console.log('共有', ringsData.rings.length, '个环');
                
                // 清除地图上的现有图层
                if (window.map) {
                    window.map.clearOverLays();
                }
                
                // 显示所有环（多边形可能有多个环，包括外环和内环）
                ringsData.rings.forEach((ring, index) => {
                    if (ring && ring.length > 0) {
                        console.log(`绘制第${index + 1}个环，包含${ring.length}个坐标点`);
                        // 所有真实图斑都用绿色显示
                        const color = 'green';
                        this.drawPolygonOnMap(ring, color, index);
                    }
                });
                
                // 注释掉最小外包矩形的显示，避免混淆
                // this.drawMBROnMap(mbr.data, 'red');
                
                // 将地图视野调整到多边形区域（使用第一个环）
                this.fitMapToPolygon(ringsData.rings[0]);
                
                // 显示取消预览按钮
                const cancelPreviewContainer = document.getElementById('cancelPreviewContainer');
                if (cancelPreviewContainer) {
                    cancelPreviewContainer.style.display = 'block';
                }
                
            } catch (error) {
                console.error('解析rings数据失败:', error);
                console.error('原始数据:', this.currentWaypoints.rings);
                alert('解析图斑数据失败: ' + error.message);
            }
            
        } catch (error) {
            console.error('显示图斑失败:', error);
            alert('显示图斑失败: ' + error.message);
        }
    }

    /**
     * 在地图上绘制多边形（带悬浮标签）
     * @param {Array} coordinates 坐标数组
     * @param {string} color 颜色
     * @param {number} index 环的索引
     * @param {string} spotCode 图斑编号（用于悬浮显示）
     */
    drawPolygonOnMap(coordinates, color, index = 0, spotCode = '') {
        // 确保地图对象存在
        if (!window.map) {
            console.error('地图对象不存在');
            return;
        }
        
        // 验证坐标数据
        if (!coordinates || !Array.isArray(coordinates) || coordinates.length < 3) {
            console.error('坐标数据无效:', coordinates);
            return;
        }
        
        // 创建点数组
        const points = [];
        for (const coord of coordinates) {
            if (Array.isArray(coord) && coord.length >= 2 && typeof coord[0] === 'number' && typeof coord[1] === 'number') {
                points.push(new T.LngLat(coord[0], coord[1]));
            } else {
                console.warn('跳过无效坐标:', coord);
            }
        }
        
        if (points.length < 3) {
            console.error('有效坐标点不足3个，无法绘制多边形');
            return;
        }
        
        // 创建多边形样式（图斑边界用细实线）
        const polygonStyle = {
            color: color,
            weight: 2,  // 细一点
            opacity: 0.6,  // 降低透明度
            fillColor: color,
            fillOpacity: 0.15  // 降低填充透明度
        };
        
        // 创建多边形
        const polygon = new T.Polygon(points, polygonStyle);
        
        // 如果有图斑编号，添加悬浮事件
        if (spotCode) {
            // 创建悬浮标签（初始隐藏）
            const centerLng = points.reduce((sum, p) => sum + p.lng, 0) / points.length;
            const centerLat = points.reduce((sum, p) => sum + p.lat, 0) / points.length;
            
            const hoverLabel = new T.Label({
                text: `<div style="background: ${color}; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: bold; white-space: nowrap; box-shadow: 0 2px 4px rgba(0,0,0,0.3);">${spotCode}</div>`,
                position: new T.LngLat(centerLng, centerLat),
                offset: new T.Point(0, 0)
            });
            
            // 鼠标悬浮显示标签
            polygon.addEventListener('mouseover', () => {
                window.map.addOverLay(hoverLabel);
            });
            
            // 鼠标移出隐藏标签
            polygon.addEventListener('mouseout', () => {
                window.map.removeOverLay(hoverLabel);
            });
        }
        
        // 添加到地图
        window.map.addOverLay(polygon);
        
        console.log(`在地图上绘制了第${index + 1}个${color}色多边形环，包含${points.length}个点`);
    }

    /**
     * 在地图上绘制最小外包矩形
     * @param {Object} mbrData 最小外包矩形数据
     * @param {string} color 颜色
     */
    drawMBROnMap(mbrData, color) {
        // 确保地图对象存在
        if (!window.map) {
            console.error('地图对象不存在');
            return;
        }
        
        // 创建矩形的四个顶点
        const points = [
            new T.LngLat(mbrData.minLng, mbrData.minLat),
            new T.LngLat(mbrData.maxLng, mbrData.minLat),
            new T.LngLat(mbrData.maxLng, mbrData.maxLat),
            new T.LngLat(mbrData.minLng, mbrData.maxLat),
            new T.LngLat(mbrData.minLng, mbrData.minLat)
        ];
        
        // 创建多边形
        const rectangle = new T.Polygon(points, {
            color: color,
            weight: 3,
            opacity: 0.8,
            fillColor: color,
            fillOpacity: 0.2
        });
        
        // 添加到地图
        window.map.addOverLay(rectangle);
        
        console.log(`在地图上绘制了${color}色矩形`);
    }

    /**
     * 调整地图视野以适应多边形
     * @param {Array} coordinates 多边形坐标数组
     */
    fitMapToPolygon(coordinates) {
        if (!window.map || !coordinates || !coordinates.length) {
            return;
        }
        
        // 找出经纬度范围
        let minLng = coordinates[0][0];
        let maxLng = coordinates[0][0];
        let minLat = coordinates[0][1];
        let maxLat = coordinates[0][1];
        
        for (const coord of coordinates) {
            minLng = Math.min(minLng, coord[0]);
            maxLng = Math.max(maxLng, coord[0]);
            minLat = Math.min(minLat, coord[1]);
            maxLat = Math.max(maxLat, coord[1]);
        }
        
        // 添加一些边距
        const lngPadding = (maxLng - minLng) * 0.2;
        const latPadding = (maxLat - minLat) * 0.2;
        
        // 创建西南和东北角点
        const sw = new T.LngLat(minLng - lngPadding, minLat - latPadding);
        const ne = new T.LngLat(maxLng + lngPadding, maxLat + latPadding);
        
        // 创建边界并设置地图视野
        const bounds = new T.LngLatBounds(sw, ne);
        window.map.setViewport(bounds);
    }

    /**
     * 获取最小外包矩形
     */
    async getMinimumBoundingRectangle() {
        try {
            // 检查是否有航点数据
            if (!this.currentWaypoints || !this.currentWaypoints.rings) {
                throw new Error('没有可用的航点数据');
            }
            
            // 发送请求获取最小外包矩形
            const response = await fetch(`${this.apiBaseUrl}/api/waypoint/calculate_mbr`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    rings: this.currentWaypoints.rings
                })
            });
            
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`请求失败: ${response.status} ${errorText}`);
            }
            
            const data = await response.json();
            console.log('最小外包矩形数据:', data);
            
            return data;
            
        } catch (error) {
            console.error('获取最小外包矩形失败:', error);
            return {
                success: false,
                message: `获取最小外包矩形失败: ${error.message}`
            };
        }
    }

    /**
     * 在地图上显示航线
     */
    async showRouteOnMap() {
        console.log('准备显示航线');
        
        // ✨ 先清理地图显示，防止航线缓存
        this.clearMapDisplay();
        
        try {
            // 检查是否有航点数据
            if (!this.currentWaypoints || !this.currentWaypoints.rings) {
                alert('没有可用的图斑数据');
                return;
            }
            
            // 获取最小外包矩形
            const mbr = await this.getMinimumBoundingRectangle();
            
            if (!mbr || !mbr.success) {
                alert('获取最小外包矩形失败');
                return;
            }
            
            console.log('获取到最小外包矩形数据:', mbr);
            
            // 最小化航线选项模态框
            this.minimizeRouteOptionsModal();
            
            // 显示加载中提示
            alert('正在生成航线，请稍候...');
            
            // 发送请求生成航线（包含真实图斑边界数据）
            try {
                const response = await fetch(`${this.apiBaseUrl}/api/waypoint/generate_route`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        mbr: mbr.data,
                        rings: this.currentWaypoints.rings,  // 传递真实图斑边界数据
                        route_name: '图斑航线'
                    })
                });
                
                if (!response.ok) {
                    const errorText = await response.text();
                    throw new Error(`请求失败: ${response.status} ${errorText}`);
                }
                
                const routeResult = await response.json();
                console.log('航线生成结果:', routeResult);
                
                if (!routeResult.success || !routeResult.data) {
                    alert(`生成航线失败: ${routeResult.message || '未知错误'}`);
                    return;
                }
                
                // 显示航线结果模态框
                this.showRouteResultModal(routeResult.data);
                
            } catch (error) {
                console.error('生成航线失败:', error);
                alert(`生成航线失败: ${error.message}`);
            }
            
        } catch (error) {
            console.error('显示航线失败:', error);
            alert('显示航线失败: ' + error.message);
        }
    }
    
    /**
     * 显示航线结果模态框
     * @param {Object} routeData 航线数据
     */
    showRouteResultModal(routeData) {
        // 检查是否已经存在结果模态框
        let resultModal = document.getElementById('routeResultModal');
        
        if (!resultModal) {
            // 创建模态框
            resultModal = document.createElement('div');
            resultModal.id = 'routeResultModal';
            resultModal.className = 'modal';
            
            resultModal.innerHTML = `
                <div class="modal-content result-modal" style="width: 80%; max-width: 800px;">
                    <div class="modal-header">
                        <h2>图斑航线规划结果</h2>
                        <span id="closeRouteResultModal" class="close">&times;</span>
                    </div>
                    <div class="modal-body">
                        <div id="routeResultContent">
                            <!-- 结果内容将在这里动态填充 -->
                        </div>
                    </div>
                </div>
            `;
            
            document.body.appendChild(resultModal);
            
            // 绑定关闭按钮事件
            document.getElementById('closeRouteResultModal').addEventListener('click', () => {
                resultModal.style.display = 'none';
            });
            
            // 点击模态框外部关闭
            resultModal.addEventListener('click', (event) => {
                if (event.target === resultModal) {
                    resultModal.style.display = 'none';
                }
            });
        }
        
        // 获取内容容器
        const resultContent = document.getElementById('routeResultContent');
        
        // 构建结果内容HTML
        let contentHtml = `
            <div class="route-result-container" style="display: flex; flex-wrap: wrap; gap: 20px;">
                <!-- KMZ下载区域 -->
                <div class="kmz-section" style="flex: 1; min-width: 300px;">
                    <h3>航线文件下载</h3>
                    <p>使用以下链接下载航线KMZ文件，可导入到无人机飞控应用中</p>
                    <div style="margin: 15px 0;">
                        <a href="${this.staticBaseUrl}${routeData.kmz_file.url}" class="download-btn" download style="display: inline-block; padding: 8px 16px; background: #4CAF50; color: white; text-decoration: none; border-radius: 4px;">
                            下载KMZ航线文件
                        </a>
                    </div>`;
        
        // 添加司空2平台航线信息（如果存在）
        if (routeData.uploaded_kmz_files && routeData.uploaded_kmz_files.length > 0) {
            contentHtml += `
                    <div style="margin-top: 20px;">
                        <h3>司空2平台航线</h3>
                        <p>航线已上传至司空2平台，可使用DJI Pilot 2查看和使用</p>
                        <div style="margin: 15px 0;">
                            <table style="width: 100%; border-collapse: collapse; border: 1px solid #ddd;">
                                <thead>
                                    <tr style="background-color: #f2f2f2;">
                                        <th style="padding: 8px; text-align: left; border: 1px solid #ddd;">航线名称</th>
                                        <th style="padding: 8px; text-align: left; border: 1px solid #ddd;">状态</th>
                                    </tr>
                                </thead>
                                <tbody>`;
            
            routeData.uploaded_kmz_files.forEach(file => {
                contentHtml += `
                                    <tr>
                                        <td style="padding: 8px; text-align: left; border: 1px solid #ddd;">${file.name}</td>
                                        <td style="padding: 8px; text-align: left; border: 1px solid #ddd;">
                                            <span style="color: #4CAF50;">✓ 上传成功</span>
                                        </td>
                                    </tr>`;
            });
            
            contentHtml += `
                                </tbody>
                            </table>
                        </div>
                    </div>`;
        }
        
        contentHtml += `
                </div>
                
                <!-- 导航二维码区域 -->
                <div class="qr-section" style="flex: 1; min-width: 300px;">
                    <h3>导航二维码</h3>
                    <p>扫描以下二维码，可直接在手机上导航至航点位置</p>
                    <div class="qr-codes-container" style="display: flex; flex-wrap: wrap; gap: 15px; margin-top: 15px;">
        `;
        
        // 添加导航二维码
        if (routeData.qr_codes && routeData.qr_codes.length > 0) {
            routeData.qr_codes.forEach(qr => {
                contentHtml += `
                    <div class="qr-item" style="text-align: center;">
                        <img src="${this.staticBaseUrl}${qr.image}" alt="导航二维码${qr.id}" style="max-width: 150px; border: 1px solid #ddd;">
                        <p>航点${qr.id}</p>
                        <a href="${qr.navLink}" target="_blank" class="nav-link" style="font-size: 12px; display: inline-block; margin-top: 5px; color: #2196F3; text-decoration: none;">
                            打开导航链接
                        </a>
                    </div>
                `;
            });
        } else {
            contentHtml += `
                <p>没有可用的导航二维码</p>
            `;
        }
        
        contentHtml += `
                    </div>
                </div>
            </div>
        `;
        
        // 设置内容
        resultContent.innerHTML = contentHtml;
        
        // 显示模态框
        resultModal.style.display = 'block';
    }

    /**
     * 提取航点数据
     * @param {string} taskId 任务ID
     * @param {string} spotCode 图斑编码
     * @param {string} tbbsm 图斑标识码
     * @param {string} xzqdm 行政区代码
     */
    async extractWaypoints(taskId, spotCode, tbbsm, xzqdm, isLocalShp = false, shpFile = null) {
        console.log('提取航点参数:', { taskId, spotCode, tbbsm, xzqdm, isLocalShp, shpFile });
        console.log('tbbsm是否为空:', !tbbsm || tbbsm === '');
        console.log('xzqdm是否为空:', !xzqdm || xzqdm === '');
        console.log('是否为本地SHP:', isLocalShp);
        console.log('SHP文件:', shpFile);
        
        // 🎯 如果是本地SHP，直接触发批量处理流程
        if (isLocalShp && shpFile) {
            console.log('🚀 检测到本地SHP文件，触发批量处理流程');
            await this.processLocalShpBatch(taskId, spotCode, tbbsm, xzqdm, shpFile);
            return;
        }
        
        // ✨ 仅清理地图显示，不清理数据
        this.clearMapDisplay();
        
        // ✨ 检查是否为相同任务的重复点击
        const currentTaskKey = `${tbbsm}_${xzqdm}`;
        if (this.isMinimized && this.currentTaskKey === currentTaskKey) {
            // 如果是相同任务且模态框已最小化，则直接显示现有数据
            const waypointsModal = document.getElementById('waypointsModal');
            if (waypointsModal) {
                waypointsModal.style.display = 'block';
            }
            const routeOptionsModal = document.getElementById('routeOptionsModal');
            if (routeOptionsModal) {
                routeOptionsModal.style.display = 'none'; // 先隐藏航线选项模态框
            }
            return;
        }
        
        // ✨ 如果是不同任务，重置最小化状态并继续获取新数据
        this.isMinimized = false;
        this.currentTaskKey = currentTaskKey;
        
        // 检查必须的参数
        if (!tbbsm || !xzqdm) {
            console.error('缺少必要参数:', { tbbsm, xzqdm });
            alert('无法提取航点，缺少必要参数');
            return;
        }
        
        // 获取模态框元素
        const waypointsModal = document.getElementById('waypointsModal');
        const waypointsLoader = document.getElementById('waypointsLoader');
        const waypointsContent = document.getElementById('waypointsContent');
        
        if (!waypointsModal || !waypointsLoader || !waypointsContent) {
            console.error('航点模态框元素不存在');
            return;
        }
        
        // 显示加载中
        waypointsLoader.style.display = 'block';
        waypointsContent.innerHTML = '';
        waypointsModal.style.display = 'block';
        
        try {
            // 根据是否为本地SHP选择不同的API端点
            const apiEndpoint = isLocalShp ? '/api/task/process_local_shp' : '/api/waypoint/extract';
            console.log('使用API端点:', apiEndpoint);
            
            // 发送请求获取航点数据
            const requestBody = {
                taskId: taskId,
                spotCode: spotCode,
                tbbsm: tbbsm,
                xzqdm: xzqdm
            };
            
            // 如果是本地SHP，添加shp_file参数
            if (isLocalShp && shpFile) {
                requestBody.shp_file = shpFile;
            }
            
            console.log('发送请求体:', requestBody);
            
            const response = await fetch(`${this.apiBaseUrl}${apiEndpoint}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestBody)
            });
            
            // 隐藏加载器
            waypointsLoader.style.display = 'none';
            
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`请求失败: ${response.status} ${errorText}`);
            }
            
            const data = await response.json();
            console.log('航点数据:', data);
            
            if (data.success) {
                // ✨ 清理旧数据，然后存储新的航点数据
                this.currentWaypoints = null;
                this.currentRouteData = null;
                this.currentWaypoints = data.data;
                
                // 显示航点信息
                this.displayWaypoints(data.data);
            } else {
                // 显示错误信息
                waypointsContent.innerHTML = `
                    <div class="error-message">
                        <p>获取航点失败: ${data.message || '未知错误'}</p>
                    </div>
                `;
            }
            
        } catch (error) {
            console.error('提取航点失败:', error);
            waypointsLoader.style.display = 'none';
            
            // 显示错误信息
            waypointsContent.innerHTML = `
                <div class="error-message">
                    <p>提取航点失败: ${error.message}</p>
                </div>
            `;
        }
    }
    
    /**
     * 显示航点数据
     * @param {Object} waypointsData 航点数据
     */
    displayWaypoints(waypointsData) {
        const waypointsContent = document.getElementById('waypointsContent');
        
        if (!waypointsContent) {
            console.error('航点内容元素不存在');
            return;
        }
        
        // 检查是否有rings数据
        if (!waypointsData || !waypointsData.rings) {
            waypointsContent.innerHTML = '<div class="info-message"><p>没有找到有效的航点数据</p></div>';
            return;
        }
        
        try {
            // 解析rings数据
            const ringsData = JSON.parse(waypointsData.rings);
            
            if (!ringsData.rings || !ringsData.rings.length || !ringsData.rings[0].length) {
                waypointsContent.innerHTML = '<div class="info-message"><p>航点数据格式有误</p></div>';
                return;
            }
            
            // 提取坐标点
            const coordinates = ringsData.rings[0];
            const totalPoints = coordinates.length;
            
            // 生成表格显示航点坐标
            let html = `
                <div class="waypoints-info">
                    <div class="info-item">
                        <span class="info-label">图斑标识码:</span>
                        <span class="info-value">${waypointsData.tbbsm || '-'}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">总航点数:</span>
                        <span class="info-value">${totalPoints}</span>
                    </div>
                </div>
                <div class="waypoints-table-container">
                    <table class="waypoints-table">
                        <thead>
                            <tr>
                                <th>序号</th>
                                <th>经度</th>
                                <th>纬度</th>
                            </tr>
                        </thead>
                        <tbody>
            `;
            
            // 添加每个航点的行
            coordinates.forEach((coord, index) => {
                const longitude = coord[0].toFixed(6);
                const latitude = coord[1].toFixed(6);
                
                html += `
                    <tr>
                        <td>${index + 1}</td>
                        <td>${longitude}</td>
                        <td>${latitude}</td>
                    </tr>
                `;
            });
            
            html += `
                        </tbody>
                    </table>
                </div>
            `;
            
            waypointsContent.innerHTML = html;
            
        } catch (error) {
            console.error('解析航点数据失败:', error);
            waypointsContent.innerHTML = `
                <div class="error-message">
                    <p>解析航点数据失败: ${error.message}</p>
                </div>
            `;
        }
    }
    
    /**
     * 下载航点数据
     */
    downloadWaypoints() {
        if (!this.currentWaypoints || !this.currentWaypoints.rings) {
            alert('没有可下载的航点数据');
            return;
        }
        
        try {
            // 解析rings数据
            const ringsData = JSON.parse(this.currentWaypoints.rings);
            
            if (!ringsData.rings || !ringsData.rings.length) {
                alert('航点数据格式有误，无法下载');
                return;
            }
            
            // 提取坐标点
            const coordinates = ringsData.rings[0];
            
            // 创建CSV内容
            let csvContent = "序号,经度,纬度\n";
            
            // 添加每个航点
            coordinates.forEach((coord, index) => {
                const longitude = coord[0].toFixed(6);
                const latitude = coord[1].toFixed(6);
                csvContent += `${index + 1},${longitude},${latitude}\n`;
            });
            
            // 创建Blob对象并下载
            const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
            const url = URL.createObjectURL(blob);
            const link = document.createElement('a');
            
            // 设置文件名
            const fileName = `航点_${this.currentWaypoints.tbbsm || 'waypoints'}_${new Date().toISOString().slice(0, 10)}.csv`;
            
            // 配置下载链接
            link.setAttribute('href', url);
            link.setAttribute('download', fileName);
            link.style.display = 'none';
            
            // 添加到文档并触发点击
            document.body.appendChild(link);
            link.click();
            
            // 清理
            document.body.removeChild(link);
            URL.revokeObjectURL(url);
            
            console.log('航点数据下载完成');
            
        } catch (error) {
            console.error('下载航点数据失败:', error);
            alert(`下载航点数据失败: ${error.message}`);
        }
    }
    
    /**
     * 关闭航点模态框
     */
    closeWaypointsModal() {
        const waypointsModal = document.getElementById('waypointsModal');
        if (waypointsModal) {
            waypointsModal.style.display = 'none';
            this.isMinimized = false; // 关闭时重置最小化状态
        }
    }

    /**
     * 处理本地SHP文件的批量流程
     * @param {string} taskId 任务ID
     * @param {string} spotCode 图斑编码
     * @param {string} tbbsm 图斑标识码
     * @param {string} xzqdm 行政区代码
     * @param {string} shpFile SHP文件名
     */
    async processLocalShpBatch(taskId, spotCode, tbbsm, xzqdm, shpFile) {
        console.log('🚀 开始处理本地SHP批量流程');
        console.log('参数:', { taskId, spotCode, tbbsm, xzqdm, shpFile });
        
        // 清理地图显示
        this.clearMapDisplay();
        
        // 显示加载提示
        const loadingMsg = document.createElement('div');
        loadingMsg.id = 'localShpLoadingMsg';
        loadingMsg.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(0, 0, 0, 0.8);
            color: white;
            padding: 30px 50px;
            border-radius: 10px;
            z-index: 10001;
            font-size: 16px;
            text-align: center;
        `;
        loadingMsg.innerHTML = `
            <div class="loader" style="margin: 0 auto 15px;"></div>
            <p>正在处理本地SHP文件...</p>
            <p id="localShpProgress">解析图斑数据中...</p>
        `;
        document.body.appendChild(loadingMsg);
        
        try {
            // 1. 调用后端API获取SHP文件中的所有图斑数据
            const progressEl = document.getElementById('localShpProgress');
            if (progressEl) progressEl.textContent = '正在读取SHP文件...';
            
            const response = await fetch(`${this.apiBaseUrl}/api/task/process_local_shp`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    taskId: taskId,
                    spotCode: spotCode,
                    tbbsm: tbbsm,
                    xzqdm: xzqdm,
                    shp_file: shpFile
                })
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${await response.text()}`);
            }
            
            const data = await response.json();
            console.log('📥 本地SHP数据:', data);
            
            if (!data.success || !data.data || !data.data.rings) {
                throw new Error(data.message || '获取SHP数据失败');
            }
            
            // 2. 解析rings数据，提取所有图斑
            if (progressEl) progressEl.textContent = '解析图斑边界...';
            
            const ringsData = JSON.parse(data.data.rings);
            const allRings = ringsData.rings || [];
            
            if (allRings.length === 0) {
                throw new Error('SHP文件中没有找到图斑数据');
            }
            
            console.log(`📊 找到 ${allRings.length} 个图斑`);
            
            // 3. 🔧 关键修复：将每个ring转换为独立任务，每个任务只包含一个图斑
            if (progressEl) progressEl.textContent = `处理 ${allRings.length} 个图斑...`;
            
            const tasks = [];
            for (let index = 0; index < allRings.length; index++) {
                const ring = allRings[index];
                
                // 为每个图斑创建独立的任务对象
                const task = {
                    id: `${taskId}_polygon_${index}`,
                    spot_code: `${spotCode}_图斑${index + 1}`,  // 更清晰的命名
                    tbbsm: `${tbbsm}_${index}`,
                    xzqdm: xzqdm,
                    district: '本地SHP',
                    operators: '系统',
                    is_local_shp: false,  // 🔧 改为false，让batchShowPolygons正常处理
                    shp_file: shpFile,
                    // 🔧 直接存储rings字符串（与API返回格式一致）
                    rings_data: JSON.stringify({ rings: [ring] })
                };
                
                tasks.push(task);
            }
            
            console.log(`✅ 已转换为 ${tasks.length} 个独立任务`);
            console.log(`📋 任务示例:`, tasks[0]);
            
            // 4. 调用批量显示方法（触发聚类）
            if (progressEl) progressEl.textContent = '显示图斑并进行聚类...';
            
            // 移除加载提示
            const loadingMsgEl = document.getElementById('localShpLoadingMsg');
            if (loadingMsgEl && loadingMsgEl.parentNode) {
                document.body.removeChild(loadingMsgEl);
            }
            
            // 调用批量显示方法
            await this.batchShowPolygons(tasks);
            
            console.log('✅ 本地SHP批量处理完成');
            
        } catch (error) {
            console.error('❌ 处理本地SHP失败:', error);
            
            // 移除加载提示
            const loadingMsgEl = document.getElementById('localShpLoadingMsg');
            if (loadingMsgEl && loadingMsgEl.parentNode) {
                document.body.removeChild(loadingMsgEl);
            }
            
            alert(`处理本地SHP失败: ${error.message}`);
        }
    }

    /**
     * 批量生成航线（基于多边形顶点）
     */
    async generateBatchRoutes() {
        console.log('🚁 开始批量生成航线...');
        
        if (!this.currentClusters || this.currentClusters.length === 0) {
            alert('没有可用的聚类数据，请先选择图斑任务');
            return;
        }
        
        // 显示加载提示
        const loadingMsg = document.createElement('div');
        loadingMsg.id = 'routeGenerationLoading';
        loadingMsg.style.cssText = `
            position: fixed;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            background: rgba(0, 0, 0, 0.8);
            color: white;
            padding: 30px 50px;
            border-radius: 10px;
            z-index: 10001;
            font-size: 16px;
            text-align: center;
        `;
        loadingMsg.innerHTML = `
            <div class="loader" style="margin: 0 auto 15px;"></div>
            <p>正在生成航线...</p>
            <p id="routeGenerationProgress">准备数据中...</p>
        `;
        document.body.appendChild(loadingMsg);
        
        try {
            // 🔥 清空并重建 centerToPlotMap 映射表
            this.centerToPlotMap = {};
            console.log('🗺️ 开始建立图斑中心坐标映射表...');
            
            // 准备请求数据
            const clustersData = this.currentClusters.map((cluster, clusterIndex) => {
                return {
                    id: `cluster${clusterIndex + 1}`,
                    tasks: cluster.points.map((point, pointIndex) => {
                        const centerLng = point.lng;
                        const centerLat = point.lat;
                        const spotCode = point.spotCode;
                        
                        // 🔥 修复：使用spotCode作为key，避免center坐标相同时被覆盖
                        // 同时也保存center坐标的映射（使用数组存储多个spotCode）
                        const centerKey = `${centerLng},${centerLat}`;
                        if (!this.centerToPlotMap[centerKey]) {
                            this.centerToPlotMap[centerKey] = [];
                        }
                        this.centerToPlotMap[centerKey].push(spotCode);
                        
                        // 同时建立spotCode到center的反向映射
                        if (!this.spotCodeToCenterMap) {
                            this.spotCodeToCenterMap = {};
                        }
                        this.spotCodeToCenterMap[spotCode] = [centerLng, centerLat];
                        
                        console.log(`   映射: center(${centerKey}) → plot_id(${spotCode})`);
                        
                        return {
                            spotCode: spotCode,
                            center: [centerLng, centerLat],
                            rings: point.polygonData.rings  // 图斑边界数据
                        };
                    })
                };
            });
            
            console.log(`✅ 映射表建立完成，共 ${Object.keys(this.spotCodeToCenterMap || {}).length} 个图斑`);
            console.log('📋 spotCode映射表:', this.spotCodeToCenterMap);
            console.log('📋 center映射表（可能有重复）:', this.centerToPlotMap);
            
            const requestData = {
                clusters: clustersData,
                route_name: `批量图斑航线_${new Date().toISOString().slice(0, 19).replace('T', '_')}`,
                drone_model: 'M3E'  // 使用M3E机型
            };
            
            console.log('📤 发送批量航线生成请求:', requestData);
            
            // 更新进度
            const progressEl = document.getElementById('routeGenerationProgress');
            if (progressEl) {
                progressEl.textContent = `正在处理 ${clustersData.length} 个聚类...`;
            }
            
            // 调用API
            const response = await fetch(`${this.apiBaseUrl}/api/waypoint/generate_batch_route`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(requestData)
            });
            
            if (!response.ok) {
                const errorText = await response.text();
                throw new Error(`请求失败: ${response.status} ${errorText}`);
            }
            
            const result = await response.json();
            console.log('📥 批量航线生成结果:', result);
            
            // 移除加载提示
            const loadingMsgEl = document.getElementById('routeGenerationLoading');
            if (loadingMsgEl && loadingMsgEl.parentNode) {
                document.body.removeChild(loadingMsgEl);
            }
            
            if (!result.success || !result.data) {
                alert(`生成航线失败: ${result.message || '未知错误'}`);
                return;
            }
            
            // 检查kmz_files数组
            if (!result.data.kmz_files || result.data.kmz_files.length === 0) {
                alert('生成航线失败: 没有生成任何KMZ文件');
                return;
            }
            // 显示航线生成结果（传递kmz_files数组）
            this.showBatchRouteResults(result.data.kmz_files);
            
            // 在地图上显示航线航点
            this.displayRouteWaypoints(result.data.kmz_files);
            
            
        } catch (error) {
            console.error('❌ 批量生成航线失败:', error);
            
            // 移除加载提示
            const loadingMsgEl = document.getElementById('routeGenerationLoading');
            if (loadingMsgEl && loadingMsgEl.parentNode) {
                document.body.removeChild(loadingMsgEl);
            }
            
            alert(`生成航线失败: ${error.message}`);
        }
    }

    /**
     * 显示批量航线生成结果
     * @param {Array} routeResults 航线结果数组
     */
    showBatchRouteResults(routeResults) {
        console.log('📊 显示批量航线结果:', routeResults);
        
        // 💾 保存航线结果数据供后续使用
        this.currentRouteResults = routeResults;
        
        // 创建结果模态框
        let resultModal = document.getElementById('batchRouteResultModal');
        
        if (!resultModal) {
            resultModal = document.createElement('div');
            resultModal.id = 'batchRouteResultModal';
            resultModal.className = 'modal';
            resultModal.style.display = 'block';
            
            resultModal.innerHTML = `
                <div class="modal-content" style="width: 90%; max-width: 1200px; max-height: 90vh; overflow-y: auto;">
                    <div class="modal-header">
                        <h2>🚁 批量航线生成结果</h2>
                        <div style="display: flex; align-items: center; gap: 10px;">
                            <span id="minimizeBatchRouteResultModal" title="最小化" style="cursor: pointer; font-size: 24px; font-weight: bold;">_</span>
                            <span id="closeBatchRouteResultModal" class="close">&times;</span>
                        </div>
                    </div>
                    <div class="modal-body">
                        <div id="batchRouteResultContent"></div>
                    </div>
                </div>
            `;
            
            document.body.appendChild(resultModal);
            
            // 绑定关闭和最小化按钮
            document.getElementById('closeBatchRouteResultModal').addEventListener('click', () => {
                resultModal.style.display = 'none';
                // 隐藏浮动按钮
                const floatingBtn = document.getElementById('showRouteResultBtn');
                if (floatingBtn) {
                    floatingBtn.style.display = 'none';
                }
            });
            
            document.getElementById('minimizeBatchRouteResultModal').addEventListener('click', () => {
                resultModal.style.display = 'none';
                console.log('✅ 模态框已最小化，航点和图斑保留在地图上');
                // 显示浮动按钮
                this.showFloatingButton();
            });
            
            resultModal.addEventListener('click', (event) => {
                if (event.target === resultModal) {
                    resultModal.style.display = 'none';
                    // 显示浮动按钮
                    this.showFloatingButton();
                }
            });
        } else {
            resultModal.style.display = 'block';
        }
        
        // 构建结果内容
        const resultContent = document.getElementById('batchRouteResultContent');
        
        let contentHtml = `
            <div style="margin-bottom: 20px; padding: 15px; background: #e8f5e9; border-radius: 8px;">
                <h3 style="margin: 0 0 10px 0; color: #2e7d32;">✅ 成功生成 ${routeResults.length} 个航线</h3>
                <p style="margin: 5px 0; color: #555;">所有航线已上传至司空2平台，可使用DJI Pilot 2查看和执行</p>
            </div>
        `;
        
        // 为每个聚类显示结果
        routeResults.forEach((result, index) => {
            const clusterColors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E2'];
            const color = clusterColors[index % clusterColors.length];
            
            // 获取KMZ文件信息
            const kmzFile = result.kmz_file || {};
            const kmzUrl = kmzFile.url || '';
            
            // 获取二维码信息
            const qrCodes = result.qr_codes || [];
            const qrCodeUrl = qrCodes.length > 0 ? qrCodes[0].image : '';
            
            // 获取上传信息
            const uploadedInfo = result.uploaded_info || {};
            const uploadStatus = uploadedInfo.name ? '✓ 已上传' : '✗ 未上传';
            const uploadColor = uploadedInfo.name ? '#4CAF50' : '#f44336';
            
            contentHtml += `
                <div style="margin-bottom: 25px; padding: 20px; border: 2px solid ${color}; border-radius: 8px; background: white;">
                    <h3 style="margin: 0 0 15px 0; color: ${color};">
                        <span style="display: inline-block; width: 20px; height: 20px; background: ${color}; border-radius: 50%; margin-right: 8px;"></span>
                        聚类 ${index + 1}
                    </h3>
                    
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 20px;">
                        <!-- 航线信息 -->
                        <div>
                            <h4 style="margin: 0 0 10px 0; color: #333;">📋 航线信息</h4>
                            <table style="width: 100%; border-collapse: collapse;">
                                <tr>
                                    <td style="padding: 8px; border: 1px solid #ddd; background: #f5f5f5;"><strong>聚类ID:</strong></td>
                                    <td style="padding: 8px; border: 1px solid #ddd;">${result.cluster_id || (index + 1)}</td>
                                </tr>
                                <tr>
                                    <td style="padding: 8px; border: 1px solid #ddd; background: #f5f5f5;"><strong>图斑数量:</strong></td>
                                    <td style="padding: 8px; border: 1px solid #ddd;">${result.task_count || result.plot_count || '-'} 个</td>
                                </tr>
                                <tr>
                                    <td style="padding: 8px; border: 1px solid #ddd; background: #f5f5f5;"><strong>航点数量:</strong></td>
                                    <td style="padding: 8px; border: 1px solid #ddd;">${result.waypoint_count || '-'} 个</td>
                                </tr>
                                <tr>
                                    <td style="padding: 8px; border: 1px solid #ddd; background: #f5f5f5;"><strong>上传状态:</strong></td>
                                    <td style="padding: 8px; border: 1px solid #ddd;">
                                        <span style="color: ${uploadColor}; font-weight: bold;">${uploadStatus}</span>
                                    </td>
                                </tr>
                            </table>
                            
                            <div style="margin-top: 15px;">
                                <a href="${this.staticBaseUrl}${kmzUrl}"
                                   class="btn"
                                   download
                                   style="display: inline-block; padding: 10px 20px; background: #4CAF50; color: white; text-decoration: none; border-radius: 4px; text-align: center; margin-right: 10px;">
                                    📥 下载KMZ文件
                                </a>
                                <button onclick="window.waypointExtractor.sendKMZWithWaypoints(${index})"
                                   class="btn"
                                   style="display: inline-block; padding: 10px 20px; background: #FF6B6B; color: white; border: none; border-radius: 4px; cursor: pointer; text-align: center;">
                                    🚁 开始执行航线任务
                                </button>
                            </div>
                        </div>
                        
                        <!-- 导航二维码 -->
                        <div>
                            <h4 style="margin: 0 0 10px 0; color: #333;">📱 导航二维码</h4>
                            <div style="text-align: center; padding: 15px; background: #f9f9f9; border-radius: 8px;">
                                ${qrCodeUrl ? `
                                    <img src="${this.staticBaseUrl}${qrCodeUrl}"
                                         alt="导航二维码"
                                         style="max-width: 200px; border: 2px solid #ddd; border-radius: 8px;"
                                         onerror="this.style.display='none'; this.nextElementSibling.style.display='block';">
                                    <p style="display: none; color: #f44336;">二维码加载失败</p>
                                    <p style="margin: 10px 0 0 0; color: #666; font-size: 14px;">扫描二维码导航至聚类中心</p>
                                ` : `
                                    <p style="color: #f44336;">未生成二维码</p>
                                `}
                            </div>
                        </div>
                    </div>
                </div>
            `;
        });
        
        resultContent.innerHTML = contentHtml;
    }
    
    /**
     * 在地图上显示航线的实际航点
     * @param {Array} kmzFiles KMZ文件数组
     */
    displayRouteWaypoints(kmzFiles) {
        console.log('🗺️ 开始在地图上显示航线航点');
        
        if (!window.map || !kmzFiles || kmzFiles.length === 0) {
            console.warn('地图对象不存在或没有KMZ文件数据');
            return;
        }
        
        // 确保编辑对话框已创建
        if (!document.getElementById('waypointEditDialog')) {
            console.log('📝 创建航点编辑对话框');
            try {
                this.createWaypointEditDialog();
            } catch (error) {
                console.error('创建编辑对话框失败:', error);
            }
        }
        
        // 不清除地图图层，保留图斑显示
        console.log('✅ 保留现有图斑，仅添加航点和连线');
        
        // 聚类颜色
        const clusterColors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E2'];
        
        // 初始化航点标记存储
        this.waypointMarkers = {};
        this.editedWaypoints = this.editedWaypoints || {};
        
        // 为每个聚类绘制航点和连线
        kmzFiles.forEach((kmzFile, clusterIndex) => {
            const waypoints = kmzFile.waypoints || [];
            
            if (waypoints.length === 0) {
                console.warn(`聚类 ${clusterIndex + 1} 没有航点数据`);
                return;
            }
            
            // 初始化该聚类的编辑数据（如果不存在）
            if (!this.editedWaypoints[clusterIndex]) {
                this.editedWaypoints[clusterIndex] = JSON.parse(JSON.stringify(waypoints));
            }
            
            const color = clusterColors[clusterIndex % clusterColors.length];
            console.log(`🎨 绘制聚类 ${clusterIndex + 1}，颜色: ${color}，航点数: ${waypoints.length}`);
            
            // 绘制航点连线和标记
            try {
                this.drawWaypointLines(clusterIndex, color);
                this.drawWaypointMarkers(clusterIndex, color);
            } catch (error) {
                console.error(`绘制聚类 ${clusterIndex + 1} 失败:`, error);
            }
            
            console.log(`✅ 聚类 ${clusterIndex + 1} 所有航点已绘制`);
        });
        
        // 调整地图视野以显示所有航点
        const allWaypoints = [];
        kmzFiles.forEach(kmzFile => {
            if (kmzFile.waypoints) {
                allWaypoints.push(...kmzFile.waypoints);
            }
        });
        
        if (allWaypoints.length > 0) {
            const lngs = allWaypoints.map(wp => wp.lng);
            const lats = allWaypoints.map(wp => wp.lat);
            
            const minLng = Math.min(...lngs);
            const maxLng = Math.max(...lngs);
            const minLat = Math.min(...lats);
            const maxLat = Math.max(...lats);
            
            // 添加边距
            const lngPadding = (maxLng - minLng) * 0.1;
            const latPadding = (maxLat - minLat) * 0.1;
            
            const sw = new T.LngLat(minLng - lngPadding, minLat - latPadding);
            const ne = new T.LngLat(maxLng + lngPadding, maxLat + latPadding);
            const bounds = new T.LngLatBounds(sw, ne);
            
            window.map.setViewport(bounds);
            console.log('✅ 地图视野已调整');
        }
        
        console.log('✅ 所有航线航点显示完成');
        
        // 显示编辑模式切换按钮
        this.showEditModeToggle();
    }
    
    /**
     * 显示浮动按钮（用于恢复模态框）
     */
    showFloatingButton() {
        console.log('📋 显示浮动按钮');
        
        // 检查是否已存在浮动按钮
        let floatingBtn = document.getElementById('showRouteResultBtn');
        
        if (!floatingBtn) {
            // 创建浮动按钮
            floatingBtn = document.createElement('button');
            floatingBtn.id = 'showRouteResultBtn';
            floatingBtn.innerHTML = '📋 查看航线结果';
            floatingBtn.style.cssText = `
                position: fixed;
                bottom: 30px;
                right: 30px;
                padding: 15px 25px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 50px;
                font-size: 16px;
                font-weight: bold;
                cursor: pointer;
                box-shadow: 0 4px 15px rgba(102, 126, 234, 0.4);
                z-index: 9999;
                transition: all 0.3s ease;
            `;
            
            // 添加悬停效果
            floatingBtn.addEventListener('mouseenter', () => {
                floatingBtn.style.transform = 'translateY(-3px)';
                floatingBtn.style.boxShadow = '0 6px 20px rgba(102, 126, 234, 0.6)';
            });
            
            floatingBtn.addEventListener('mouseleave', () => {
                floatingBtn.style.transform = 'translateY(0)';
                floatingBtn.style.boxShadow = '0 4px 15px rgba(102, 126, 234, 0.4)';
            });
            
            // 点击按钮恢复模态框
            floatingBtn.addEventListener('click', () => {
                const resultModal = document.getElementById('batchRouteResultModal');
                if (resultModal) {
                    resultModal.style.display = 'block';
                    floatingBtn.style.display = 'none';
                    console.log('✅ 模态框已恢复显示');
                }
            });
            
            document.body.appendChild(floatingBtn);
            console.log('✅ 浮动按钮已创建');
        } else {
            // 如果已存在，直接显示
            floatingBtn.style.display = 'block';
            console.log('✅ 浮动按钮已显示');
        }
    }

    /**
     * 创建航点编辑对话框
     */
    createWaypointEditDialog() {
        if (document.getElementById('waypointEditDialog')) {
            return;
        }
        
        const dialogHtml = `
            <div id="waypointEditDialog" class="modal" style="display: none;">
                <div class="modal-content" style="width: 450px; max-width: 90%;">
                    <div class="modal-header">
                        <h2>编辑航点</h2>
                        <span id="closeWaypointEditDialog" class="close">&times;</span>
                    </div>
                    <div class="modal-body">
                        <div style="margin-bottom: 15px;">
                            <label style="display: block; margin-bottom: 5px; font-weight: bold;">经度:</label>
                            <input type="text" id="waypointLng" readonly style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; background: #f5f5f5;">
                        </div>
                        <div style="margin-bottom: 15px;">
                            <label style="display: block; margin-bottom: 5px; font-weight: bold;">纬度:</label>
                            <input type="text" id="waypointLat" readonly style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; background: #f5f5f5;">
                        </div>
                        <div style="margin-bottom: 15px;">
                            <label style="display: block; margin-bottom: 5px; font-weight: bold;">高度 (米):</label>
                            <input type="number" id="waypointAlt" placeholder="请输入高度" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;" min="0" max="500" step="1">
                        </div>
                        <div style="margin-bottom: 15px;">
                            <label style="display: block; margin-bottom: 5px; font-weight: bold;">拍照角度 (度):</label>
                            <input type="number" id="waypointHeading" placeholder="默认朝向图斑中心" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;" min="-180" max="180" step="1">
                            <div style="margin-top: 5px; font-size: 12px; color: #666;">
                                <p style="margin: 2px 0;">💡 角度说明：正北=0°，正东=90°，正南=±180°，正西=-90°</p>
                                <p style="margin: 2px 0;">留空则自动朝向图斑中心</p>
                            </div>
                        </div>
                        <div style="display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px;">
                            <button id="deleteWaypointBtn" class="btn" style="background: #f44336;">删除航点</button>
                            <button id="saveWaypointBtn" class="btn" style="background: #4CAF50;">保存</button>
                            <button id="cancelWaypointEditBtn" class="btn" style="background: #999;">取消</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        const dialogContainer = document.createElement('div');
        dialogContainer.innerHTML = dialogHtml;
        document.body.appendChild(dialogContainer.firstElementChild);
        
        // 绑定事件
        document.getElementById('closeWaypointEditDialog').addEventListener('click', () => this.closeWaypointEditDialog());
        document.getElementById('cancelWaypointEditBtn').addEventListener('click', () => this.closeWaypointEditDialog());
        document.getElementById('saveWaypointBtn').addEventListener('click', () => this.saveWaypointEdit());
        document.getElementById('deleteWaypointBtn').addEventListener('click', () => this.deleteWaypoint());
        
        console.log('航点编辑对话框创建完成');
    }
    
    /**
     * 显示航点编辑对话框
     */
    showWaypointEditDialog(clusterIndex, wpIndex, waypoint, color) {
        const dialog = document.getElementById('waypointEditDialog');
        if (!dialog) return;
        
        // 保存当前编辑的航点信息
        this.currentEditingWaypoint = {
            clusterIndex: clusterIndex,
            wpIndex: wpIndex,
            color: color
        };
        
        // 填充数据
        document.getElementById('waypointLng').value = waypoint.lng.toFixed(6);
        document.getElementById('waypointLat').value = waypoint.lat.toFixed(6);
        document.getElementById('waypointAlt').value = waypoint.alt || 135;
        
        // 填充拍照角度
        const headingInput = document.getElementById('waypointHeading');
        if (waypoint.customHeading !== undefined && waypoint.customHeading !== null) {
            // 如果有自定义角度，显示自定义角度
            headingInput.value = waypoint.customHeading;
        } else if (waypoint.center && Array.isArray(waypoint.center) && waypoint.center.length === 2) {
            // 如果有图斑中心，计算并显示默认角度
            const defaultAngle = this.calculateAngle(waypoint.lng, waypoint.lat, waypoint.center[0], waypoint.center[1]);
            headingInput.placeholder = `默认朝向图斑中心 (${defaultAngle.toFixed(1)}°)`;
            headingInput.value = '';
        } else {
            // 没有图斑中心信息
            headingInput.placeholder = '默认朝向图斑中心';
            headingInput.value = '';
        }
        
        // 显示对话框
        dialog.style.display = 'block';
    }
    
    /**
     * 关闭航点编辑对话框
     */
    closeWaypointEditDialog() {
        const dialog = document.getElementById('waypointEditDialog');
        if (dialog) {
            dialog.style.display = 'none';
        }
        this.currentEditingWaypoint = null;
    }
    
    /**
     * 保存航点编辑
     */
    saveWaypointEdit() {
        if (!this.currentEditingWaypoint) return;
        
        const { clusterIndex, wpIndex, color } = this.currentEditingWaypoint;
        const newAlt = parseFloat(document.getElementById('waypointAlt').value);
        const headingInput = document.getElementById('waypointHeading').value;
        
        if (isNaN(newAlt) || newAlt < 0 || newAlt > 500) {
            alert('请输入有效的高度值（0-500米）');
            return;
        }
        
        // 更新航点高度
        this.editedWaypoints[clusterIndex][wpIndex].alt = newAlt;
        
        // 更新拍照角度
        if (headingInput !== '') {
            const newHeading = parseFloat(headingInput);
            if (isNaN(newHeading) || newHeading < -180 || newHeading > 180) {
                alert('请输入有效的角度值（-180到180度）');
                return;
            }
            this.editedWaypoints[clusterIndex][wpIndex].customHeading = newHeading;
            console.log(`✅ 航点已更新: 聚类${clusterIndex + 1}, 航点${wpIndex + 1}, 高度${newAlt}米, 角度${newHeading}°`);
        } else {
            // 清除自定义角度，使用默认朝向
            delete this.editedWaypoints[clusterIndex][wpIndex].customHeading;
            console.log(`✅ 航点已更新: 聚类${clusterIndex + 1}, 航点${wpIndex + 1}, 高度${newAlt}米, 角度=默认朝向图斑中心`);
        }
        
        // 关闭对话框
        this.closeWaypointEditDialog();
        
        // 重新绘制该聚类的航点（更新箭头方向）
        this.redrawClusterWaypoints(clusterIndex, color);
        
        alert(`航点已更新：高度 ${newAlt} 米${headingInput !== '' ? `，角度 ${headingInput}°` : '，朝向图斑中心'}`);
    }
    
    /**
     * 删除航点
     */
    deleteWaypoint() {
        if (!this.currentEditingWaypoint) return;
        
        const { clusterIndex, wpIndex, color } = this.currentEditingWaypoint;
        
        // 不允许删除聚类中心点
        if (wpIndex === 0) {
            alert('不能删除聚类中心点');
            return;
        }
        
        if (!confirm('确定要删除这个航点吗？')) {
            return;
        }
        
        // 从数据中删除
        this.editedWaypoints[clusterIndex].splice(wpIndex, 1);
        
        console.log(`✅ 航点已删除: 聚类${clusterIndex + 1}, 航点${wpIndex + 1}`);
        
        // 关闭对话框
        this.closeWaypointEditDialog();
        
        // 重新绘制该聚类的航点
        this.redrawClusterWaypoints(clusterIndex, color);
        
        alert('航点已删除');
    }
    
    /**
     * 重新绘制聚类的航点和连线
     */
    redrawClusterWaypoints(clusterIndex, color) {
        // 移除旧的标记、连线、起终点和箭头
        if (this.waypointMarkers[clusterIndex]) {
            if (this.waypointMarkers[clusterIndex].line) {
                window.map.removeOverLay(this.waypointMarkers[clusterIndex].line);
            }
            
            this.waypointMarkers[clusterIndex].markers.forEach(item => {
                window.map.removeOverLay(item.marker);
            });
            
            // 移除起终点标记
            if (this.waypointMarkers[clusterIndex].startEnd) {
                this.waypointMarkers[clusterIndex].startEnd.forEach(marker => {
                    window.map.removeOverLay(marker);
                });
            }
            
            // 移除朝向箭头
            if (this.waypointMarkers[clusterIndex].arrows) {
                this.waypointMarkers[clusterIndex].arrows.forEach(arrow => {
                    window.map.removeOverLay(arrow);
                });
                this.waypointMarkers[clusterIndex].arrows = [];
            }
        }
        
        // 重新绘制
        this.drawWaypointLines(clusterIndex, color);
        this.drawWaypointMarkers(clusterIndex, color);
        
        console.log(`✅ 聚类 ${clusterIndex + 1} 航点已重新绘制`);
    }
    
    /**
     * 绘制航点连线（虚线 + 起终点标记）
     */
    drawWaypointLines(clusterIndex, color) {
        const waypoints = this.editedWaypoints[clusterIndex] || [];
        
        if (waypoints.length > 1) {
            const linePoints = waypoints.map(wp => new T.LngLat(wp.lng, wp.lat));
            
            // 绘制虚线航线
            const polyline = new T.Polyline(linePoints, {
                color: color,
                weight: 4,  // 适中粗细
                opacity: 0.85,
                lineStyle: 'dashed'  // 虚线
            });
            
            if (!this.waypointMarkers[clusterIndex]) {
                this.waypointMarkers[clusterIndex] = { line: null, markers: [], startEnd: [] };
            }
            this.waypointMarkers[clusterIndex].line = polyline;
            
            window.map.addOverLay(polyline);
            
            // 添加起点标记（绿色）
            const startPoint = waypoints[0];
            const startMarker = new T.Marker(new T.LngLat(startPoint.lng, startPoint.lat), {
                icon: new T.Icon({
                    iconUrl: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`
                        <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 28 28">
                            <circle cx="14" cy="14" r="12" fill="#4CAF50" stroke="white" stroke-width="2.5"/>
                            <text x="14" y="18" text-anchor="middle" fill="white" font-size="12" font-weight="bold">起</text>
                        </svg>
                    `),
                    iconSize: new T.Point(28, 28),
                    iconAnchor: new T.Point(14, 14)
                })
            });
            window.map.addOverLay(startMarker);
            this.waypointMarkers[clusterIndex].startEnd.push(startMarker);
            
            // 添加终点标记（红色）
            const endPoint = waypoints[waypoints.length - 1];
            const endMarker = new T.Marker(new T.LngLat(endPoint.lng, endPoint.lat), {
                icon: new T.Icon({
                    iconUrl: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`
                        <svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 28 28">
                            <circle cx="14" cy="14" r="12" fill="#f44336" stroke="white" stroke-width="2.5"/>
                            <text x="14" y="18" text-anchor="middle" fill="white" font-size="12" font-weight="bold">终</text>
                        </svg>
                    `),
                    iconSize: new T.Point(28, 28),
                    iconAnchor: new T.Point(14, 14)
                })
            });
            window.map.addOverLay(endMarker);
            this.waypointMarkers[clusterIndex].startEnd.push(endMarker);
        }
    }
    
    /**
     * 绘制航点标记（带拍照朝向箭头）
     */
    drawWaypointMarkers(clusterIndex, color) {
        const waypoints = this.editedWaypoints[clusterIndex] || [];
        
        if (!this.waypointMarkers[clusterIndex]) {
            this.waypointMarkers[clusterIndex] = { line: null, markers: [], arrows: [] };
        }
        
        this.waypointMarkers[clusterIndex].markers = [];
        this.waypointMarkers[clusterIndex].arrows = this.waypointMarkers[clusterIndex].arrows || [];
        
        waypoints.forEach((wp, wpIndex) => {
            let marker;
            
            if (wpIndex === 0) {
                // 聚类中心点 - 大圆圈
                marker = new T.Marker(new T.LngLat(wp.lng, wp.lat), {
                    icon: new T.Icon({
                        iconUrl: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`
                            <svg xmlns="http://www.w3.org/2000/svg" width="32" height="32">
                                <circle cx="16" cy="16" r="14" fill="${color}" stroke="white" stroke-width="2"/>
                                <text x="16" y="21" text-anchor="middle" fill="white" font-size="12" font-weight="bold">C${clusterIndex + 1}</text>
                            </svg>
                        `),
                        iconSize: new T.Point(32, 32),
                        iconAnchor: new T.Point(16, 16)
                    })
                });
            } else {
                // 普通航点 - 小圆点
                marker = new T.Marker(new T.LngLat(wp.lng, wp.lat), {
                    icon: new T.Icon({
                        iconUrl: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`
                            <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14">
                                <circle cx="7" cy="7" r="5" fill="${color}" stroke="white" stroke-width="1.5"/>
                            </svg>
                        `),
                        iconSize: new T.Point(14, 14),
                        iconAnchor: new T.Point(7, 7)
                    })
                });
                
                // 绘制朝向箭头
                let angle = null;
                
                // 优先使用自定义角度
                if (wp.customHeading !== undefined && wp.customHeading !== null) {
                    angle = wp.customHeading;
                } else if (wp.center && Array.isArray(wp.center) && wp.center.length === 2) {
                    // 否则使用图斑中心计算角度
                    const centerLng = wp.center[0];
                    const centerLat = wp.center[1];
                    angle = this.calculateAngle(wp.lng, wp.lat, centerLng, centerLat);
                }
                
                // 如果有角度，绘制箭头
                if (angle !== null) {
                    this.drawDirectionArrow(wp.lng, wp.lat, angle, color, clusterIndex);
                }
            }
            
            marker.addEventListener('click', () => {
                if (this.isEditMode) {
                    this.showWaypointEditDialog(clusterIndex, wpIndex, wp, color);
                }
            });
            
            window.map.addOverLay(marker);
            
            this.waypointMarkers[clusterIndex].markers.push({
                marker: marker,
                data: wp,
                index: wpIndex
            });
        });
    }
    
    /**
     * 计算从点A到点B的角度（度数，正北为0度，顺时针）
     */
    calculateAngle(lng1, lat1, lng2, lat2) {
        const dLng = lng2 - lng1;
        const dLat = lat2 - lat1;
        
        // 使用atan2计算角度（弧度）
        const angleRad = Math.atan2(dLng, dLat);
        
        // 转换为度数
        let angleDeg = angleRad * 180 / Math.PI;
        
        // 规范化到0-360度
        if (angleDeg < 0) {
            angleDeg += 360;
        }
        
        return angleDeg;
    }
    
    /**
     * 绘制方向箭头（指向图斑中心）
     */
    drawDirectionArrow(lng, lat, angle, color, clusterIndex) {
        if (!window.map) return;
        
        // 箭头长度（米）
        const arrowLength = 30;
        
        // 计算箭头终点坐标（简化计算，适用于小范围）
        const R = 6371000; // 地球半径（米）
        const angleRad = angle * Math.PI / 180;
        
        const dLat = (arrowLength * Math.cos(angleRad)) / R * (180 / Math.PI);
        const dLng = (arrowLength * Math.sin(angleRad)) / (R * Math.cos(lat * Math.PI / 180)) * (180 / Math.PI);
        
        const endLng = lng + dLng;
        const endLat = lat + dLat;
        
        // 创建箭头线
        const arrowLine = new T.Polyline([
            new T.LngLat(lng, lat),
            new T.LngLat(endLng, endLat)
        ], {
            color: color,
            weight: 3,
            opacity: 0.8,
            lineStyle: 'solid'
        });
        
        window.map.addOverLay(arrowLine);
        
        // 创建箭头头部（三角形标记）
        const arrowHead = new T.Marker(new T.LngLat(endLng, endLat), {
            icon: new T.Icon({
                iconUrl: 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(`
                    <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">
                        <g transform="rotate(${angle} 8 8)">
                            <path d="M 8 2 L 12 10 L 8 8 L 4 10 Z" fill="${color}" stroke="white" stroke-width="1"/>
                        </g>
                    </svg>
                `),
                iconSize: new T.Point(16, 16),
                iconAnchor: new T.Point(8, 8)
            })
        });
        
        window.map.addOverLay(arrowHead);
        
        // 保存箭头引用以便后续删除
        if (!this.waypointMarkers[clusterIndex].arrows) {
            this.waypointMarkers[clusterIndex].arrows = [];
        }
        this.waypointMarkers[clusterIndex].arrows.push(arrowLine, arrowHead);
    }
    
    /**
     * 显示编辑模式切换按钮
     */
    showEditModeToggle() {
        let toggleBtn = document.getElementById('editModeToggleBtn');
        
        if (!toggleBtn) {
            toggleBtn = document.createElement('button');
            toggleBtn.id = 'editModeToggleBtn';
            toggleBtn.innerHTML = '✏️ 进入编辑模式';
            toggleBtn.style.cssText = `
                position: fixed;
                top: 80px;
                right: 20px;
                padding: 12px 20px;
                background: #2196F3;
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 14px;
                font-weight: bold;
                cursor: pointer;
                box-shadow: 0 2px 8px rgba(33, 150, 243, 0.4);
                z-index: 9998;
                transition: all 0.3s ease;
            `;
            
            toggleBtn.addEventListener('click', () => this.toggleEditMode());
            document.body.appendChild(toggleBtn);
        } else {
            toggleBtn.style.display = 'block';
        }
    }
    
    /**
     * 切换编辑模式
     */
    async toggleEditMode() {
        this.isEditMode = !this.isEditMode;
        const toggleBtn = document.getElementById('editModeToggleBtn');
        
        if (this.isEditMode) {
            toggleBtn.innerHTML = '✅ 退出编辑模式';
            toggleBtn.style.background = '#4CAF50';
            alert('编辑模式已开启\n\n• 点击航点可以修改高度或删除\n• 点击地图空白处可以添加新航点');
            
            this.enableMapClickToAddWaypoint();
        } else {
            toggleBtn.innerHTML = '✏️ 进入编辑模式';
            toggleBtn.style.background = '#2196F3';
            
            this.disableMapClickToAddWaypoint();
            
            // 退出编辑模式时，重新生成航线文件
            await this.regenerateRoutesAfterEdit();
        }
        
        console.log(`编辑模式: ${this.isEditMode ? '开启' : '关闭'}`);
    }
    
    /**
     * 启用地图点击添加航点
     */
    enableMapClickToAddWaypoint() {
        if (!window.map) return;
        
        this.mapClickHandler = (e) => {
            if (!this.isEditMode) return;
            
            const lnglat = e.lnglat;
            this.showAddWaypointDialog(lnglat.lng, lnglat.lat);
        };
        
        window.map.addEventListener('click', this.mapClickHandler);
        console.log('✅ 地图点击添加航点已启用');
    }
    
    /**
     * 禁用地图点击添加航点
     */
    disableMapClickToAddWaypoint() {
        if (!window.map || !this.mapClickHandler) return;
        
        window.map.removeEventListener('click', this.mapClickHandler);
        this.mapClickHandler = null;
        console.log('✅ 地图点击添加航点已禁用');
    }
    
    /**
     * 显示添加航点对话框
     */
    showAddWaypointDialog(lng, lat) {
        let addDialog = document.getElementById('addWaypointDialog');
        
        if (!addDialog) {
            const dialogHtml = `
                <div id="addWaypointDialog" class="modal" style="display: none;">
                    <div class="modal-content" style="width: 500px; max-width: 90%;">
                        <div class="modal-header">
                            <h2>添加新航点</h2>
                            <span id="closeAddWaypointDialog" class="close">&times;</span>
                        </div>
                        <div class="modal-body">
                            <div style="margin-bottom: 15px;">
                                <label style="display: block; margin-bottom: 5px; font-weight: bold;">经度:</label>
                                <input type="text" id="addWaypointLng" readonly style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; background: #f5f5f5;">
                            </div>
                            <div style="margin-bottom: 15px;">
                                <label style="display: block; margin-bottom: 5px; font-weight: bold;">纬度:</label>
                                <input type="text" id="addWaypointLat" readonly style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; background: #f5f5f5;">
                            </div>
                            <div style="margin-bottom: 15px;">
                                <label style="display: block; margin-bottom: 5px; font-weight: bold;">高度 (米):</label>
                                <input type="number" id="addWaypointAlt" placeholder="默认135米" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;" min="0" max="500" step="1">
                                <div style="margin-top: 5px; font-size: 12px; color: #666;">
                                    <p style="margin: 2px 0;">💡 留空则使用默认高度135米</p>
                                </div>
                            </div>
                            <div style="margin-bottom: 15px;">
                                <label style="display: block; margin-bottom: 5px; font-weight: bold;">拍照角度 (度):</label>
                                <input type="number" id="addWaypointHeading" placeholder="默认朝向图斑中心" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;" min="-180" max="180" step="1">
                                <div style="margin-top: 5px; font-size: 12px; color: #666;">
                                    <p style="margin: 2px 0;">💡 角度说明：正北=0°，正东=90°，正南=±180°，正西=-90°</p>
                                    <p style="margin: 2px 0;">留空则自动朝向图斑中心</p>
                                </div>
                            </div>
                            <div style="margin-bottom: 15px;">
                                <label style="display: block; margin-bottom: 5px; font-weight: bold;">添加到聚类:</label>
                                <select id="addWaypointCluster" style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;">
                                </select>
                            </div>
                            <div style="display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px;">
                                <button id="confirmAddWaypointBtn" class="btn" style="background: #4CAF50;">添加</button>
                                <button id="cancelAddWaypointBtn" class="btn" style="background: #999;">取消</button>
                            </div>
                        </div>
                    </div>
                </div>
            `;
            
            const dialogContainer = document.createElement('div');
            dialogContainer.innerHTML = dialogHtml;
            document.body.appendChild(dialogContainer.firstElementChild);
            
            addDialog = document.getElementById('addWaypointDialog');
            
            document.getElementById('closeAddWaypointDialog').addEventListener('click', () => {
                addDialog.style.display = 'none';
            });
            document.getElementById('cancelAddWaypointBtn').addEventListener('click', () => {
                addDialog.style.display = 'none';
            });
            document.getElementById('confirmAddWaypointBtn').addEventListener('click', () => this.confirmAddWaypoint());
        }
        
        document.getElementById('addWaypointLng').value = lng.toFixed(6);
        document.getElementById('addWaypointLat').value = lat.toFixed(6);
        
        const clusterSelect = document.getElementById('addWaypointCluster');
        clusterSelect.innerHTML = '';
        Object.keys(this.editedWaypoints).forEach(clusterIndex => {
            const option = document.createElement('option');
            option.value = clusterIndex;
            option.textContent = `聚类 ${parseInt(clusterIndex) + 1}`;
            clusterSelect.appendChild(option);
        });
        
        addDialog.style.display = 'block';
    }
    
    /**
     * 确认添加航点
     */
    confirmAddWaypoint() {
        const lng = parseFloat(document.getElementById('addWaypointLng').value);
        const lat = parseFloat(document.getElementById('addWaypointLat').value);
        const altInput = document.getElementById('addWaypointAlt').value;
        const headingInput = document.getElementById('addWaypointHeading').value;
        const clusterIndex = parseInt(document.getElementById('addWaypointCluster').value);
        
        if (isNaN(lng) || isNaN(lat)) {
            alert('请输入有效的坐标');
            return;
        }
        
        // 处理高度：如果用户没有输入，使用默认值135米
        let alt = 135;
        if (altInput !== '') {
            alt = parseFloat(altInput);
            if (isNaN(alt) || alt < 0 || alt > 500) {
                alert('高度必须在0-500米之间');
                return;
            }
        }
        
        // 创建新航点对象
        const newWaypoint = { lng, lat, alt };
        
        // 尝试获取图斑中心信息（从聚类的第一个航点）
        if (this.editedWaypoints[clusterIndex] && this.editedWaypoints[clusterIndex].length > 0) {
            const firstWaypoint = this.editedWaypoints[clusterIndex][0];
            if (firstWaypoint.center) {
                newWaypoint.center = firstWaypoint.center;
            }
        }
        
        // 处理拍照角度
        if (headingInput !== '') {
            const heading = parseFloat(headingInput);
            if (isNaN(heading) || heading < -180 || heading > 180) {
                alert('请输入有效的角度值（-180到180度）');
                return;
            }
            newWaypoint.customHeading = heading;
        }
        // 如果用户没有输入角度，不设置customHeading，让后端根据center计算
        
        this.editedWaypoints[clusterIndex].push(newWaypoint);
        
        console.log(`✅ 新航点已添加: 聚类${clusterIndex + 1}, 坐标(${lng.toFixed(6)}, ${lat.toFixed(6)}), 高度${alt}米${headingInput !== '' ? `, 角度${headingInput}°` : ', 朝向图斑中心'}`);
        
        const addDialog = document.getElementById('addWaypointDialog');
        if (addDialog) {
            addDialog.style.display = 'none';
        }
        
        const clusterColors = ['#FF6B6B', '#4ECDC4', '#45B7D1', '#FFA07A', '#98D8C8', '#F7DC6F', '#BB8FCE', '#85C1E2'];
        const color = clusterColors[clusterIndex % clusterColors.length];
        
        this.redrawClusterWaypoints(clusterIndex, color);
        
        alert(`新航点已添加：高度 ${alt} 米${headingInput !== '' ? `，角度 ${headingInput}°` : '，朝向图斑中心'}`);
    }
    
    /**
     * 退出编辑模式后重新生成航线文件
     */
    async regenerateRoutesAfterEdit() {
        try {
            // 检查是否有编辑过的航点
            if (!this.editedWaypoints || Object.keys(this.editedWaypoints).length === 0) {
                console.log('没有编辑过的航点，无需重新生成航线');
                return;
            }
            
            console.log('🔄 开始重新生成航线文件...');
            console.log('编辑后的航点数据:', this.editedWaypoints);
            
            // 显示加载提示
            const loadingMsg = document.createElement('div');
            loadingMsg.id = 'regenerateLoadingMsg';
            loadingMsg.style.cssText = `
                position: fixed;
                top: 50%;
                left: 50%;
                transform: translate(-50%, -50%);
                background: rgba(0, 0, 0, 0.8);
                color: white;
                padding: 20px 40px;
                border-radius: 8px;
                z-index: 10000;
                font-size: 16px;
            `;
            loadingMsg.textContent = '正在重新生成航线文件，请稍候...';
            document.body.appendChild(loadingMsg);
            
            // 将editedWaypoints转换为后端期望的clusters格式
            // 确保保留所有航点的完整信息（包括center和customHeading）
            const clusters = [];
            for (const clusterIndex in this.editedWaypoints) {
                const waypoints = this.editedWaypoints[clusterIndex].map(wp => {
                    // 保留所有字段
                    const waypointData = {
                        lng: wp.lng,
                        lat: wp.lat,
                        alt: wp.alt || 135
                    };
                    
                    // 保留图斑中心信息
                    if (wp.center) {
                        waypointData.center = wp.center;
                    }
                    
                    // 保留自定义朝向角度
                    if (wp.customHeading !== undefined && wp.customHeading !== null) {
                        waypointData.customHeading = wp.customHeading;
                    }
                    
                    return waypointData;
                });
                
                clusters.push({
                    id: `cluster${parseInt(clusterIndex) + 1}`,
                    waypoints: waypoints
                });
            }
            
            console.log('转换后的clusters数据:', clusters);
            
            // 调用后端API重新生成航线
            const response = await fetch(`${this.apiBaseUrl}/api/waypoint/regenerate_routes`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    clusters: clusters
                })
            });
            
            // 移除加载提示
            if (loadingMsg.parentNode) {
                loadingMsg.parentNode.removeChild(loadingMsg);
            }
            
            if (!response.ok) {
                throw new Error(`HTTP错误: ${response.status}`);
            }
            
            const result = await response.json();
            console.log('重新生成航线响应:', result);
            
            if (result.success) {
                // 不重新调用displayRouteWaypoints，避免清空地图
                // 只更新航点数据，保持地图上的图斑和航点显示
                console.log('✅ 航线文件重新生成成功，保持地图显示');
                
                // 🔧 更新编辑后的航点数据（使用返回的数据）
                if (result.data.kmz_files && result.data.kmz_files.length > 0) {
                    result.data.kmz_files.forEach((kmzFile, clusterIndex) => {
                        if (kmzFile.waypoints) {
                            this.editedWaypoints[clusterIndex] = kmzFile.waypoints;
                        }
                    });
                    
                    // 🔧 更新 currentRouteResults（用于"开始执行航线任务"按钮）
                    this.currentRouteResults = result.data.kmz_files;
                    console.log('✅ currentRouteResults已更新');
                    
                    // 🔧 更新前端模态框中的KMZ链接和二维码
                    this.updateRouteResultModal(result.data.kmz_files);
                }
                
                alert(`✅ 航线文件已重新生成！\n\n共生成 ${result.data.kmz_files.length} 个航线文件\n所有修改已同步到司空2平台\nKMZ文件和导航二维码已更新`);
            } else {
                throw new Error(result.message || '重新生成航线失败');
            }
            
        } catch (error) {
            console.error('❌ 重新生成航线失败:', error);
            alert(`重新生成航线失败: ${error.message}\n\n请检查网络连接或联系管理员`);
        }
    }
    
    /**
     * 更新航线结果模态框（编辑后）
     * @param {Array} kmzFiles 新的KMZ文件数组
     */
    updateRouteResultModal(kmzFiles) {
        console.log('🔄 更新航线结果模态框');
        
        const resultModal = document.getElementById('batchRouteResultModal');
        if (!resultModal) {
            console.warn('航线结果模态框不存在，无需更新');
            return;
        }
        
        // 重新生成模态框内容
        this.showBatchRouteResults(kmzFiles);
        
        // 如果模态框是隐藏的，不自动显示，保持用户的选择
        // 用户可以通过浮动按钮重新打开
        
        console.log('✅ 航线结果模态框已更新');
    }
}


// 创建全局实例
window.waypointExtractor = new WaypointExtractor();
console.log('✅ WaypointExtractor全局实例已创建');
