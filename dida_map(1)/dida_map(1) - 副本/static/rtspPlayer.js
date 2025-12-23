// 🎥 RTSP直播播放器 - 纯原生JavaScript实现
console.log('RTSP播放器模块已加载');

const rtspPlayer = {
    // 播放器配置
    config: {
        rtspUrl: 'rtsp://djiuser:123456@192.168.8.6:8554/streaming/live/1',
        hlsUrl: '/static/live/stream.m3u8',  // HLS流地址
        testImageUrl: 'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNDAwIiBoZWlnaHQ9IjMwMCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48cmVjdCB3aWR0aD0iNDAwIiBoZWlnaHQ9IjMwMCIgZmlsbD0iIzMzMyIvPjx0ZXh0IHg9IjUwJSIgeT0iNDAlIiBmb250LWZhbWlseT0iQXJpYWwiIGZvbnQtc2l6ZT0iMjAiIGZpbGw9IiNmZmYiIHRleHQtYW5jaG9yPSJtaWRkbGUiPvCfk7kg5peg5Lq65py65a6e5pe255uR5rWBPC90ZXh0Pjx0ZXh0IHg9IjUwJSIgeT0iNTUlIiBmb250LWZhbWlseT0iQXJpYWwiIGZvbnQtc2l6ZT0iMTQiIGZpbGw9IiNhYWEiIHRleHQtYW5jaG9yPSJtaWRkbGUiPlJUU1A6IDE5Mi4xNjguOC42Ojg1NTQ8L3RleHQ+PHRleHQgeD0iNTAlIiB5PSI2NSUiIGZvbnQtZmFtaWx5PSJBcmlhbCIgZm9udC1zaXplPSIxMiIgZmlsbD0iIzg4OCIgdGV4dC1hbmNob3I9Im1pZGRsZSI+6K+35L2/55SoRkZtcGVn6L2s5o2i5Li6SExT5qC85byPPC90ZXh0Pjwvc3ZnPg==',
        defaultWidth: 400,
        defaultHeight: 300,
        minWidth: 200,
        minHeight: 150
    },

    // 播放器状态
    state: {
        isPlaying: false,
        isFullscreen: false,
        isMinimized: false,
        currentWidth: 400,
        currentHeight: 300
    },

    // 播放器元素
    elements: {
        container: null,
        video: null,
        image: null,
        controls: null
    },

    /**
     * 初始化播放器
     */
    init: function() {
        console.log('🎬 初始化RTSP播放器');
        this.createPlayerUI();
        this.bindEvents();
        this.loadPlayerState();
    },

    /**
     * 创建播放器UI
     */
    createPlayerUI: function() {
        const playerHTML = `
            <div id="rtspPlayerContainer" class="rtsp-player-container">
                <div class="rtsp-player-header">
                    <span class="rtsp-player-title">📹 无人机实时画面</span>
                    <div class="rtsp-player-header-controls">
                        <button class="rtsp-control-btn" id="rtspMinimizeBtn" title="最小化">
                            <span>−</span>
                        </button>
                        <button class="rtsp-control-btn" id="rtspFullscreenBtn" title="全屏">
                            <span>⛶</span>
                        </button>
                        <button class="rtsp-control-btn" id="rtspCloseBtn" title="关闭">
                            <span>×</span>
                        </button>
                    </div>
                </div>

                <div class="rtsp-player-video-wrapper" id="rtspVideoWrapper">
                    <!-- 视频播放元素 - 移除controls隐藏进度条 -->
                    <video id="rtspVideo" class="rtsp-video" autoplay muted playsinline style="display: block; width: 100%; height: 100%; object-fit: contain; background: #000;">
                        您的浏览器不支持视频播放
                    </video>
                    
                    <!-- 占位图 -->
                    <img id="rtspImage" class="rtsp-video" style="display: none;" />
                    
                    <!-- 提示信息 -->
                    <div class="rtsp-info" id="rtspInfo" style="position: absolute; bottom: 10px; left: 10px; right: 10px; background: rgba(0,0,0,0.7); color: white; padding: 10px; border-radius: 5px; font-size: 12px; pointer-events: none;">
                        <p style="margin: 0 0 5px 0;"><strong>📹 RTSP流信息</strong></p>
                        <p style="margin: 0; font-size: 11px;">地址: rtsp://192.168.8.6:8554/streaming/live/1</p>
                        <p style="margin: 5px 0 0 0; font-size: 11px; color: #ffa500;">⚠️ 正在尝试连接HLS流...</p>
                    </div>
                    
                    <!-- 加载提示 -->
                    <div class="rtsp-loading" id="rtspLoading" style="display: none; position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.8); display: flex; flex-direction: column; align-items: center; justify-content: center; color: white;">
                        <div class="rtsp-loading-spinner" style="width: 50px; height: 50px; border: 4px solid rgba(255,255,255,0.3); border-top-color: #667eea; border-radius: 50%; animation: rtsp-spin 1s linear infinite;"></div>
                        <p style="margin-top: 15px;">正在连接直播流...</p>
                    </div>
                </div>

                <div class="rtsp-player-controls">
                    <button class="rtsp-play-btn" id="rtspPlayBtn" title="播放/暂停">
                        <span id="rtspPlayIcon">▶</span>
                    </button>
                    <span class="rtsp-status" id="rtspStatus">等待RTSP流</span>
                    <button class="rtsp-refresh-btn" id="rtspRefreshBtn" title="刷新连接">
                        🔄
                    </button>
                    <button class="rtsp-settings-btn" id="rtspSettingsBtn" title="设置">
                        ⚙️
                    </button>
                </div>

                <div class="rtsp-resize-handle" id="rtspResizeHandle"></div>
            </div>
        `;

        // 添加到页面
        document.body.insertAdjacentHTML('beforeend', playerHTML);
        
        // 保存元素引用
        this.elements.container = document.getElementById('rtspPlayerContainer');
        this.elements.video = document.getElementById('rtspVideo');
        this.elements.image = document.getElementById('rtspImage');
        this.elements.controls = document.querySelector('.rtsp-player-controls');

        console.log('✅ 播放器UI已创建');
    },

    /**
     * 绑定事件
     */
    bindEvents: function() {
        const self = this;

        // 全屏按钮
        const fullscreenBtn = document.getElementById('rtspFullscreenBtn');
        if (fullscreenBtn) {
            fullscreenBtn.addEventListener('click', () => self.toggleFullscreen());
        }

        // 最小化按钮
        const minimizeBtn = document.getElementById('rtspMinimizeBtn');
        if (minimizeBtn) {
            minimizeBtn.addEventListener('click', () => self.toggleMinimize());
        }

        // 关闭按钮
        const closeBtn = document.getElementById('rtspCloseBtn');
        if (closeBtn) {
            closeBtn.addEventListener('click', () => self.close());
        }

        // 刷新按钮
        const refreshBtn = document.getElementById('rtspRefreshBtn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => self.refresh());
        }

        // 设置按钮
        const settingsBtn = document.getElementById('rtspSettingsBtn');
        if (settingsBtn) {
            settingsBtn.addEventListener('click', () => self.showSettings());
        }

        // 拖拽移动
        this.initDragging();

        // 调整大小
        this.initResizing();
    },

    /**
     * 初始化拖拽功能
     */
    initDragging: function() {
        const self = this;
        let isDragging = false;
        let startX, startY, startLeft, startTop;

        const header = document.querySelector('.rtsp-player-header');
        if (!header) return;

        header.addEventListener('mousedown', function(e) {
            if (e.target.closest('.rtsp-player-header-controls')) {
                return;
            }

            isDragging = true;
            startX = e.clientX;
            startY = e.clientY;
            
            const rect = self.elements.container.getBoundingClientRect();
            startLeft = rect.left;
            startTop = rect.top;

            self.elements.container.classList.add('dragging');
            e.preventDefault();
        });

        document.addEventListener('mousemove', function(e) {
            if (!isDragging) return;

            const deltaX = e.clientX - startX;
            const deltaY = e.clientY - startY;

            self.elements.container.style.left = (startLeft + deltaX) + 'px';
            self.elements.container.style.top = (startTop + deltaY) + 'px';
            self.elements.container.style.bottom = 'auto';
            self.elements.container.style.right = 'auto';
        });

        document.addEventListener('mouseup', function() {
            if (isDragging) {
                isDragging = false;
                self.elements.container.classList.remove('dragging');
                self.savePlayerState();
            }
        });
    },

    /**
     * 初始化调整大小功能
     */
    initResizing: function() {
        const self = this;
        let isResizing = false;
        let startX, startY, startWidth, startHeight;

        const resizeHandle = document.getElementById('rtspResizeHandle');
        if (!resizeHandle) return;

        resizeHandle.addEventListener('mousedown', function(e) {
            isResizing = true;
            startX = e.clientX;
            startY = e.clientY;
            startWidth = self.elements.container.offsetWidth;
            startHeight = self.elements.container.offsetHeight;

            self.elements.container.classList.add('resizing');
            e.preventDefault();
            e.stopPropagation();
        });

        document.addEventListener('mousemove', function(e) {
            if (!isResizing) return;

            const deltaX = e.clientX - startX;
            const deltaY = e.clientY - startY;

            let newWidth = Math.max(self.config.minWidth, startWidth + deltaX);
            let newHeight = Math.max(self.config.minHeight, startHeight + deltaY);

            self.elements.container.style.width = newWidth + 'px';
            self.elements.container.style.height = newHeight + 'px';

            self.state.currentWidth = newWidth;
            self.state.currentHeight = newHeight;
        });

        document.addEventListener('mouseup', function() {
            if (isResizing) {
                isResizing = false;
                self.elements.container.classList.remove('resizing');
                self.savePlayerState();
            }
        });
    },

    /**
     * 连接HLS流
     */
    connect: function() {
        console.log('🔌 连接HLS流:', this.config.hlsUrl);
        
        const loadingElement = document.getElementById('rtspLoading');
        const statusElement = document.getElementById('rtspStatus');
        const infoElement = document.getElementById('rtspInfo');
        
        if (loadingElement) loadingElement.style.display = 'flex';
        if (statusElement) statusElement.textContent = '连接中...';
        
        // 检查HLS.js是否可用
        if (Hls.isSupported()) {
            console.log('✅ HLS.js支持，使用HLS.js播放');
            
            // 创建HLS实例
            if (this.hls) {
                this.hls.destroy();
            }
            
            this.hls = new Hls({
                enableWorker: true,
                lowLatencyMode: true,
                backBufferLength: 5,    // 最小缓冲5秒
                maxBufferLength: 10,    // 最大缓冲10秒
                maxMaxBufferLength: 15, // 最大最大缓冲15秒
                maxBufferSize: 5 * 1000 * 1000, // 5MB
                maxBufferHole: 0.3,     // 最大缓冲空洞
                liveSyncDurationCount: 2, // 实时同步片段数量（降低延迟）
                liveMaxLatencyDurationCount: 3, // 最大延迟片段数（降低延迟）
                liveDurationInfinity: false,
                manifestLoadingTimeOut: 5000,
                manifestLoadingMaxRetry: 3,
                manifestLoadingRetryDelay: 300,
                levelLoadingTimeOut: 5000,
                levelLoadingMaxRetry: 3,
                levelLoadingRetryDelay: 300,
                fragLoadingTimeOut: 10000,
                fragLoadingMaxRetry: 4,
                fragLoadingRetryDelay: 300,
                // 关键：强制跳到最新片段
                startPosition: -1,  // 从最新位置开始
                liveSyncDuration: 2  // 保持2秒的实时同步
            });
            
            // 加载HLS流
            this.hls.loadSource(this.config.hlsUrl);
            this.hls.attachMedia(this.elements.video);
            
            // HLS事件监听
            this.hls.on(Hls.Events.MANIFEST_PARSED, () => {
                console.log('✅ HLS清单解析成功');
                if (this.elements.image) this.elements.image.style.display = 'none';
                if (this.elements.video) {
                    this.elements.video.style.display = 'block';
                    // 确保视频可见
                    this.elements.video.style.width = '100%';
                    this.elements.video.style.height = '100%';
                }
                if (loadingElement) loadingElement.style.display = 'none';
                if (infoElement) infoElement.style.display = 'none';
                if (statusElement) statusElement.textContent = '播放中';
                
                // 尝试自动播放
                const playPromise = this.elements.video.play();
                if (playPromise !== undefined) {
                    playPromise.then(() => {
                        console.log('✅ 视频自动播放成功');
                        // 强制跳到最新位置（降低延迟）
                        setTimeout(() => {
                            if (this.hls && this.hls.liveSyncPosition) {
                                this.elements.video.currentTime = this.hls.liveSyncPosition;
                                console.log('⏩ 跳转到最新位置，降低延迟');
                            }
                        }, 1000);
                    }).catch(e => {
                        console.warn('⚠️ 自动播放失败，需要用户点击播放:', e);
                        if (statusElement) statusElement.textContent = '点击视频播放';
                        // 显示一个提示（3秒后自动隐藏）
                        if (infoElement) {
                            infoElement.style.display = 'block';
                            infoElement.style.pointerEvents = 'none';
                            infoElement.innerHTML = `
                                <p style="margin: 0; font-size: 14px; color: #ffa500; text-align: center;">
                                    ⚠️ 请点击视频画面播放 ▶️
                                </p>
                            `;
                            // 3秒后自动隐藏提示
                            setTimeout(() => {
                                if (infoElement) infoElement.style.display = 'none';
                            }, 3000);
                        }
                    });
                }
            });
            
            this.hls.on(Hls.Events.ERROR, (event, data) => {
                console.error('❌ HLS错误:', data);
                if (data.fatal) {
                    switch(data.type) {
                        case Hls.ErrorTypes.NETWORK_ERROR:
                            console.error('网络错误，尝试恢复...');
                            this.hls.startLoad();
                            break;
                        case Hls.ErrorTypes.MEDIA_ERROR:
                            console.error('媒体错误，尝试恢复...');
                            this.hls.recoverMediaError();
                            break;
                        default:
                            console.error('无法恢复的错误');
                            this.showError();
                            break;
                    }
                }
            });
            
        } else if (this.elements.video.canPlayType('application/vnd.apple.mpegurl')) {
            // Safari原生支持HLS
            console.log('✅ 浏览器原生支持HLS');
            this.elements.video.src = this.config.hlsUrl;
            this.elements.video.addEventListener('loadedmetadata', () => {
                console.log('✅ HLS流加载成功');
                if (this.elements.image) this.elements.image.style.display = 'none';
                if (this.elements.video) this.elements.video.style.display = 'block';
                if (loadingElement) loadingElement.style.display = 'none';
                if (infoElement) infoElement.style.display = 'none';
                if (statusElement) statusElement.textContent = '播放中';
            });
            
            this.elements.video.play().catch(e => {
                console.warn('自动播放失败:', e);
            });
        } else {
            console.error('❌ 浏览器不支持HLS播放');
            this.showError();
        }
        
        // 视频播放事件
        this.elements.video.addEventListener('playing', () => {
            console.log('▶️ 视频正在播放');
            if (statusElement) statusElement.textContent = '播放中';
            this.state.isPlaying = true;
        });
        
        this.elements.video.addEventListener('pause', () => {
            console.log('⏸️ 视频已暂停');
            if (statusElement) statusElement.textContent = '已暂停';
            this.state.isPlaying = false;
        });
    },
    
    /**
     * 显示错误信息
     */
    showError: function() {
        const loadingElement = document.getElementById('rtspLoading');
        const statusElement = document.getElementById('rtspStatus');
        const infoElement = document.getElementById('rtspInfo');
        
        if (loadingElement) loadingElement.style.display = 'none';
        if (statusElement) statusElement.textContent = '连接失败';
        
        if (this.elements.image) {
            this.elements.image.src = this.config.testImageUrl;
            this.elements.image.style.display = 'block';
        }
        if (this.elements.video) this.elements.video.style.display = 'none';
        if (infoElement) {
            infoElement.style.display = 'block';
            infoElement.innerHTML = `
                <p style="margin: 0 0 5px 0;"><strong>⚠️ 无法连接HLS流</strong></p>
                <p style="margin: 0; font-size: 11px;">请确保FFmpeg正在运行</p>
                <p style="margin: 5px 0 0 0; font-size: 11px;">或点击刷新按钮重试</p>
            `;
        }
    },

    /**
     * 切换全屏
     */
    toggleFullscreen: function() {
        const container = this.elements.container;
        
        if (!this.state.isFullscreen) {
            if (container.requestFullscreen) {
                container.requestFullscreen();
            } else if (container.webkitRequestFullscreen) {
                container.webkitRequestFullscreen();
            } else if (container.mozRequestFullScreen) {
                container.mozRequestFullScreen();
            }
            this.state.isFullscreen = true;
        } else {
            if (document.exitFullscreen) {
                document.exitFullscreen();
            } else if (document.webkitExitFullscreen) {
                document.webkitExitFullscreen();
            } else if (document.mozCancelFullScreen) {
                document.mozCancelFullScreen();
            }
            this.state.isFullscreen = false;
        }
    },

    /**
     * 切换最小化
     */
    toggleMinimize: function() {
        this.state.isMinimized = !this.state.isMinimized;
        
        const videoWrapper = document.getElementById('rtspVideoWrapper');
        const controls = document.querySelector('.rtsp-player-controls');
        
        if (this.state.isMinimized) {
            if (videoWrapper) videoWrapper.style.display = 'none';
            if (controls) controls.style.display = 'none';
            this.elements.container.classList.add('minimized');
        } else {
            if (videoWrapper) videoWrapper.style.display = 'block';
            if (controls) controls.style.display = 'flex';
            this.elements.container.classList.remove('minimized');
        }
        
        this.savePlayerState();
    },

    /**
     * 关闭播放器
     */
    close: function() {
        this.elements.container.style.display = 'none';
        this.state.isPlaying = false;
        this.savePlayerState();
    },

    /**
     * 显示播放器
     */
    show: function() {
        this.elements.container.style.display = 'flex';
        this.connect();
    },

    /**
     * 刷新连接
     */
    refresh: function() {
        console.log('🔄 刷新直播连接');
        
        const statusElement = document.getElementById('rtspStatus');
        if (statusElement) statusElement.textContent = '正在刷新...';
        
        // 销毁HLS实例
        if (this.hls) {
            this.hls.destroy();
            this.hls = null;
        }
        
        // 停止当前播放
        if (this.elements.video) {
            this.elements.video.pause();
            this.elements.video.src = '';
        }
        
        // 重置显示
        if (this.elements.image) this.elements.image.style.display = 'block';
        if (this.elements.video) this.elements.video.style.display = 'none';
        
        // 延迟500ms后重新连接
        setTimeout(() => {
            this.connect();
        }, 500);
    },

    /**
     * 显示设置
     */
    showSettings: function() {
        const currentUrl = this.config.rtspUrl;
        const newUrl = prompt('请输入RTSP流地址:', currentUrl);
        
        if (newUrl && newUrl !== currentUrl) {
            this.config.rtspUrl = newUrl;
            this.connect();
            this.savePlayerState();
        }
    },

    /**
     * 保存播放器状态到localStorage
     */
    savePlayerState: function() {
        const rect = this.elements.container.getBoundingClientRect();
        const state = {
            position: {
                left: rect.left,
                top: rect.top
            },
            size: {
                width: this.state.currentWidth,
                height: this.state.currentHeight
            },
            isMinimized: this.state.isMinimized,
            rtspUrl: this.config.rtspUrl
        };
        
        localStorage.setItem('rtspPlayerState', JSON.stringify(state));
    },

    /**
     * 加载播放器状态
     */
    loadPlayerState: function() {
        const savedState = localStorage.getItem('rtspPlayerState');
        
        if (savedState) {
            try {
                const state = JSON.parse(savedState);
                
                if (state.position) {
                    this.elements.container.style.left = state.position.left + 'px';
                    this.elements.container.style.top = state.position.top + 'px';
                }
                
                if (state.size) {
                    this.state.currentWidth = state.size.width;
                    this.state.currentHeight = state.size.height;
                    this.elements.container.style.width = state.size.width + 'px';
                    this.elements.container.style.height = state.size.height + 'px';
                }
                
                if (state.isMinimized) {
                    this.toggleMinimize();
                }
                
                if (state.rtspUrl) {
                    this.config.rtspUrl = state.rtspUrl;
                }
            } catch (e) {
                console.error('加载播放器状态失败:', e);
            }
        }
    }
};

// 页面加载完成后初始化
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function() {
        setTimeout(() => {
            rtspPlayer.init();
            rtspPlayer.show();
        }, 1000);
    });
} else {
    setTimeout(() => {
        rtspPlayer.init();
        rtspPlayer.show();
    }, 1000);
}

// 全局暴露
window.rtspPlayer = rtspPlayer;