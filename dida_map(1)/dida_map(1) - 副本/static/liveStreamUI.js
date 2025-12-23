// 🎬 直播UI模块
console.log('直播UI模块已加载');

const liveStreamUI = {
    // 当前播放器实例
    currentPlayer: null,
    
    // 是否已初始化
    initialized: false,

    /**
     * 初始化直播UI
     */
    init: function() {
        if (this.initialized) return;
        
        console.log('🎬 初始化直播UI模块');
        this.addModalToPage();
        this.bindEvents();
        this.initialized = true;
    },

    /**
     * 添加直播模态框到页面
     */
    addModalToPage: function() {
        if ($('#liveStreamModal').length === 0) {
            $('body').append(this.getModalHtml());
            console.log('✅ 直播模态框已添加');
        }
    },

    /**
     * 绑定事件
     */
    bindEvents: function() {
        const self = this;

        // 绑定"实时画面直播"按钮 (假设ID为newButton2，根据实际情况调整)
        $(document).on('click', '#newButton2', function() {
            console.log('🎥 点击实时画面直播按钮');
            self.openLiveModal();
        });

        // 关闭模态框
        $(document).on('click', '.close-live-modal', function() {
            self.closeLiveModal();
        });

        // 点击模态框外部关闭
        $(document).on('click', '#liveStreamModal', function(e) {
            if (e.target === this) {
                self.closeLiveModal();
            }
        });

        // 直播源选择按钮
        $(document).on('click', '.stream-option', function() {
            const streamKey = $(this).data('stream');
            console.log(`📺 选择直播源: ${streamKey}`);
            self.selectStream(streamKey);
        });

        // 停止播放按钮
        $(document).on('click', '#stopStreamBtn', function() {
            self.stopStream();
        });

        // 全屏按钮
        $(document).on('click', '#fullscreenBtn', function() {
            self.toggleFullscreen();
        });

        // ESC键关闭模态框
        $(document).on('keydown', function(e) {
            if (e.key === 'Escape' && $('#liveStreamModal').is(':visible')) {
                self.closeLiveModal();
            }
        });
    },

    /**
     * 打开直播模态框
     */
    openLiveModal: function() {
        console.log('🎬 打开直播模态框');
        $('#liveStreamModal').show();
        this.resetStreamSelection();
        this.updateStreamStatus('请选择一个直播源开始观看');
    },

    /**
     * 关闭直播模态框
     */
    closeLiveModal: function() {
        console.log('🎬 关闭直播模态框');
        this.stopStream();
        $('#liveStreamModal').hide();
    },

    /**
     * 重置流选择状态
     */
    resetStreamSelection: function() {
        $('.stream-option').removeClass('selected');
        $('#currentStreamName').text('未选择');
        $('#streamVideo')[0].style.display = 'none';
        $('#streamPlaceholder').show();
    },

    /**
     * 选择直播流
     * @param {string} streamKey - 流密钥
     */
    selectStream: function(streamKey) {
        console.log(`🎯 选择流: ${streamKey}`);
        
        // 更新UI状态
        $('.stream-option').removeClass('selected');
        $(`.stream-option[data-stream="${streamKey}"]`).addClass('selected');
        
        // 获取流信息
        const streamInfo = liveStreamService.getStreamInfo(streamKey);
        if (!streamInfo) {
            this.updateStreamStatus('错误：找不到指定的直播源', 'error');
            return;
        }

        $('#currentStreamName').text(streamInfo.name);
        this.updateStreamStatus('正在连接...', 'loading');

        // 停止当前播放
        this.stopStream();

        // 开始播放新流
        this.playStream(streamKey, streamInfo);
    },

    /**
     * 播放直播流
     * @param {string} streamKey - 流密钥  
     * @param {object} streamInfo - 流信息
     */
    playStream: function(streamKey, streamInfo) {
        console.log(`▶️ 开始播放: ${streamInfo.name}`);
        
        const videoElement = $('#streamVideo')[0];
        
        // 隐藏占位符，显示视频
        $('#streamPlaceholder').hide();
        videoElement.style.display = 'block';

        // 尝试使用HLS播放
        this.playWithHLS(videoElement, streamInfo, streamKey);
    },

    /**
     * 使用HLS播放
     */
    playWithHLS: function(videoElement, streamInfo, streamKey) {
        const self = this;
        
        try {
            // 如果支持Video.js，使用Video.js
            if (typeof videojs !== 'undefined') {
                this.playWithVideoJS(videoElement, streamInfo, streamKey);
            } else {
                // 否则使用原生video元素
                this.playWithNativeVideo(videoElement, streamInfo, streamKey);
            }
        } catch (error) {
            console.error('播放失败:', error);
            this.updateStreamStatus(`播放失败: ${error.message}`, 'error');
        }
    },

    /**
     * 使用Video.js播放
     */
    playWithVideoJS: function(videoElement, streamInfo, streamKey) {
        const self = this;
        
        // 销毁现有播放器
        if (this.currentPlayer) {
            this.currentPlayer.dispose();
        }

        // 设置视频源 - 优先尝试HLS，失败时尝试RTMP
        const sources = [
            {
                src: streamInfo.hlsUrl,
                type: 'application/x-mpegURL'
            }
        ];

        // 创建播放器
        this.currentPlayer = videojs(videoElement, {
            controls: true,
            fluid: true,
            responsive: true,
            html5: {
                hls: {
                    withCredentials: false,
                    overrideNative: true
                }
            },
            sources: sources
        });

        this.currentPlayer.ready(() => {
            console.log('📺 播放器准备就绪');
            
            this.currentPlayer.play().then(() => {
                console.log('✅ 开始播放');
                self.updateStreamStatus(`正在播放: ${streamInfo.name}`, 'success');
                liveStreamService.setCurrentStream(streamKey);
            }).catch(e => {
                console.error('播放失败:', e);
                self.updateStreamStatus(`播放失败: ${e.message}`, 'error');
            });
        });

        this.currentPlayer.on('error', function() {
            console.error('播放器错误');
            self.updateStreamStatus('播放错误，请检查网络连接或流状态', 'error');
        });

        this.currentPlayer.on('waiting', function() {
            self.updateStreamStatus('缓冲中...', 'loading');
        });

        this.currentPlayer.on('playing', function() {
            self.updateStreamStatus(`正在播放: ${streamInfo.name}`, 'success');
        });
    },

    /**
     * 使用原生video元素播放
     */
    playWithNativeVideo: function(videoElement, streamInfo, streamKey) {
        const self = this;
        
        videoElement.src = streamInfo.hlsUrl;
        
        videoElement.addEventListener('loadstart', function() {
            console.log('📺 开始加载');
        });
        
        videoElement.addEventListener('loadeddata', function() {
            console.log('✅ 数据加载完成');
            self.updateStreamStatus(`正在播放: ${streamInfo.name}`, 'success');
            liveStreamService.setCurrentStream(streamKey);
        });
        
        videoElement.addEventListener('error', function(e) {
            console.error('播放错误:', e);
            self.updateStreamStatus('播放失败，请检查网络连接', 'error');
        });
        
        videoElement.addEventListener('waiting', function() {
            self.updateStreamStatus('缓冲中...', 'loading');
        });
        
        videoElement.load();
        videoElement.play().catch(e => {
            console.error('自动播放失败:', e);
            self.updateStreamStatus('播放失败，请手动点击播放', 'warning');
        });
    },

    /**
     * 停止播放
     */
    stopStream: function() {
        console.log('⏹️ 停止播放');
        
        if (this.currentPlayer) {
            this.currentPlayer.dispose();
            this.currentPlayer = null;
        }
        
        const videoElement = $('#streamVideo')[0];
        if (videoElement) {
            videoElement.pause();
            videoElement.src = '';
        }
        
        liveStreamService.clearCurrentStream();
        this.resetStreamSelection();
        this.updateStreamStatus('已停止播放');
    },

    /**
     * 切换全屏
     */
    toggleFullscreen: function() {
        const videoElement = $('#streamVideo')[0];
        if (!document.fullscreenElement) {
            if (videoElement.requestFullscreen) {
                videoElement.requestFullscreen();
            }
        } else {
            if (document.exitFullscreen) {
                document.exitFullscreen();
            }
        }
    },

    /**
     * 更新流状态显示
     */
    updateStreamStatus: function(message, type = 'info') {
        const statusElement = $('#streamStatus');
        statusElement.removeClass('success error warning loading info').addClass(type);
        statusElement.text(message);
    },

    /**
     * 获取模态框HTML
     */
    getModalHtml: function() {
        const streamSources = liveStreamService.getStreamSources();
        
        let streamOptionsHtml = '';
        Object.keys(streamSources).forEach(key => {
            const stream = streamSources[key];
            streamOptionsHtml += `
                <div class="stream-option" data-stream="${key}">
                    <div class="stream-icon">${stream.icon}</div>
                    <div class="stream-name">${stream.name}</div>
                </div>
            `;
        });

        return `
            <div id="liveStreamModal" class="modal">
                <div class="modal-content live-modal-content">
                    <div class="modal-header">
                        <h2>🎥 实时画面直播</h2>
                        <span class="close-live-modal">&times;</span>
                    </div>
                    
                    <div class="modal-body">
                        <!-- 直播源选择 -->
                        <div class="stream-selector">
                            <h3>选择直播源：</h3>
                            <div class="stream-options">
                                ${streamOptionsHtml}
                            </div>
                        </div>
                        
                        <!-- 当前播放信息 -->
                        <div class="stream-info">
                            <div class="info-item">
                                <span>当前播放：</span>
                                <span id="currentStreamName">未选择</span>
                            </div>
                            <div class="info-item">
                                <span>状态：</span>
                                <span id="streamStatus" class="status-text info">请选择一个直播源</span>
                            </div>
                        </div>
                        
                        <!-- 视频播放区域 -->
                        <div class="video-container">
                            <div id="streamPlaceholder" class="stream-placeholder">
                                <div class="placeholder-content">
                                    <div class="placeholder-icon">📺</div>
                                    <div class="placeholder-text">请选择直播源开始观看</div>
                                </div>
                            </div>
                            
                            <video id="streamVideo" 
                                   class="video-js vjs-default-skin"
                                   controls 
                                   preload="auto"
                                   data-setup='{}'
                                   style="display: none;">
                                <p>您的浏览器不支持视频播放</p>
                            </video>
                        </div>
                        
                        <!-- 控制按钮 -->
                        <div class="stream-controls">
                            <button id="stopStreamBtn" class="control-btn stop-btn">⏹️ 停止播放</button>
                            <button id="fullscreenBtn" class="control-btn">🔍 全屏</button>
                        </div>
                    </div>
                </div>
            </div>
            
            <style>
                .live-modal-content {
                    width: 90%;
                    max-width: 1000px;
                    height: 80vh;
                    max-height: 800px;
                }
                
                .stream-selector {
                    margin-bottom: 20px;
                }
                
                .stream-selector h3 {
                    margin: 0 0 15px 0;
                    color: #333;
                }
                
                .stream-options {
                    display: flex;
                    gap: 15px;
                    flex-wrap: wrap;
                }
                
                .stream-option {
                    flex: 1;
                    min-width: 150px;
                    padding: 15px;
                    background: #f8f9fa;
                    border: 2px solid #dee2e6;
                    border-radius: 8px;
                    cursor: pointer;
                    text-align: center;
                    transition: all 0.3s ease;
                }
                
                .stream-option:hover {
                    background: #e9ecef;
                    border-color: #2196F3;
                }
                
                .stream-option.selected {
                    background: #e3f2fd;
                    border-color: #2196F3;
                    box-shadow: 0 0 10px rgba(33, 150, 243, 0.3);
                }
                
                .stream-icon {
                    font-size: 32px;
                    margin-bottom: 8px;
                }
                
                .stream-name {
                    font-weight: 600;
                    color: #333;
                }
                
                .stream-info {
                    display: flex;
                    gap: 30px;
                    margin-bottom: 20px;
                    padding: 10px;
                    background: #f8f9fa;
                    border-radius: 6px;
                }
                
                .info-item {
                    display: flex;
                    gap: 8px;
                }
                
                .info-item span:first-child {
                    font-weight: 600;
                    color: #666;
                }
                
                .status-text {
                    padding: 2px 8px;
                    border-radius: 4px;
                    font-size: 14px;
                }
                
                .status-text.success {
                    background: #d4edda;
                    color: #155724;
                }
                
                .status-text.error {
                    background: #f8d7da;
                    color: #721c24;
                }
                
                .status-text.warning {
                    background: #fff3cd;
                    color: #856404;
                }
                
                .status-text.loading {
                    background: #cce5ff;
                    color: #004085;
                }
                
                .status-text.info {
                    background: #d1ecf1;
                    color: #0c5460;
                }
                
                .video-container {
                    width: 100%;
                    height: 400px;
                    background: #000;
                    border-radius: 8px;
                    overflow: hidden;
                    position: relative;
                    margin-bottom: 15px;
                }
                
                .stream-placeholder {
                    width: 100%;
                    height: 100%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    background: #f8f9fa;
                }
                
                .placeholder-content {
                    text-align: center;
                    color: #6c757d;
                }
                
                .placeholder-icon {
                    font-size: 64px;
                    margin-bottom: 10px;
                }
                
                .placeholder-text {
                    font-size: 18px;
                    font-weight: 500;
                }
                
                #streamVideo {
                    width: 100%;
                    height: 100%;
                    object-fit: contain;
                }
                
                .stream-controls {
                    display: flex;
                    gap: 10px;
                    justify-content: center;
                }
                
                .control-btn {
                    padding: 8px 16px;
                    border: none;
                    border-radius: 6px;
                    cursor: pointer;
                    font-size: 14px;
                    font-weight: 600;
                    transition: all 0.3s ease;
                }
                
                .control-btn:hover {
                    transform: translateY(-1px);
                    box-shadow: 0 2px 8px rgba(0,0,0,0.2);
                }
                
                .stop-btn {
                    background: #dc3545;
                    color: white;
                }
                
                .stop-btn:hover {
                    background: #c82333;
                }
                
                .control-btn:not(.stop-btn) {
                    background: #2196F3;
                    color: white;
                }
                
                .control-btn:not(.stop-btn):hover {
                    background: #1976D2;
                }
            </style>
        `;
    }
};

// 页面加载完成后初始化
$(document).ready(function() {
    // 延迟初始化，确保其他模块加载完成
    setTimeout(() => {
        liveStreamUI.init();
    }, 500);
});

// 全局暴露
window.liveStreamUI = liveStreamUI;