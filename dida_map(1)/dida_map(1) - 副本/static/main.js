// 主JavaScript文件
console.log('主脚本已加载');

// API配置
const apiConfig = {
    baseUrl: 'http://localhost:8080/api',
    wsUrl: 'ws://localhost:8080/api/location/ws',
    shpUpload: '/shp/upload', // SHP上传API路径
    staticBaseUrl: 'http://localhost:8080' // 静态资源基础URL
};

// 全局应用状态
const appState = {
    isRequestInProgress: false,
    currentRouteId: null,
    webSocket: null,
    wsReconnectAttempts: 0,
    maxWsReconnectAttempts: 5, // 最多重连5次
    wsReconnectInterval: 2000, // 初始重连间隔2秒
    heartbeatTimer: null,
    droneMarker: null,
    currentRouteOverlays: {
        markers: [],
        line: null,
        arrows: []
    }
};

// 处理SHP文件上传
function handleShpUpload(file) {
    console.log('处理SHP文件上传:', file.name);
    
    // 显示处理中模态框
    showProcessingModal();
    
    // 创建FormData对象
    const formData = new FormData();
    formData.append('shp_zip', file);  // 使用'shp_zip'作为字段名
    
    // 发送上传请求到后端8080端口
    fetch(`http://localhost:8080/api/shp/upload`, {
        method: 'POST',
        body: formData
    })
    .then(response => response.json())
    .then(data => {
        console.log('SHP上传响应数据:', data);
        // 输出二维码数据结构以便调试
        console.log('二维码数据:', data.qr_codes);
        console.log('KMZ文件数据:', data.kmz_files);
        
        hideProcessingModal();
        
        if (data.success) {
            // 显示结果模态框
            const resultModal = document.getElementById('shp-result-modal');
            
            if (resultModal) {
                // 获取结果容器元素
                const mapContainer = document.getElementById('shp-map-container');
                const qrCodesContainer = document.getElementById('shp-qr-codes-container');
                const kmzContainer = document.getElementById('shp-kmz-container');
                
                // 设置规划地图
                if (mapContainer) {
                    const mapImage = document.getElementById('shp-map-image');
                    if (mapImage && data.planning_map) {
                        // 确保URL是完整的
                        const mapUrl = data.planning_map.startsWith('http') 
                            ? data.planning_map 
                            : 'http://localhost:8080' + data.planning_map;
                        
                        console.log('地图URL:', mapUrl);
                        mapImage.src = mapUrl;
                        mapImage.style.display = 'block';
                        
                        // 添加预览按钮点击事件
                        const previewBtn = document.getElementById('preview-planning-map');
                        if (previewBtn) {
                            previewBtn.onclick = function() {
                                const modal = document.getElementById('fullscreen-preview-modal');
                                const image = document.getElementById('fullscreen-preview-image');
                                const titleElem = document.getElementById('fullscreen-preview-title');
                                
                                if (modal && image && titleElem) {
                                    image.src = mapUrl;
                                    titleElem.textContent = '航线规划总览图';
                                    modal.style.display = 'block';
                                }
                            };
                        }
                    }
                }
                
                // 设置导航二维码
                if (qrCodesContainer) {
                    // 添加样式
                    let qrHtml = `
                        <h3>导航二维码</h3>
                        <style>
                            .qr-grid {
                                display: grid;
                                grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
                                gap: 15px;
                                margin-top: 15px;
                            }
                            .qr-item {
                                text-align: center;
                                border: 1px solid #ddd;
                                border-radius: 5px;
                                padding: 10px;
                                background-color: white;
                            }
                            .qr-image {
                                max-width: 100%;
                                height: auto;
                                cursor: pointer;
                                margin-bottom: 8px;
                            }
                            .qr-name {
                                font-size: 12px;
                                color: #666;
                                display: block;
                            }
                        </style>
                        <div class="qr-grid">
                    `;
                    
                    if (data.qr_codes && data.qr_codes.length > 0) {
                        data.qr_codes.forEach((qr, index) => {
                            // 安全地获取URL
                            if (qr) {
                                // 检查URL属性
                                let qrUrl;
                                if (qr.image) {
                                    // 使用image属性
                                    qrUrl = qr.image.startsWith('http') 
                                        ? qr.image 
                                        : 'http://localhost:8080' + qr.image;
                                } else if (qr.url) {
                                    qrUrl = qr.url.startsWith('http') 
                                        ? qr.url 
                                        : 'http://localhost:8080' + qr.url;
                                } else if (qr.file_url) {
                                    // 尝试替代属性名
                                    qrUrl = qr.file_url.startsWith('http')
                                        ? qr.file_url
                                        : 'http://localhost:8080' + qr.file_url;
                                } else {
                                    console.log('无法找到二维码URL:', qr);
                                    return; // 跳过这个二维码
                                }
                                
                                // 检查名称属性
                                const qrName = qr.name || qr.file_name || `网格${qr.id || index}导航二维码`;
                                
                                console.log(`二维码 ${index+1} URL:`, qrUrl);
                                    
                                qrHtml += `
                                    <div class="qr-item">
                                        <img src="${qrUrl}" alt="${qrName}" class="qr-image" onclick="showQRFullscreen('${qrUrl}', '${qrName}')">
                                        <span class="qr-name">${qrName}</span>
                                    </div>
                                `;
                            }
                        });
                    } else {
                        qrHtml += '<p>没有生成导航二维码</p>';
                    }
                    
                    qrHtml += '</div>';
                    qrCodesContainer.innerHTML = qrHtml;
                }
                
                // 设置KMZ文件下载链接
                if (kmzContainer) {
                    let kmzHtml = `
                        <h3>航线KMZ文件</h3>
                        <style>
                            .kmz-list {
                                display: flex;
                                flex-direction: column;
                                gap: 8px;
                                margin-top: 15px;
                            }
                            .kmz-item {
                                padding: 8px;
                                border: 1px solid #ddd;
                                border-radius: 4px;
                                background-color: #f9f9f9;
                            }
                            .kmz-link {
                                color: #0066cc;
                                text-decoration: none;
                                display: block;
                                padding: 5px;
                            }
                            .kmz-link:hover {
                                text-decoration: underline;
                                background-color: #f0f0f0;
                            }
                        </style>
                        <div class="kmz-list">
                    `;
                    
                    if (data.kmz_files && data.kmz_files.length > 0) {
                        data.kmz_files.forEach((kmz, index) => {
                            // 安全地获取URL
                            if (kmz) {
                                // 检查URL属性
                                let kmzUrl;
                                if (kmz.url) {
                                    kmzUrl = kmz.url.startsWith('http') 
                                        ? kmz.url 
                                        : 'http://localhost:8080' + kmz.url;
                                } else if (kmz.file_url) {
                                    // 尝试替代属性名
                                    kmzUrl = kmz.file_url.startsWith('http')
                                        ? kmz.file_url
                                        : 'http://localhost:8080' + kmz.file_url;
                                } else {
                                    console.log('无法找到KMZ文件URL:', kmz);
                                    return; // 跳过这个文件
                                }
                                
                                // 检查名称属性
                                const kmzName = kmz.name || kmz.file_name || `航线文件 ${index + 1}`;
                                
                                console.log(`KMZ文件 ${index+1} URL:`, kmzUrl);
                                    
                                kmzHtml += `
                                    <div class="kmz-item">
                                        <a href="${kmzUrl}" download class="kmz-link">${kmzName}</a>
                                    </div>
                                `;
                            }
                        });
                    } else {
                        kmzHtml += '<p>没有生成KMZ航线文件</p>';
                    }
                    
                    kmzHtml += '</div>';
                    kmzContainer.innerHTML = kmzHtml;
                }
                
                // 显示模态框
                resultModal.style.display = 'block';
                
                // 添加全屏预览函数
                window.showQRFullscreen = function(url, title) {
                    console.log('二维码全屏预览:', url, title);
                    const modal = document.getElementById('fullscreen-preview-modal');
                    const image = document.getElementById('fullscreen-preview-image');
                    const titleElem = document.getElementById('fullscreen-preview-title');
                    
                    if (modal && image && titleElem) {
                        image.src = url;
                        titleElem.textContent = title || '二维码预览';
                        modal.style.display = 'block';
                    }
                };
                
                // 添加关闭按钮事件
                const closeBtn = document.getElementById('fullscreen-preview-close');
                if (closeBtn) {
                    closeBtn.onclick = function() {
                        document.getElementById('fullscreen-preview-modal').style.display = 'none';
                    };
                }
            } else {
                showMessage('处理成功，但无法显示结果模态框');
            }
        } else {
            // 显示错误消息
            showResultModal(`<p>处理SHP文件失败: ${data.error || '未知错误'}</p>`);
        }
    })
    .catch(error => {
        console.error('SHP上传请求异常:', error);
        hideProcessingModal();
        showResultModal(`<p>请求失败: ${error.message || '网络连接错误'}</p>`);
    });
}

// 页面加载完成后执行
document.addEventListener('DOMContentLoaded', function() {
    console.log('DOM加载完成，初始化事件绑定');
    
    // 检查天地图API是否加载
    if (typeof T === 'undefined') {
        console.error('天地图API未加载成功！请检查网络连接和API密钥');
        alert('天地图API未加载成功！请检查网络连接和API密钥');
    } else {
        console.log('天地图API已成功加载');
    }
    
    // 初始化按钮事件
    initButtonEvents();
    
    // 显示初始化完成消息
    showMessage('系统初始化完成，可以开始使用');
    
    // 测试全局函数是否可访问
    console.log('updateDroneLocation函数是否可用:', typeof updateDroneLocation === 'function');
    console.log('startDronePositionTest函数是否可用:', typeof startDronePositionTest === 'function');
});

// 设置关键按钮的禁用状态
function setActionButtonsDisabled(disabled) {
    const buttonIds = [
        'drawButton', 'droneStatusBtn', 'newButton1', 'getMediaResource',
        'odmBtn', 'aiBtn', 'submitRoute'
    ];
    buttonIds.forEach(id => {
        const button = document.getElementById(id);
        if (button) {
            button.disabled = disabled;
        }
    });
}

// 初始化按钮事件
function initButtonEvents() {
    console.log('初始化按钮事件');
    
    // 上传航线按钮
    const drawButton = document.getElementById('drawButton');
    if (drawButton) {
        console.log('找到上传航线按钮');
        drawButton.addEventListener('click', function() {
            console.log('点击了上传航线按钮');
            showInputModal();
        });
    } else {
        console.error('未找到上传航线按钮');
    }
    
    // 查询无人机状态按钮
    const droneStatusBtn = document.getElementById('droneStatusBtn');
    if (droneStatusBtn) {
        console.log('找到查询无人机状态按钮');
        droneStatusBtn.addEventListener('click', function() {
            console.log('点击了查询无人机状态按钮');
            fetchDroneStatus();
        });
    } else {
        console.error('未找到查询无人机状态按钮');
    }
    
    // 开始执行按钮
    const newButton1 = document.getElementById('newButton1');
    if (newButton1) {
        console.log('找到开始执行按钮');
        newButton1.addEventListener('click', function() {
            console.log('点击了开始执行按钮');
            loadRouteList();
        });
    } else {
        console.error('未找到开始执行按钮');
    }
    
    // 获取媒体资源按钮
    const getMediaResource = document.getElementById('getMediaResource');
    if (getMediaResource) {
        console.log('找到获取媒体资源按钮');
        getMediaResource.addEventListener('click', function() {
            console.log('点击了获取媒体资源按钮');
            loadFlightTaskList();
        });
    } else {
        console.error('未找到获取媒体资源按钮');
    }
    
    // ODM拼接按钮
    const odmBtn = document.getElementById('odmBtn');
    if (odmBtn) {
        console.log('找到ODM拼接按钮');
        odmBtn.addEventListener('click', function() {
            console.log('点击了ODM拼接按钮');
            // 确保odmProcessingUI已加载并初始化
            if (window.odmProcessingUI) {
                window.odmProcessingUI.openOdmModal();
            } else {
                console.error('ODM处理模块未加载');
            }
        });
    } else {
        console.error('未找到ODM拼接按钮');
    }
    
    // AI分析按钮
    const aiBtn = document.getElementById('aiBtn');
    if (aiBtn) {
        console.log('找到AI分析按钮');
        aiBtn.addEventListener('click', function() {
            console.log('点击了AI分析按钮');
            if (window.aiAnalysisUI) {
                window.aiAnalysisUI.openAiModal();
            } else {
                console.error('AI分析模块未加载');
            }
        });
    } else {
        console.error('未找到AI分析按钮');
    }
    
    // SHP图斑航线规划按钮
    const shpPlanningBtn = document.getElementById('shpPlanningBtn');
    const shpZipUpload = document.getElementById('shp-zip-upload');
    const shpFileName = document.getElementById('shp-file-name');
    const shpUploadModal = document.getElementById('shp-upload-modal');
    const shpUploadClose = document.getElementById('shp-upload-close');
    const shpUploadInput = document.getElementById('shp-upload-input');
    const shpUploadFilename = document.getElementById('shp-upload-filename');
    const shpUploadSubmit = document.getElementById('shp-upload-submit');

    if (shpPlanningBtn) {
        console.log('找到SHP航线规划按钮，添加点击事件');
        shpPlanningBtn.addEventListener('click', function() {
            console.log('点击了SHP航线规划按钮');
            // 显示上传模态框而不是直接触发文件选择器
            if (shpUploadModal) {
                shpUploadModal.style.display = 'block';
            } else {
                console.error('未找到SHP上传模态框');
                // 作为备选方案，保留原来的行为
                if (shpZipUpload) shpZipUpload.click();
            }
        });
    } else {
        console.error('未找到SHP航线规划按钮');
    }

    // 获取图斑任务按钮点击事件
    const getTaskBtn = document.getElementById('getTaskBtn');
    if (getTaskBtn) {
        console.log('找到获取图斑任务按钮，添加点击事件');
        getTaskBtn.addEventListener('click', function() {
            console.log('点击了获取图斑任务按钮');
            // 显示图斑任务模态框
            const taskModal = document.getElementById('taskModal');
            if (taskModal) {
                taskModal.style.display = 'block';
            } else {
                console.error('未找到图斑任务模态框');
            }
        });
    } else {
        console.error('未找到获取图斑任务按钮');
    }

    // 成果数据上传按钮点击事件
    const uploadEvidenceBtn = document.getElementById('uploadEvidenceBtn');
    if (uploadEvidenceBtn) {
        console.log('找到成果数据上传按钮，添加点击事件');
        uploadEvidenceBtn.addEventListener('click', function() {
            console.log('点击了成果数据上传按钮');
            // 显示成果数据上传模态框
            const uploadModal = document.getElementById('uploadModal');
            if (uploadModal) {
                uploadModal.style.display = 'block';
            } else {
                console.error('未找到成果数据上传模态框');
            }
        });
    } else {
        console.error('未找到成果数据上传按钮');
    }

    // 关闭SHP上传模态框
    if (shpUploadClose) {
        shpUploadClose.addEventListener('click', function() {
            shpUploadModal.style.display = 'none';
        });
    }

    // 监听SHP上传模态框中文件选择变化
    if (shpUploadInput) {
        shpUploadInput.addEventListener('change', function(event) {
            const file = event.target.files[0];
            if (file) {
                shpUploadFilename.textContent = `已选择: ${file.name}`;
                shpUploadSubmit.disabled = false;
            } else {
                shpUploadFilename.textContent = '';
                shpUploadSubmit.disabled = true;
            }
        });
    }

    // 处理SHP上传提交
    if (shpUploadSubmit) {
        shpUploadSubmit.addEventListener('click', function() {
            const file = shpUploadInput.files[0];
            if (file) {
                // 关闭上传模态框
                shpUploadModal.style.display = 'none';
                // 处理文件上传
                handleShpUpload(file);
            } else {
                alert('请先选择一个ZIP文件');
            }
        });
    }

    // 原有的SHP文件选择更改处理
    if (shpZipUpload) {
        shpZipUpload.addEventListener('change', function(event) {
            console.log('SHP文件选择变更');
            const file = event.target.files[0];
            if (file) {
                if(shpFileName) shpFileName.textContent = `已选择: ${file.name}`;
                handleShpUpload(file);
            }
        });
    } else {
        console.error('未找到SHP文件上传控件');
    }
    
    // 提交航线按钮
    const submitRoute = document.getElementById('submitRoute');
    if (submitRoute) {
        console.log('找到提交航线按钮');
        submitRoute.addEventListener('click', function() {
            console.log('点击了提交航线按钮');
            uploadRoute();
        });
    } else {
        console.error('未找到提交航线按钮');
    }
    
    // 关闭模态框按钮
    const closeButtons = document.querySelectorAll('.close, .close-modal, .close-route-list, .close-flight-task, .close-media-preview, .close-drone-status, #shp-close-modal');
    closeButtons.forEach(function(button) {
        button.addEventListener('click', function() {
            console.log('点击了关闭按钮:', button.id || button.className);
            hideAllModals();
        });
    });
    
    // 特别确保SHP结果模态框的关闭按钮绑定了事件
    const shpCloseModal = document.getElementById('shp-close-modal');
    if (shpCloseModal) {
        console.log('找到SHP结果模态框关闭按钮');
        shpCloseModal.addEventListener('click', function() {
            console.log('点击了SHP结果模态框关闭按钮');
            document.getElementById('shp-result-modal').style.display = 'none';
        });
    } else {
        console.error('未找到SHP结果模态框关闭按钮');
    }
}

// 显示输入模态框
function showInputModal() {
    console.log('显示输入模态框');
    document.getElementById('inputModal').style.display = 'block';
}

// 隐藏所有模态框
function hideAllModals() {
    console.log('隐藏所有模态框');
    const modals = [
        'inputModal', 'processingModal', 'resultModal', 'routeListModal', 
        'flightTaskModal', 'mediaPreviewModal', 'routePreviewModal', 
        'droneStatusModal', 'ai-result-modal', 'shp-result-modal', 'shp-upload-modal'
    ];
    
    modals.forEach(id => {
        const modal = document.getElementById(id);
        if (modal) {
            modal.style.display = 'none';
        }
    });
}

// 显示处理中模态框
function showProcessingModal() {
    console.log('显示处理中模态框');
    document.getElementById('processingModal').style.display = 'block';
}

// 隐藏处理中模态框
function hideProcessingModal() {
    console.log('隐藏处理中模态框');
    document.getElementById('processingModal').style.display = 'none';
}

// 显示结果模态框
function showResultModal(content) {
    console.log('显示结果模态框:', content);
    const resultContent = document.getElementById('resultContent');
    resultContent.innerHTML = content;
    document.getElementById('resultModal').style.display = 'block';
}

// 显示消息
function showMessage(message) {
    console.log('显示消息:', message);
    // 创建一个临时消息元素
    const messageElement = document.createElement('div');
    messageElement.textContent = message;
    messageElement.style.position = 'fixed';
    messageElement.style.bottom = '20px';
    messageElement.style.left = '50%';
    messageElement.style.transform = 'translateX(-50%)';
    messageElement.style.backgroundColor = 'rgba(0, 0, 0, 0.7)';
    messageElement.style.color = 'white';
    messageElement.style.padding = '10px 20px';
    messageElement.style.borderRadius = '4px';
    messageElement.style.zIndex = '9999';
    
    // 添加到页面
    document.body.appendChild(messageElement);
    
    // 3秒后移除
    setTimeout(function() {
        document.body.removeChild(messageElement);
    }, 3000);
}

// 上传航线
async function uploadRoute() {
    console.log('执行上传航线');
    
    const startPoint = document.getElementById('startPoint').value;
    const endPoint = document.getElementById('endPoint').value;
    const routeName = document.getElementById('routeName').value || '无人机航线';
    
    if (!startPoint || !endPoint) {
        showMessage('请输入起始和终止航点的经纬度信息');
        return;
    }
    
    setActionButtonsDisabled(true);
    try {
        // 隐藏输入模态框
        document.getElementById('inputModal').style.display = 'none';
        
        // 显示处理中模态框
        showProcessingModal();
        
        console.log('发送上传航线请求:', {
            startPoint: parseCoordinate(startPoint),
            endPoint: parseCoordinate(endPoint),
            routeName: routeName
        });
        
        // 发送请求到后端
        const response = await fetch(`${apiConfig.baseUrl}/generate_route`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                startPoint: parseCoordinate(startPoint),
                endPoint: parseCoordinate(endPoint),
                routeName: routeName
            })
        });
        
        const data = await response.json();
        console.log('上传航线响应:', data);
        
        hideProcessingModal();
        
        if (data.status === 'success') {
            showResultModal(`
                <p>航线文件生成成功！</p>
                <p>航线名称: ${data.route.name}</p>
                <p><button id="downloadKmzBtn" class="confirm-btn">下载KMZ文件</button></p>
            `);
            
            // 添加下载按钮事件
            document.getElementById('downloadKmzBtn').addEventListener('click', function() {
                window.open(data.route.file_url, '_blank');
            });
        } else {
            showResultModal(`<p>生成失败: ${data.message || '未知错误'}</p>`);
        }
    } catch (error) {
        console.error('上传航线请求异常:', error);
        hideProcessingModal();
        showResultModal(`<p>请求失败: ${error.message || '网络连接错误'}</p>`);
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 加载航线列表
async function loadRouteList() {
    console.log('加载航线列表');
    
    setActionButtonsDisabled(true);
    try {
        showProcessingModal();
        
        const response = await fetch(`${apiConfig.baseUrl}/route/list?projectUuid=default_project&userToken=default_token`);
        const data = await response.json();
        
        console.log('获取航线列表响应:', data);
        
        hideProcessingModal();
        
        // 添加更详细的日志
        console.log('响应状态码:', data.code);
        console.log('响应消息:', data.message);
        console.log('响应数据结构:', data.data ? '存在' : '不存在');
        
        // 更灵活的数据处理逻辑
        if (data && data.data && data.data.list && Array.isArray(data.data.list)) {
            console.log('找到有效的航线列表数据');
            renderRouteList(data.data.list);
            document.getElementById('routeListModal').style.display = 'block';
        } else if (data && data.list && Array.isArray(data.list)) {
            // 兼容可能的不同数据结构
            console.log('找到替代的航线列表数据结构');
            renderRouteList(data.list);
            document.getElementById('routeListModal').style.display = 'block';
        } else {
            console.error('无法找到有效的航线列表数据');
            let errorMessage = '获取航线列表失败';
            if (data && data.message) {
                errorMessage += ': ' + data.message;
            }
            showResultModal(`<p>${errorMessage}</p><p>请检查后端返回的数据格式</p>`);
        }
    } catch (error) {
        console.error('获取航线列表异常:', error);
        hideProcessingModal();
        showResultModal(`<p>请求失败: ${error.message || '网络连接错误'}</p><p>请确保后端服务正常运行</p>`);
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 渲染航线列表
function renderRouteList(routes) {
    console.log('渲染航线列表:', routes);
    
    const tableBody = document.getElementById('routeTableBody');
    tableBody.innerHTML = ''; // 清空现有内容
    
    routes.forEach(route => {
        const row = document.createElement('tr');
        
        // 航线名称
        const nameCell = document.createElement('td');
        nameCell.textContent = route.name || '未命名';
        row.appendChild(nameCell);
        
        // ID
        const idCell = document.createElement('td');
        idCell.textContent = route.id;
        row.appendChild(idCell);
        
        // 操作按钮
        const actionCell = document.createElement('td');
        
        // 执行航线按钮
        const executeBtn = document.createElement('button');
        executeBtn.className = 'execute-btn';
        executeBtn.textContent = '执行此航线';
        executeBtn.onclick = function() {
            executeRoute(route.id);
        };
        actionCell.appendChild(executeBtn);
        
        // 添加空格
        actionCell.appendChild(document.createTextNode(' '));
        
        // 预览航线按钮
        const previewBtn = document.createElement('button');
        previewBtn.className = 'preview-btn';
        previewBtn.textContent = '预览航线';
        previewBtn.onclick = function() {
            previewRoute(route.id);
        };
        actionCell.appendChild(previewBtn);
        
        // 添加空格
        actionCell.appendChild(document.createTextNode(' '));
        
        // 下载航线信息按钮
        const downloadBtn = document.createElement('button');
        downloadBtn.className = 'download-info-btn';
        downloadBtn.textContent = '下载航线信息';
        downloadBtn.style.backgroundColor = '#FF9800';
        downloadBtn.onclick = function() {
            if (typeof window.downloadRouteInfo === 'function') {
                window.downloadRouteInfo(route.id, route.name || '未命名航线');
            } else {
                console.error('downloadRouteInfo function not found');
                alert('下载功能未加载，请刷新页面重试');
            }
        };
        actionCell.appendChild(downloadBtn);
        
        row.appendChild(actionCell);
        
        tableBody.appendChild(row);
    });
}

// 执行航线
async function executeRoute(routeId, isTestMode = false) {
    console.log('执行航线:', routeId, isTestMode ? '(测试模式)' : '');
    
    // 注释掉清除航线预览的代码，这样可以同时显示航线和无人机位置
    // if (typeof window.clearRoutePreview === 'function') {
    //     console.log('清除航线预览状态');
    //     window.clearRoutePreview();
    // } else {
    //     console.warn('clearRoutePreview函数不可用，可能导致预览与执行状态冲突');
    // }
    console.log('保留航线预览，以便同时显示航线和无人机位置');
    
    // 如果是测试模式，到此结束，不发送请求
    if (isTestMode) {
        console.log('测试模式 - 跳过API请求');
        return;
    }
    
    setActionButtonsDisabled(true);
    try {
        document.getElementById('routeListModal').style.display = 'none';
        showProcessingModal();
        
        const response = await fetch(`${apiConfig.baseUrl}/route/execute`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                routeId: routeId
            })
        });
        
        const data = await response.json();
        console.log('执行航线响应:', data);
        
        hideProcessingModal();
        
        if (data && data.code === 0) {
            showResultModal(`
                <p>航线执行指令已发送</p>
                <p>航线ID: ${routeId}</p>
                <p>任务ID: ${data.data?.task_uuid || '未知'}</p>
            `);
            
            // 保存当前执行的航线ID
            appState.currentRouteId = routeId;

            // 连接WebSocket以接收实时位置数据
            const wsUrl = data.data?.websocket_url || apiConfig.wsUrl;
            connectToLocationWebSocket(wsUrl);
        } else {
            showResultModal(`<p>执行航线失败: ${data.message || '未知错误'}</p>`);
        }
    } catch (error) {
        console.error('执行航线请求异常:', error);
        hideProcessingModal();
        showResultModal(`<p>请求失败: ${error.message || '网络连接错误'}</p>`);
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 手动断开WebSocket并停止重连
function disconnectWebSocket() {
    if (appState.webSocket) {
        console.log('手动断开WebSocket连接，并禁用自动重连');
        // 清除onclose事件处理器，防止在手动关闭时触发重连逻辑
        appState.webSocket.onclose = null;
        appState.webSocket.close();
        appState.webSocket = null;
        stopHeartbeat();
    }
    // 重置重连计数器
    appState.wsReconnectAttempts = 0;
}

// 处理WebSocket重连逻辑
function handleWsReconnect(url) {
    if (appState.wsReconnectAttempts < appState.maxWsReconnectAttempts) {
        appState.wsReconnectAttempts++;
        // 使用指数退避策略计算下一次重连的延迟时间
        const delay = Math.pow(2, appState.wsReconnectAttempts - 1) * appState.wsReconnectInterval;
        console.log(`WebSocket将在 ${delay / 1000} 秒后进行第 ${appState.wsReconnectAttempts} 次重连...`);
        
        setTimeout(() => {
            // 确保在尝试重连之前没有现有的或正在连接的实例
            if (!appState.webSocket || appState.webSocket.readyState === WebSocket.CLOSED) {
                 console.log('正在尝试重连...');
                 connectToLocationWebSocket(url);
            }
        }, delay);
    } else {
        console.error(`WebSocket重连失败，已达到最大尝试次数 (${appState.maxWsReconnectAttempts})`);
        showMessage('无法重新建立位置追踪连接，请检查网络或刷新页面。');
        // 重置计数器，以便用户可以手动触发新的连接尝试
        appState.wsReconnectAttempts = 0;
    }
}

// 连接到WebSocket以获取位置更新
function connectToLocationWebSocket(url) {
    // 如果URL为空，使用默认URL
    if (!url) {
        console.log('未提供WebSocket URL，使用默认WebSocket URL');
        url = apiConfig.wsUrl;
    }
    
    // 如果已有连接，先断开
    disconnectWebSocket();
    
    console.log('连接到位置WebSocket:', url);
    
    try {
        // 创建新的WebSocket连接
        appState.webSocket = new WebSocket(url);
        
        // 连接打开时的处理
        appState.webSocket.onopen = function() {
            console.log('位置WebSocket连接已建立');
            showMessage('实时位置追踪已开始');
            appState.wsReconnectAttempts = 0; // 连接成功后，重置重连尝试次数
            
            // 发送开始轮询命令
            try {
                appState.webSocket.send(JSON.stringify({
                    action: 'start_polling'
                }));
                console.log('已发送开始轮询命令');
            } catch (error) {
                console.error('发送开始轮询命令失败:', error);
            }
            
            // 添加定时发送心跳包，确保连接不会因为闲置而自动关闭
            startHeartbeat();
        };
        
        // 接收消息时的处理
        appState.webSocket.onmessage = function(event) {
            try {
                const message = JSON.parse(event.data);
                console.log('收到WebSocket消息:', message);
                
                if (message.type === 'location_update' && message.data) {
                    updateDroneLocation(message.data);
                } else if (message.type === 'heartbeat') {
                    console.log('收到心跳消息:', message);
                    // 可以在这里处理服务器的心跳响应
                }
            } catch (error) {
                console.error('解析WebSocket消息失败:', error);
            }
        };
        
        // 连接关闭时的处理
        appState.webSocket.onclose = function(event) {
            console.log('位置WebSocket连接已关闭:', event.code, event.reason);
            showMessage('实时位置追踪已断开，正在尝试重新连接...');
            stopHeartbeat();
            // 触发重连逻辑
            handleWsReconnect(url);
        };
        
        // 发生错误时的处理
        appState.webSocket.onerror = function(error) {
            console.error('位置WebSocket错误:', error);
            showMessage('位置追踪连接错误，请检查网络');
            // onerror之后通常会触发onclose，所以重连逻辑会在onclose中处理
        };
        
        // 当页面关闭时，确保WebSocket连接也关闭
        window.addEventListener('beforeunload', function() {
            disconnectWebSocket();
        });
    } catch (error) {
        console.error('创建WebSocket连接失败:', error);
        showMessage('无法建立位置追踪连接');
    }
}

// 心跳计时器
const HEARTBEAT_INTERVAL = 30000; // 30秒发送一次心跳

// 开始发送心跳包
function startHeartbeat() {
    stopHeartbeat(); // 先清除可能存在的计时器
    
    appState.heartbeatTimer = setInterval(function() {
        if (appState.webSocket && appState.webSocket.readyState === WebSocket.OPEN) {
            console.log('发送心跳包...');
            appState.webSocket.send(JSON.stringify({ action: 'heartbeat' }));
        }
    }, HEARTBEAT_INTERVAL);
}

// 停止发送心跳包
function stopHeartbeat() {
    if (appState.heartbeatTimer !== null) {
        clearInterval(appState.heartbeatTimer);
        appState.heartbeatTimer = null;
    }
}

// 更新无人机位置
function updateDroneLocation(locationData) {
    if (!locationData || !locationData.latitude || !locationData.longitude) {
        console.error('位置数据无效:', locationData);
        return;
    }
    
    console.log('更新无人机位置:', locationData.latitude, locationData.longitude);
    
    // 确保地图对象存在
    if (!window.map) {
        console.error('地图对象未初始化');
        return;
    }
    
    try {
        // 创建位置点
        const position = new T.LngLat(locationData.longitude, locationData.latitude);
        
        // 如果标记不存在，创建新标记
        if (!appState.droneMarker) {
            // 使用项目中已有的无人机图标
            const droneIconPath = './static/images/dji_flight.png';

            // 创建无人机图标
            const icon = new T.Icon({
                iconUrl: droneIconPath,
                iconSize: new T.Point(48, 48),      // 调整图标大小
                iconAnchor: new T.Point(24, 24)     // 图标锚点位置
            });
            
            // 创建标记并添加到地图
            appState.droneMarker = new T.Marker(position, { icon: icon });
            window.map.addOverLay(appState.droneMarker);
            
            // 确保无人机图标在最上层显示
            if (appState.droneMarker._div) {
                appState.droneMarker._div.style.zIndex = "9999";
            }
            
            // 添加点击事件
            appState.droneMarker.addEventListener("click", function() {
                const infoWindow = new T.InfoWindow(`
                    <div style="padding:5px">
                        <h4>无人机状态</h4>
                        <p>经度: ${locationData.longitude.toFixed(6)}</p>
                        <p>纬度: ${locationData.latitude.toFixed(6)}</p>
                        <p>高度: ${locationData.height || '未知'} 米</p>
                        <p>时间: ${new Date(locationData.timestamp || Date.now()).toLocaleString()}</p>
                    </div>
                `);
                appState.droneMarker.openInfoWindow(infoWindow);
            });
            
            // 将地图中心移动到无人机位置
            window.map.centerAndZoom(position, 18);
        } else {
            // 尝试使用多种可能的更新位置的方法名
            try {
                // 首先尝试setLngLat方法
                if (typeof appState.droneMarker.setLngLat === 'function') {
                    appState.droneMarker.setLngLat(position);
                } 
                // 如果失败，尝试setPosition方法
                else if (typeof appState.droneMarker.setPosition === 'function') {
                    appState.droneMarker.setPosition(position);
                }
                // 如果都不行，则移除旧标记并创建新的
                else {
                    window.map.removeOverLay(appState.droneMarker);
                    const icon = appState.droneMarker.getIcon();
                    appState.droneMarker = new T.Marker(position, { icon: icon });
                    window.map.addOverLay(appState.droneMarker);
                }
            } catch (e) {
                console.error('更新标记位置失败，重新创建标记', e);
                try {
                    window.map.removeOverLay(appState.droneMarker);
                    
                    // 使用项目中已有的无人机图标
                    const droneIconPath = './static/images/dji_flight.png';
                    const icon = new T.Icon({
                        iconUrl: droneIconPath,
                        iconSize: new T.Point(48, 48),      // 调整图标大小
                        iconAnchor: new T.Point(24, 24)     // 图标锚点位置
                    });
                    appState.droneMarker = new T.Marker(position, { icon: icon });
                    window.map.addOverLay(appState.droneMarker);
                    
                    // 确保无人机图标在最上层显示
                    if (appState.droneMarker._div) {
                        appState.droneMarker._div.style.zIndex = "9999";
                    }
                } catch (err) {
                    console.error('重新创建标记也失败', err);
                }
            }
        }
    } catch (error) {
        console.error('更新无人机位置失败:', error);
    }
}

// 加载飞行任务列表
async function loadFlightTaskList() {
    console.log('加载飞行任务列表');
    
    setActionButtonsDisabled(true);
    try {
        showProcessingModal();
        
        const response = await fetch(`${apiConfig.baseUrl}/route/flight_task_list`);
        const data = await response.json();
        
        console.log('获取飞行任务列表响应:', data);
        
        hideProcessingModal();
        
        if (data && data.code === 0 && data.data && data.data.list) {
            renderFlightTaskList(data.data.list);
            document.getElementById('flightTaskModal').style.display = 'block';
        } else {
            showResultModal(`<p>获取飞行任务列表失败: ${data.message || '未知错误'}</p>`);
        }
    } catch (error) {
        console.error('获取飞行任务列表异常:', error);
        hideProcessingModal();
        showResultModal(`<p>请求失败: ${error.message || '网络连接错误'}</p>`);
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 渲染飞行任务列表
function renderFlightTaskList(tasks) {
    console.log('渲染飞行任务列表:', tasks);
    
    const tableBody = document.getElementById('flightTaskTableBody');
    tableBody.innerHTML = ''; // 清空现有内容
    
    if (!tasks || tasks.length === 0) {
        const row = document.createElement('tr');
        const emptyCell = document.createElement('td');
        emptyCell.textContent = '暂时未执行过飞行任务';
        emptyCell.colSpan = 3;
        emptyCell.style.textAlign = 'center';
        row.appendChild(emptyCell);
        tableBody.appendChild(row);
        return;
    }
    
    tasks.forEach(task => {
        const row = document.createElement('tr');
        
        // 航线名称
        const nameCell = document.createElement('td');
        nameCell.textContent = task.name || '未命名';
        row.appendChild(nameCell);
        
        // 任务ID
        const taskIdCell = document.createElement('td');
        taskIdCell.textContent = task.task_uuid;
        row.appendChild(taskIdCell);
        
        // 操作按钮
        const actionCell = document.createElement('td');
        const getMediaBtn = document.createElement('button');
        getMediaBtn.className = 'execute-btn';
        getMediaBtn.textContent = '获取媒体资源';
        getMediaBtn.onclick = function() {
            getTaskMedia(task.task_uuid, task.wayline_uuid);
        };
        actionCell.appendChild(getMediaBtn);
        row.appendChild(actionCell);
        
        tableBody.appendChild(row);
    });
}

// 获取任务媒体资源
async function getTaskMedia(taskUuid, waylineUuid) {
    console.log('获取任务媒体资源:', taskUuid, '航线UUID:', waylineUuid);
    
    setActionButtonsDisabled(true);
    try {
        document.getElementById('flightTaskModal').style.display = 'none';
        showProcessingModal();
        
        const response = await fetch(`${apiConfig.baseUrl}/route/get_media_resource?wayline_uuid=${waylineUuid}&task_uuid=${taskUuid}`);
        const data = await response.json();
        
        console.log('获取媒体资源响应:', data);
        
        hideProcessingModal();
        
        if (data && data.code === 0) {
            renderMediaPreview(data.data?.media_list || []);
            document.getElementById('mediaPreviewModal').style.display = 'block';
        } else {
            showResultModal(`<p>获取媒体资源失败: ${data.message || '未知错误'}</p>`);
        }
    } catch (error) {
        console.error('获取媒体资源异常:', error);
        hideProcessingModal();
        showResultModal(`<p>请求失败: ${error.message || '网络连接错误'}</p>`);
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 渲染媒体预览
function renderMediaPreview(mediaList) {
    console.log('渲染媒体预览:', mediaList);
    
    const previewContent = document.getElementById('mediaPreviewContent');
    previewContent.innerHTML = '';
    
    if (!mediaList || mediaList.length === 0) {
        previewContent.innerHTML = '<p>该任务没有可用的媒体资源</p>';
        return;
    }
    
    mediaList.forEach(media => {
        // 创建媒体项容器
        const mediaItem = document.createElement('div');
        mediaItem.className = 'media-item';
        
        // 创建预览图容器
        const imgContainer = document.createElement('div');
        imgContainer.style.width = '100%';
        imgContainer.style.height = '150px';
        imgContainer.style.border = '1px solid #ddd';
        imgContainer.style.borderRadius = '4px';
        imgContainer.style.overflow = 'hidden';
        imgContainer.style.position = 'relative';
        imgContainer.style.backgroundColor = '#f5f5f5';
        imgContainer.style.display = 'flex';
        imgContainer.style.alignItems = 'center';
        imgContainer.style.justifyContent = 'center';
        
        // 检查是否有文件URL
        if (media.file_url) {
            // 创建图片元素
            const img = document.createElement('img');
            img.className = 'media-preview';
            img.alt = media.file_name || '媒体文件';
            img.style.maxWidth = '100%';
            img.style.maxHeight = '100%';
            img.style.objectFit = 'contain';
            
            // 添加加载错误处理
            img.onerror = function() {
                console.error('图片加载失败:', media.file_url);
                this.style.display = 'none';
                
                // 显示错误信息
                const errorText = document.createElement('div');
                errorText.textContent = '图片加载失败';
                errorText.style.color = '#ff4444';
                errorText.style.fontSize = '12px';
                imgContainer.appendChild(errorText);
            };
            
            // 设置图片源
            img.src = media.file_url;
            imgContainer.appendChild(img);
            
            // 添加点击放大功能
            imgContainer.style.cursor = 'pointer';
            imgContainer.onclick = function() {
                showFullscreenPreview(media.file_url, media.file_name);
            };
        } else {
            // 如果没有URL，显示占位符
            const placeholderText = document.createElement('div');
            placeholderText.textContent = media.file_name || '未知文件';
            placeholderText.style.color = '#999';
            placeholderText.style.fontSize = '12px';
            placeholderText.style.padding = '10px';
            placeholderText.style.textAlign = 'center';
            imgContainer.appendChild(placeholderText);
        }
        
        // 文件名显示
        const nameDiv = document.createElement('div');
        nameDiv.className = 'media-name';
        nameDiv.textContent = media.file_name || '未命名文件';
        
        // 修改为"查看原图"按钮
        const viewOriginalBtn = document.createElement('button');
        viewOriginalBtn.className = 'view-original-btn';
        viewOriginalBtn.textContent = '查看原图';
        viewOriginalBtn.style.marginTop = '5px';
        viewOriginalBtn.style.padding = '3px 10px';
        viewOriginalBtn.style.backgroundColor = '#4CAF50';
        viewOriginalBtn.style.color = 'white';
        viewOriginalBtn.style.border = 'none';
        viewOriginalBtn.style.borderRadius = '3px';
        viewOriginalBtn.style.cursor = 'pointer';
        viewOriginalBtn.style.width = '100%';
        
        // 修改为新窗口打开图片
        if (media.file_url) {
            viewOriginalBtn.onclick = function(e) {
                e.stopPropagation(); // 防止触发父元素的点击事件
                window.open(media.file_url, '_blank');
            };
        } else {
            viewOriginalBtn.disabled = true;
            viewOriginalBtn.style.backgroundColor = '#cccccc';
            viewOriginalBtn.style.cursor = 'not-allowed';
            viewOriginalBtn.title = '无法查看原图：未提供文件URL';
        }
        
        mediaItem.appendChild(imgContainer);
        mediaItem.appendChild(nameDiv);
        mediaItem.appendChild(viewOriginalBtn);
        previewContent.appendChild(mediaItem);
    });
}

// 修改全屏预览中的下载按钮为"在新窗口打开"按钮
function showFullscreenPreview(url, title) {
    console.log('全屏预览:', url, title);
    
    // 创建全屏预览容器
    const fullscreenContainer = document.createElement('div');
    fullscreenContainer.style.position = 'fixed';
    fullscreenContainer.style.top = '0';
    fullscreenContainer.style.left = '0';
    fullscreenContainer.style.width = '100%';
    fullscreenContainer.style.height = '100%';
    fullscreenContainer.style.backgroundColor = 'rgba(0, 0, 0, 0.9)';
    fullscreenContainer.style.zIndex = '10000';
    fullscreenContainer.style.display = 'flex';
    fullscreenContainer.style.flexDirection = 'column';
    fullscreenContainer.style.alignItems = 'center';
    fullscreenContainer.style.justifyContent = 'center';
    
    // 创建关闭按钮
    const closeBtn = document.createElement('div');
    closeBtn.textContent = '×';
    closeBtn.style.position = 'absolute';
    closeBtn.style.top = '20px';
    closeBtn.style.right = '20px';
    closeBtn.style.color = 'white';
    closeBtn.style.fontSize = '30px';
    closeBtn.style.cursor = 'pointer';
    closeBtn.onclick = function() {
        document.body.removeChild(fullscreenContainer);
    };
    
    // 创建标题
    const titleDiv = document.createElement('div');
    titleDiv.textContent = title || '媒体预览';
    titleDiv.style.color = 'white';
    titleDiv.style.marginBottom = '20px';
    
    // 创建图片
    const img = document.createElement('img');
    img.src = url;
    img.style.maxWidth = '80%';
    img.style.maxHeight = '70%';
    img.style.objectFit = 'contain';
    
    // 修改为"在新窗口打开"按钮
    const openInNewTabBtn = document.createElement('button');
    openInNewTabBtn.textContent = '在新窗口打开';
    openInNewTabBtn.style.marginTop = '20px';
    openInNewTabBtn.style.padding = '10px 20px';
    openInNewTabBtn.style.backgroundColor = '#4CAF50';
    openInNewTabBtn.style.color = 'white';
    openInNewTabBtn.style.border = 'none';
    openInNewTabBtn.style.borderRadius = '4px';
    openInNewTabBtn.style.cursor = 'pointer';
    openInNewTabBtn.onclick = function() {
        window.open(url, '_blank');
    };
    
    fullscreenContainer.appendChild(closeBtn);
    fullscreenContainer.appendChild(titleDiv);
    fullscreenContainer.appendChild(img);
    fullscreenContainer.appendChild(openInNewTabBtn);
    document.body.appendChild(fullscreenContainer);
}

// 解析经纬度字符串为对象
function parseCoordinate(coordinateStr) {
    if (!coordinateStr) return null;
    
    const parts = coordinateStr.split(',');
    if (parts.length !== 2) {
        throw new Error('经纬度格式不正确，应为"经度,纬度"');
    }
    
    return {
        longitude: parseFloat(parts[0]),
        latitude: parseFloat(parts[1])
    };
}

// 获取无人机状态
async function fetchDroneStatus() {
    console.log('获取无人机状态');
    
    setActionButtonsDisabled(true);
    try {
        // 显示加载中
        document.getElementById('droneStatusModal').style.display = 'block';
        document.getElementById('droneStatusLoader').style.display = 'block';
        document.getElementById('droneStatusData').style.display = 'none';
        
        // 发送请求
        const response = await fetch(`${apiConfig.baseUrl}/device/status`, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        const data = await response.json();
        console.log('获取无人机状态响应:', data);
        
        // 隐藏加载中
        document.getElementById('droneStatusLoader').style.display = 'none';
        document.getElementById('droneStatusData').style.display = 'block';
        
        // 显示结果
        if (data && data.code === 0 && data.data) {
            renderDroneStatus(data.data);
        } else {
            document.getElementById('droneStatusData').innerHTML = `
                <div class="error-message">
                    <p>获取无人机状态失败: ${data.message || '未知错误'}</p>
                </div>
            `;
        }
    } catch (error) {
        console.error('获取无人机状态异常:', error);
        document.getElementById('droneStatusLoader').style.display = 'none';
        document.getElementById('droneStatusData').style.display = 'block';
        document.getElementById('droneStatusData').innerHTML = `
            <div class="error-message">
                <p>请求失败: ${error.message || '网络连接错误'}</p>
            </div>
        `;
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 渲染无人机状态
function renderDroneStatus(statusData) {
    console.log('渲染无人机状态:', statusData);
    
    const droneStatusElement = document.getElementById('droneStatusData');
    
    // 检查数据结构
    if (!statusData || !statusData.device_state) {
        droneStatusElement.innerHTML = '<p>无效的状态数据</p>';
        return;
    }
    
    // 获取设备基本信息
    const deviceSn = statusData.device_sn || '未知';
    const deviceModel = statusData.device_model ? statusData.device_model.name || '未知' : '未知';
    const deviceState = statusData.device_state;
    
    // 构建状态HTML
    let html = `
        <div class="drone-status-container">
            <div class="status-section">
                <h4>设备基本信息</h4>
                <table class="status-table">
                    <tr>
                        <td>设备序列号:</td>
                        <td>${deviceSn}</td>
                    </tr>
                    <tr>
                        <td>设备型号:</td>
                        <td>${deviceModel}</td>
                    </tr>
                    <tr>
                        <td>固件版本:</td>
                        <td>${deviceState.firmware_version || '未知'}</td>
                    </tr>
                </table>
            </div>
            
            <div class="status-section">
                <h4>电池信息</h4>
                <table class="status-table">
                    <tr>
                        <td>电池电量:</td>
                        <td>${deviceState.battery ? deviceState.battery.capacity_percent + '%' : '未知'}</td>
                    </tr>
                </table>
            </div>
            
            <div class="status-section">
                <h4>位置信息</h4>
                <table class="status-table">
                    <tr>
                        <td>当前高度:</td>
                        <td>${deviceState.height ? deviceState.height.toFixed(2) + ' 米' : '未知'}</td>
                    </tr>
                    <tr>
                        <td>经度:</td>
                        <td>${deviceState.longitude || '未知'}</td>
                    </tr>
                    <tr>
                        <td>纬度:</td>
                        <td>${deviceState.latitude || '未知'}</td>
                    </tr>
                    <tr>
                        <td>水平速度:</td>
                        <td>${deviceState.horizontal_speed ? deviceState.horizontal_speed.toFixed(2) + ' m/s' : '未知'}</td>
                    </tr>
                    <tr>
                        <td>垂直速度:</td>
                        <td>${deviceState.vertical_speed ? deviceState.vertical_speed.toFixed(2) + ' m/s' : '未知'}</td>
                    </tr>
                </table>
            </div>
            
            <div class="status-section">
                <h4>姿态信息</h4>
                <table class="status-table">
                    <tr>
                        <td>航向角:</td>
                        <td>${deviceState.attitude_head ? deviceState.attitude_head.toFixed(1) + '°' : '未知'}</td>
                    </tr>
                    <tr>
                        <td>俯仰角:</td>
                        <td>${deviceState.attitude_pitch ? deviceState.attitude_pitch.toFixed(1) + '°' : '未知'}</td>
                    </tr>
                    <tr>
                        <td>横滚角:</td>
                        <td>${deviceState.attitude_roll ? deviceState.attitude_roll.toFixed(1) + '°' : '未知'}</td>
                    </tr>
                </table>
            </div>
            
            <div class="status-section">
                <h4>避障状态</h4>
                <table class="status-table">
                    <tr>
                        <td>水平避障:</td>
                        <td>${deviceState.obstacle_avoidance?.horizon || '未知'}</td>
                    </tr>
                    <tr>
                        <td>向上避障:</td>
                        <td>${deviceState.obstacle_avoidance?.upside || '未知'}</td>
                    </tr>
                    <tr>
                        <td>向下避障:</td>
                        <td>${deviceState.obstacle_avoidance?.downside || '未知'}</td>
                    </tr>
                </table>
            </div>
            
            <div class="status-section">
                <h4>飞行统计</h4>
                <table class="status-table">
                    <tr>
                        <td>累计飞行时间:</td>
                        <td>${deviceState.total_flight_time ? (deviceState.total_flight_time / 60).toFixed(2) + ' 分钟' : '未知'}</td>
                    </tr>
                    <tr>
                        <td>累计飞行距离:</td>
                        <td>${deviceState.total_flight_distance ? (deviceState.total_flight_distance / 1000).toFixed(2) + ' 公里' : '未知'}</td>
                    </tr>
                    <tr>
                        <td>累计飞行架次:</td>
                        <td>${deviceState.total_flight_sorties || '未知'}</td>
                    </tr>
                </table>
            </div>
        </div>
        
        <style>
            .drone-status-container {
                display: grid;
                grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
                gap: 20px;
                padding: 10px;
            }
            
            .status-section {
                background-color: #f5f5f5;
                border-radius: 8px;
                padding: 15px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            
            .status-section h4 {
                margin-top: 0;
                border-bottom: 1px solid #ddd;
                padding-bottom: 10px;
                color: #333;
            }
            
            .status-table {
                width: 100%;
                border-collapse: collapse;
            }
            
            .status-table td {
                padding: 8px 0;
                border-bottom: 1px solid #eee;
            }
            
            .status-table tr:last-child td {
                border-bottom: none;
            }
            
            .status-table td:first-child {
                font-weight: 500;
                color: #666;
            }
            
            .error-message {
                color: #d32f2f;
                text-align: center;
                padding: 20px;
            }
        </style>
    `;
    
    droneStatusElement.innerHTML = html;
}

// 获取航线列表
async function getRouteList() {
    try {
        const response = await fetch(`${apiConfig.baseUrl}/route/list`);
        const data = await response.json();
        
        if (data.success) {
            // 清空航线列表
            const routeListBody = document.getElementById('routeListBody');
            routeListBody.innerHTML = '';
            
            // 添加航线到列表
            data.routes.forEach(route => {
                const row = document.createElement('tr');
                
                // 存储route_uuid到行元素的data属性中
                if (route.route_uuid) {
                    row.setAttribute('data-route-uuid', route.route_uuid);
                }
                
                // 添加航线信息
                row.innerHTML = `
                    <td>${route.name || '未命名航线'}</td>
                    <td>${route.grid_id || 'N/A'}</td>
                    <td>${route.date || 'N/A'}</td>
                    <td>
                        <button class="btn btn-primary btn-sm preview-btn">预览航线</button>
                        <button class="btn btn-success btn-sm execute-btn">执行航线</button>
                        <button class="btn btn-warning btn-sm download-info-btn" style="background-color: #FF9800;">下载航线信息</button>
                    </td>
                `;
                
                routeListBody.appendChild(row);
                
                // 添加预览按钮点击事件
                const previewBtn = row.querySelector('.preview-btn');
                previewBtn.addEventListener('click', () => {
                    // 使用data属性中存储的route_uuid，如果没有则使用默认ID
                    const routeId = row.getAttribute('data-route-uuid') || route.id || route.name;
                    previewRoute(routeId);
                });
                
                // 添加执行按钮点击事件
                const executeBtn = row.querySelector('.execute-btn');
                executeBtn.addEventListener('click', () => {
                    // 不清除航线预览状态，直接执行航线，这样可以同时看到航线和无人机
                    console.log('保留航线预览并执行');
                    executeRoute(route.id || route.name);
                });
                
                // 添加下载按钮点击事件
                const downloadBtn = row.querySelector('.download-info-btn');
                downloadBtn.addEventListener('click', () => {
                    const routeId = row.getAttribute('data-route-uuid') || route.id || route.name;
                    if (typeof window.downloadRouteInfo === 'function') {
                        window.downloadRouteInfo(routeId, route.name || '未命名航线');
                    } else {
                        console.error('downloadRouteInfo function not found');
                        alert('下载功能未加载，请刷新页面重试');
                    }
                });
            });
            
            // 显示航线列表模态框
            document.getElementById('routeListModal').style.display = 'block';
        } else {
            showError('获取航线列表失败: ' + (data.error || '未知错误'));
        }
    } catch (error) {
        console.error('获取航线列表时出错:', error);
        showError('获取航线列表时出错: ' + error.message);
    }
}

// 预览航线
async function previewRoute(routeId) {
    console.log('预览航线开始, ID:', routeId);
    
    setActionButtonsDisabled(true);
    try {
        // 关闭航线列表模态框
        document.getElementById('routeListModal').style.display = 'none';
        
        showProcessingModal();
        
        // 清除现有航线，如果没有dida_map_patch.js补丁的保险措施
        if (typeof clearRoutePreview === 'function') {
            console.log('通过clearRoutePreview函数清除现有航线');
            clearRoutePreview();
        } else {
            console.log('补丁函数未找到，使用内置方法清除航线');
            // 清除之前的航线图层（如果存在）
            if (window.currentRouteMarkers) {
                window.currentRouteMarkers.forEach(marker => {
                    window.map.removeOverLay(marker);
                });
                window.currentRouteMarkers = [];
            }
            
            if (window.currentRouteLine) {
                window.map.removeOverLay(window.currentRouteLine);
                window.currentRouteLine = null;
            }
            
            if (window.currentRouteArrows) {
                window.currentRouteArrows.forEach(arrow => {
                    window.map.removeOverLay(arrow);
                });
                window.currentRouteArrows = [];
            }
        }
        
        console.log(`发送预览请求到 ${apiConfig.baseUrl}/route/preview?filename=${routeId}`);
        
        // 发送预览请求
        const response = await fetch(`${apiConfig.baseUrl}/route/preview?filename=${routeId}`);
        console.log('收到预览请求响应，状态码:', response.status);
        
        if (!response.ok) {
            throw new Error(`HTTP错误! 状态: ${response.status}`);
        }
        
        const data = await response.json();
        console.log('解析响应数据:', data);
        
        if (data.status === 'success' || data.success === true) {
            hideProcessingModal();
            
            // 检查waypoints或coordinates
            let waypoints = [];
            if (Array.isArray(data.waypoints) && data.waypoints.length > 0) {
                waypoints = data.waypoints;
                console.log(`使用waypoints数据，包含 ${waypoints.length} 个航点`);
            } else if (Array.isArray(data.coordinates) && data.coordinates.length > 0) {
                waypoints = data.coordinates;
                console.log(`使用coordinates数据，包含 ${waypoints.length} 个航点`);
            } else {
                console.error('响应数据中找不到有效的航点坐标');
                showMessage('预览航线失败: 找不到有效的航点坐标');
                return;
            }
            
            // 清除之前的航线图层（如果存在）- 二次确认清除
            if (window.currentRouteMarkers) {
                window.currentRouteMarkers.forEach(marker => {
                    window.map.removeOverLay(marker);
                });
                window.currentRouteMarkers = [];
            } else {
                window.currentRouteMarkers = [];
            }
            
            if (window.currentRouteLine) {
                window.map.removeOverLay(window.currentRouteLine);
                window.currentRouteLine = null;
            }
            
            if (window.currentRouteArrows) {
                window.currentRouteArrows.forEach(arrow => {
                    window.map.removeOverLay(arrow);
                });
                window.currentRouteArrows = [];
            } else {
                window.currentRouteArrows = [];
            }
            
            console.log(`成功获取到 ${waypoints.length} 个航点坐标`);
            
            // 计算地图边界和中心点
            let minLon = waypoints[0].longitude;
            let maxLon = waypoints[0].longitude;
            let minLat = waypoints[0].latitude;
            let maxLat = waypoints[0].latitude;
            
            waypoints.forEach(point => {
                minLon = Math.min(minLon, point.longitude);
                maxLon = Math.max(maxLon, point.longitude);
                minLat = Math.min(minLat, point.latitude);
                maxLat = Math.max(maxLat, point.latitude);
            });
            
            // 创建航线点和线
            const points = [];
            waypoints.forEach((point, index) => {
                const lngLat = new T.LngLat(point.longitude, point.latitude);
                points.push(lngLat);
                
                // 为每个航点添加标记，不再只显示部分航点
                const marker = new T.Marker(lngLat);
                window.map.addOverLay(marker);
                window.currentRouteMarkers.push(marker);
                
                // 添加航点序号标签
                const labelText = `${index + 1}`;
                const label = new T.Label({
                    text: labelText,
                    position: lngLat,
                    offset: new T.Point(-10, -10), // 标签位置偏移
                    style: {
                        color: "#fff",
                        backgroundColor: "#1E90FF", // 深蓝色背景
                        border: "none",
                        fontSize: "12px",
                        fontWeight: "bold",
                        padding: "2px 6px",
                        borderRadius: "10px",
                        boxShadow: "0 0 5px rgba(0,0,0,0.3)"
                    }
                });
                window.map.addOverLay(label);
                window.currentRouteMarkers.push(label); // 将标签也添加到标记数组，方便清除
                
                // 添加航点信息窗口
                marker.addEventListener("click", function() {
                    const infoWindow = new T.InfoWindow(`
                        <div style="padding:5px">
                            <p>航点 #${index + 1}</p>
                            <p>经度: ${point.longitude.toFixed(6)}</p>
                            <p>纬度: ${point.latitude.toFixed(6)}</p>
                        </div>
                    `);
                    marker.openInfoWindow(infoWindow);
                });
            });
            
            // 创建并添加航线，使用蓝色
            const polyline = new T.Polyline(points, {
                color: "blue", // 改为蓝色
                weight: 4,
                opacity: 0.8
            });
            window.map.addOverLay(polyline);
            window.currentRouteLine = polyline;
            
            // 创建航向箭头（每隔一定距离添加一个箭头）
            for (let i = 0; i < waypoints.length - 1; i += 20) {
                const start = waypoints[i];
                const end = waypoints[i+1];
                if (start && end) {
                    // 计算两点之间的中点
                    const midLng = (start.longitude + end.longitude) / 2;
                    const midLat = (start.latitude + end.latitude) / 2;
                    
                    // 计算航向角度
                    const angle = Math.atan2(end.latitude - start.latitude, end.longitude - start.longitude) * 180 / Math.PI;
                    
                    // 创建箭头标记
                    const arrowIcon = new T.Icon({
                        iconUrl: './static/images/arrow.svg', // 确保使用完整路径
                        iconSize: new T.Point(16, 16),
                        iconAnchor: new T.Point(8, 8)
                    });
                    
                    const arrowMarker = new T.Marker(new T.LngLat(midLng, midLat), {
                        icon: arrowIcon
                    });
                    
                    // 旋转箭头
                    if (arrowMarker.getElement) {
                        setTimeout(() => {
                            const element = arrowMarker.getElement();
                            if (element) {
                                element.style.transform = `rotate(${angle}deg)`;
                            }
                        }, 100);
                    }
                    
                    window.map.addOverLay(arrowMarker);
                    window.currentRouteArrows.push(arrowMarker);
                }
            }
            
            // 添加调试日志，检查边界值是否正确
            console.log('航线边界值:', {
                minLon: minLon,
                maxLon: maxLon,
                minLat: minLat,
                maxLat: maxLat,
                routeId: routeId
            });
            
            try {
                // 首先尝试使用setViewport方法
                const bounds = new T.LngLatBounds(
                    new T.LngLat(minLon, minLat),
                    new T.LngLat(maxLon, maxLat)
                );
                window.map.setViewport(bounds);
                console.log('使用setViewport方法设置地图视图');
            } catch (e) {
                console.error('setViewport方法失败:', e);
                
                // 如果setViewport失败，使用替代方法
                try {
                    // 计算中心点
                    const centerLon = (minLon + maxLon) / 2;
                    const centerLat = (minLat + maxLat) / 2;
                    const centerPoint = new T.LngLat(centerLon, centerLat);
                    
                    // 设置较小的缩放级别确保航线可见
                    window.map.centerAndZoom(centerPoint, 13);
                    console.log('使用centerAndZoom方法设置地图视图');
                } catch (e2) {
                    console.error('centerAndZoom方法也失败:', e2);
                }
            }
            
            // 记录当前预览的航线ID
            window.currentPreviewRouteId = routeId;
            
            // 显示取消预览按钮
            const cancelButton = document.getElementById('cancelPreviewButton');
            if (cancelButton) {
                cancelButton.style.display = 'block';
            }
            
            showMessage('航线预览成功，共 ' + waypoints.length + ' 个航点');
        } else {
            hideProcessingModal();
            const errorMsg = data.message || '未知错误';
            console.error('预览航线失败:', errorMsg);
            showMessage('预览航线失败: ' + errorMsg);
        }
    } catch (error) {
        console.error('预览航线时出错:', error);
        hideProcessingModal();
        showMessage('预览航线时出错: ' + error.message);
    } finally {
        setActionButtonsDisabled(false);
    }
}

// 初始化航线预览地图 - 保留此函数以备将来需要在模态框中预览
function initRoutePreviewMap(waypoints) {
    // 获取地图容器
    const mapContainer = document.getElementById('routePreviewMap');
    
    // 清空地图容器
    mapContainer.innerHTML = '';
    
    // 如果没有航点，显示提示信息
    if (!waypoints || waypoints.length === 0) {
        mapContainer.innerHTML = '<p>没有可用的航线坐标</p>';
        return;
    }
    
    // 计算中心点和边界
    let sumLon = 0;
    let sumLat = 0;
    let minLon = waypoints[0].longitude;
    let maxLon = waypoints[0].longitude;
    let minLat = waypoints[0].latitude;
    let maxLat = waypoints[0].latitude;
    
    waypoints.forEach(point => {
        sumLon += point.longitude;
        sumLat += point.latitude;
        
        minLon = Math.min(minLon, point.longitude);
        maxLon = Math.max(maxLon, point.longitude);
        minLat = Math.min(minLat, point.latitude);
        maxLat = Math.max(maxLat, point.latitude);
    });
    
    const centerLon = sumLon / waypoints.length;
    const centerLat = sumLat / waypoints.length;
    
    // 创建地图
    const map = new T.Map(mapContainer);
    map.centerAndZoom(new T.LngLat(centerLon, centerLat), 16);
    
    // 创建航线点和线
    const points = [];
    waypoints.forEach((point, index) => {
        const lngLat = new T.LngLat(point.longitude, point.latitude);
        points.push(lngLat);
        
        // 创建标记
        const marker = new T.Marker(lngLat);
        map.addOverLay(marker);
        
        // 添加标记信息窗口
        marker.addEventListener("click", function() {
            const infoWindow = new T.InfoWindow(`
                <div style="padding:5px">
                    <p>航点 #${index + 1}</p>
                    <p>经度: ${point.longitude.toFixed(6)}</p>
                    <p>纬度: ${point.latitude.toFixed(6)}</p>
                </div>
            `);
            marker.openInfoWindow(infoWindow);
        });
    });
    
    // 创建航线
    const polyline = new T.Polyline(points, {
        color: "blue",
        weight: 3,
        opacity: 0.8
    });
    map.addOverLay(polyline);
    
    // 自适应缩放
    const bounds = new T.LngLatBounds(
        new T.LngLat(minLon, minLat),
        new T.LngLat(maxLon, maxLat)
    );
    map.setViewport(bounds);
}



// === 地址联想与选择（Nominatim），选择后生成高德导航二维码 ===
document.addEventListener('DOMContentLoaded', function() {
  console.log('[Nav] DOM fully loaded, initializing address suggestion module.');
  const destInput = document.getElementById('dest-input');
  const suggestionsDiv = document.getElementById('addr-suggestions');
  const genBtn = document.getElementById('gen-nav-qr');
  const tip = document.getElementById('nav-tip');
  const qrBox = document.getElementById('nav-qr-container');
  const qrImg = document.getElementById('nav-qr-img');
  const link = document.getElementById('nav-link');

  if (!destInput) {
    console.error('[Nav] CRITICAL ERROR: Destination input #dest-input not found.');
    return;
  }
  console.log('[Nav] Destination input found successfully.');

  let debounceTimer = null;
  let selected = null; // {lng,lat,name}
  let isComposing = false; // CJK IME composition flag

  function showSuggestions(items){
    if(!suggestionsDiv) {
        console.error('[Nav] Error: Suggestions container #addr-suggestions not found.');
        return;
    }
    if(!items || items.length === 0){
        suggestionsDiv.style.display = 'none';
        suggestionsDiv.innerHTML='';
        console.log('[Nav] No suggestions, hiding list.');
        return;
    }
    console.log('[Nav] Rendering ' + items.length + ' suggestions.');
    suggestionsDiv.innerHTML = items.map((it,idx)=>{
      const safeName = (it.name || '').replace(/</g,'&lt;').replace(/>/g,'&gt;');
      return `<div class="sugg-item" data-idx="${idx}" style="padding:6px; cursor:pointer; border-bottom:1px solid #eee;">${safeName}</div>`;
    }).join('');
    suggestionsDiv.style.display = 'block';
    console.log('[Nav] suggestionsDiv style.display set to:', suggestionsDiv.style.display);
    const computedStyle = window.getComputedStyle(suggestionsDiv);
    console.log('[Nav] suggestionsDiv computed display:', computedStyle.display);
    console.log('[Nav] suggestionsDiv computed visibility:', computedStyle.visibility);
    console.log('[Nav] suggestionsDiv computed opacity:', computedStyle.opacity);
    console.log('[Nav] suggestionsDiv parent display:', window.getComputedStyle(suggestionsDiv.parentElement).display);
    // Click to select
    [...suggestionsDiv.querySelectorAll('.sugg-item')].forEach(el=>{
      el.onclick = function(){
        const idx = parseInt(this.getAttribute('data-idx'));
        const it = window.__nav_suggestions[idx];
        selected = {lng: it.lng, lat: it.lat, name: it.name};
        destInput.value = it.name; // Fill with human-readable address
        suggestionsDiv.style.display = 'none';
        suggestionsDiv.innerHTML = '';
        console.log('[Nav] User selected suggestion:', selected);
        // Generate QR code immediately after selection
        proceed(selected.lng, selected.lat, selected.name);
      };
    });
  }

  function fetchSuggestions(query){
    console.log(`[Nav] Fetching suggestions for query: "${query}"`);
    const postData = {
        keyWord: query,
        level: '11',
        mapBound: '73,18,136,54',
        queryType: '1',
        count: '10',
        start: '0'
    };
    const url = `http://api.tianditu.gov.cn/v2/search?postStr=${JSON.stringify(postData)}&type=query&tk=4c784218d936965a7bc806f0d0b6a028`;
    console.log('[Nav] Request URL:', url);
    fetch(url)
      .then(r => {
          console.log('[Nav] Received network response, status:', r.status);
          if (!r.ok) throw new Error('Network response was not ok: ' + r.statusText);
          return r.json();
      })
      .then(data=>{
        console.log('[Nav] Successfully parsed JSON data:', data);
        console.log('[Nav] Checking data.area:', data.area);
        console.log('[Nav] Checking data.area.lonlat:', data.area ? data.area.lonlat : 'data.area is null');
        let items = [];
        if (data.pois && data.pois.length > 0) {
            items = data.pois.map(it => {
                const lonlat = it.lonlat.split(',');
                return { name: it.name, lng: parseFloat(lonlat[0]), lat: parseFloat(lonlat[1]) };
            });
        } else if (data.area && data.area.lonlat) {
            console.log('[Nav] Found area data, processing it.');
            const lonlat = data.area.lonlat.split(',');
            items.push({
                name: data.area.name,
                lng: parseFloat(lonlat[0]),
                lat: parseFloat(lonlat[1])
            });
        } else {
            console.log('[Nav] No pois or area data found to process.');
        }
        window.__nav_suggestions = items;
        showSuggestions(items);
      })
      .catch(err=>{
        console.error('[Nav] Address suggestion fetch failed:', err);
        showSuggestions([]);
      });
  }

  console.log('[Nav] Binding events to input field.');
  destInput.addEventListener('compositionstart', function(){
    isComposing = true;
    console.log('[Nav] Event: compositionstart');
  });
  destInput.addEventListener('compositionend', function(){
    isComposing = false;
    console.log('[Nav] Event: compositionend');
    const q = (destInput.value||'').trim();
    selected = null;
    if(!q){ showSuggestions([]); return; }
    console.log('[Nav] Triggering search after compositionend.');
    fetchSuggestions(q);
  });
  destInput.addEventListener('input', function(){
    console.log(`[Nav] Event: input, isComposing: ${isComposing}, value: "${destInput.value}"`);
    if(isComposing) {
        console.log('[Nav] IME composition in progress, skipping this input event.');
        return;
    }
    const q = (destInput.value||'').trim();
    selected = null; // Reset selection on input
    if(debounceTimer) clearTimeout(debounceTimer);
    if(!q){ showSuggestions([]); return; }
    console.log('[Nav] Setting 250ms debounce timer.');
    debounceTimer = setTimeout(()=> {
        console.log('[Nav] Debounce time elapsed, executing search.');
        fetchSuggestions(q)
    }, 250);
  });
  destInput.addEventListener('keydown', function(e){
    if(e.key === 'Enter'){
      console.log('[Nav] Event: keydown, Key: Enter');
      const q = (destInput.value||'').trim();
      if(q){
          if(debounceTimer) clearTimeout(debounceTimer);
          console.log('[Nav] User pressed Enter, searching immediately.');
          fetchSuggestions(q);
      }
    }
  });
  console.log('[Nav] Input field event bindings complete.');


  function outOfChina(lng, lat){ return !(lng > 73.66 && lng < 135.05 && lat > 3.86 && lat < 53.55); }
  function transformLat(x, y){ let ret = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x)); ret += (20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0 / 3.0; ret += (20.0 * Math.sin(y * Math.PI) + 40.0 * Math.sin(y / 3.0 * Math.PI)) * 2.0 / 3.0; ret += (160.0 * Math.sin(y / 12.0 * Math.PI) + 320.0 * Math.sin(y * Math.PI / 30.0)) * 2.0 / 3.0; return ret; }
  function transformLng(x, y){ let ret = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x)); ret += (20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0 / 3.0; ret += (20.0 * Math.sin(x * Math.PI) + 40.0 * Math.sin(x / 3.0 * Math.PI)) * 2.0 / 3.0; ret += (150.0 * Math.sin(x / 12.0 * Math.PI) + 300.0 * Math.sin(x / 30.0 * Math.PI)) * 2.0 / 3.0; return ret; }
  function wgs84ToGcj02(lng, lat){ if(outOfChina(lng, lat)) return [lng, lat]; let dlat = transformLat(lng - 105.0, lat - 35.0); let dlng = transformLng(lng - 105.0, lat - 35.0); let radlat = lat / 180.0 * Math.PI; let magic = 1 - 0.006693421622965943 * Math.sin(radlat) * Math.sin(radlat); let sqrtmagic = Math.sqrt(magic); dlat = (dlat * 180.0) / ((6378245.0 * (1 - 0.006693421622965943)) / (magic * sqrtmagic) * Math.PI); dlng = (dlng * 180.0) / (6378245.0 / sqrtmagic * Math.cos(radlat) * Math.PI); return [lng + dlng, lat + dlat]; }

  if(genBtn){
    console.log('[Nav] Found "Generate QR" button, binding click event.');
    genBtn.onclick = function(){
      console.log('[Nav] "Generate QR" button clicked.');
      let lng, lat, name;
      const val = (destInput.value||'').trim();
      // 1) Use selected suggestion if available
      if(selected){
        console.log('[Nav] Using selected suggestion:', selected);
        lng = selected.lng; lat = selected.lat; name = selected.name;
        proceed(lng, lat, name);
        return;
      }
      // 2) Auto-search and use the best match if not selected
      if(val){
        console.log(`[Nav] No selection, auto-searching for: "${val}"`);
        const url = 'https://nominatim.openstreetmap.org/search?q=' + encodeURIComponent(val) + '&format=jsonv2&addressdetails=1&limit=8&countrycodes=cn&accept-language=zh-CN&dedupe=1';
        fetch(url, { headers: { 'User-Agent': 'DJ_Dock2-Nav-Client' }})
          .then(r=>r.json())
          .then(arr=>{
            if(arr && arr.length>0){
              const first = arr[0];
              console.log('[Nav] Auto-search successful, using first result:', first);
              lng = parseFloat(first.lon); lat = parseFloat(first.lat); name = first.display_name || val;
              proceed(lng, lat, name);
            } else {
              console.log('[Nav] Auto-search returned no results.');
              showNavMessage('未找到匹配地址', '请输入更具体的位置信息，例如：<br>• 湖南省长沙市<br>• 北京市天安门广场<br>• 湖南省衡阳市', 'warning');
            }
          })
          .catch((err)=> {
              console.error('[Nav] Auto-search network request failed:', err);
              showNavMessage('搜索失败', '地址搜索失败，请检查网络连接后重试。', 'error');
          });
        return;
      }
      // 3) Fallback: if input is empty
      console.log('[Nav] Input is empty, prompting user.');
      showNavMessage('请输入目的地名称', '请在输入框中输入地点名称（如：湖南省、天安门广场），系统会自动显示建议列表供您选择。', 'info');
    };
    console.log('[Nav] "Generate QR" button click event bound.');
  } else {
      console.error('[Nav] Error: "Generate QR" button #gen-nav-qr not found.');
  }

  function proceed(lng, lat, name){
    console.log(`[Nav] Proceeding to generate QR code and link for lng: ${lng}, lat: ${lat}, name: "${name}"`);
    const [glng, glat] = wgs84ToGcj02(lng, lat);
    console.log(`[Nav] WGS84 -> GCJ02 conversion: [${lng}, ${lat}] -> [${glng}, ${glat}]`);
    const webUri = 'https://uri.amap.com/marker?position=' + glng + ',' + glat + '&name=' + encodeURIComponent(name||'Destination') + '&src=RoutePlanning&coordinate=gaode';
    link.href = webUri;
    qrImg.src = 'https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=' + encodeURIComponent(webUri);
    
    // 更新目的地名称显示
    const destNameElem = document.getElementById('nav-dest-name');
    if(destNameElem) {
        destNameElem.textContent = name || '目的地';
    }
    
    tip.style.display = 'block';
    qrBox.style.display = 'block';
    console.log('[Nav] QR code and link updated and displayed.');
    
    // 保存到历史记录
    saveToHistory(name, lng, lat);
  }
  
  // 历史记录管理
  function saveToHistory(name, lng, lat) {
    try {
        let history = JSON.parse(localStorage.getItem('nav_history') || '[]');
        // 检查是否已存在
        const exists = history.some(item => item.name === name);
        if (!exists) {
            history.unshift({name, lng, lat, time: Date.now()});
            // 只保留最近5条
            history = history.slice(0, 5);
            localStorage.setItem('nav_history', JSON.stringify(history));
            updateHistoryDisplay();
        }
    } catch(e) {
        console.error('[Nav] Failed to save history:', e);
    }
  }
  
  function updateHistoryDisplay() {
    try {
        const history = JSON.parse(localStorage.getItem('nav_history') || '[]');
        const section = document.getElementById('nav-history-section');
        const list = document.getElementById('nav-history-list');
        
        if (!section || !list) return;
        
        if (history.length > 0) {
            section.style.display = 'block';
            list.innerHTML = history.map(item => 
                `<button onclick="selectHistoryItem('${item.name.replace(/'/g, "\\'")}', ${item.lng}, ${item.lat})" 
                        style="padding: 6px 12px; background: #e3f2fd; border: 1px solid #1e88e5; border-radius: 15px; 
                               cursor: pointer; font-size: 12px; color: #1565c0; transition: all 0.2s;"
                        onmouseover="this.style.background='#1e88e5'; this.style.color='white';"
                        onmouseout="this.style.background='#e3f2fd'; this.style.color='#1565c0';">
                    📍 ${item.name.length > 15 ? item.name.substring(0, 15) + '...' : item.name}
                </button>`
            ).join('');
        } else {
            section.style.display = 'none';
        }
    } catch(e) {
        console.error('[Nav] Failed to update history display:', e);
    }
  }
  
  // 全局函数供历史记录按钮调用
  window.selectHistoryItem = function(name, lng, lat) {
    console.log('[Nav] Selected history item:', name);
    destInput.value = name;
    selected = {lng, lat, name};
    proceed(lng, lat, name);
  };
  
  // 清除历史记录
  const clearHistoryBtn = document.getElementById('clear-nav-history');
  if (clearHistoryBtn) {
    clearHistoryBtn.addEventListener('click', function() {
        if (confirm('确定要清除所有历史记录吗？')) {
            localStorage.removeItem('nav_history');
            updateHistoryDisplay();
            console.log('[Nav] History cleared');
        }
    });
  }
  
  // 页面加载时显示历史记录
  updateHistoryDisplay();
  console.log('[Nav] Address suggestion module initialization complete.');
  
  // 友好的消息提示函数
  window.showNavMessage = function(title, message, type = 'info') {
    const icons = {
        'info': 'ℹ️',
        'success': '✅',
        'warning': '⚠️',
        'error': '❌'
    };
    const colors = {
        'info': '#2196F3',
        'success': '#4CAF50',
        'warning': '#FF9800',
        'error': '#f44336'
    };
    
    const msgDiv = document.createElement('div');
    msgDiv.style.cssText = `
        position: fixed;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        background: white;
        padding: 20px 30px;
        border-radius: 10px;
        box-shadow: 0 4px 20px rgba(0,0,0,0.3);
        z-index: 10001;
        max-width: 400px;
        text-align: center;
        animation: fadeIn 0.3s ease;
    `;
    
    msgDiv.innerHTML = `
        <div style="font-size: 48px; margin-bottom: 10px;">${icons[type]}</div>
        <h3 style="margin: 0 0 10px 0; color: ${colors[type]};">${title}</h3>
        <p style="margin: 0 0 15px 0; color: #666; line-height: 1.5;">${message}</p>
        <button onclick="this.parentElement.remove()" 
                style="background: ${colors[type]}; color: white; border: none; 
                       padding: 8px 20px; border-radius: 5px; cursor: pointer; font-size: 14px;">
            知道了
        </button>
    `;
    
    document.body.appendChild(msgDiv);
    
    // 3秒后自动关闭
    setTimeout(() => {
        if (msgDiv.parentElement) {
            msgDiv.remove();
        }
    }, 3000);
  };
});

// === 开始导航按钮安全事件绑定（容错与日志） ===
(function(){
  function bindNavEvents(){
    const startBtn = document.getElementById('startNavBtn');
    const modal = document.getElementById('nav-modal');
    const closeBtn = document.getElementById('close-nav-modal');
    const destInput = document.getElementById('dest-input');
    if(!startBtn || !modal){
      console.log('[Nav] 未找到按钮或弹框元素', {startBtnExists: !!startBtn, modalExists: !!modal});
      return;
    }
    startBtn.addEventListener('click', function(){
      console.log('[Nav] 点击开始导航');
      modal.style.display = 'block';
      if(destInput){
        try { destInput.focus(); } catch(e) {}
      }
    });
    if(closeBtn){
      closeBtn.addEventListener('click', function(){
        modal.style.display = 'none';
      });
    }
    window.addEventListener('keydown', function(e){
      if(e.key === 'Escape') modal.style.display = 'none';
    });
    window.addEventListener('click', function(e){
      if(e.target === modal) modal.style.display = 'none';
    });
    console.log('[Nav] 事件已绑定');
  }
  if(document.readyState === 'loading'){
    document.addEventListener('DOMContentLoaded', bindNavEvents);
  } else {
    bindNavEvents();
  }
})();
