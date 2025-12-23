// 🎥 WebRTC直播播放器
console.log('✅ WebRTC播放器模块已加载');

const webrtcPlayer = {
    config: {
        webrtcUrl: 'http://localhost:8889/drone/',  // 默认值,会从API更新
        defaultWidth: 400,
        defaultHeight: 300
    },
    
    // 从后端API加载配置
    async loadConfig() {
        try {
            const response = await fetch('http://localhost:8080/api/config');
            const result = await response.json();
            if (result.success && result.data.live_stream) {
                this.config.webrtcUrl = result.data.live_stream.webrtc_url;
                console.log('✅ [WebRTC] 配置已加载:', this.config.webrtcUrl);
            }
        } catch (error) {
            console.warn('⚠️ [WebRTC] 加载配置失败,使用默认值:', error);
        }
    },

    elements: {
        container: null,
        iframe: null
    },

    init: async function() {
        console.log('🎬 [WebRTC] 开始初始化播放器');
        // 先加载配置
        await this.loadConfig();
        console.log('🔗 [WebRTC] 目标URL:', this.config.webrtcUrl);
        this.createPlayerUI();
        this.bindEvents();
        this.checkMediaMTX();
    },

    checkMediaMTX: function() {
        console.log('🔍 [WebRTC] 检查MediaMTX服务器状态...');
        console.log('🔗 [WebRTC] 检查URL:', this.config.webrtcUrl);
        fetch(this.config.webrtcUrl)
            .then(response => {
                console.log('✅ [WebRTC] MediaMTX响应状态:', response.status);
                if (response.ok) {
                    console.log('✅ [WebRTC] MediaMTX服务器正常');
                } else {
                    console.warn('⚠️ [WebRTC] MediaMTX响应异常:', response.statusText);
                }
            })
            .catch(error => {
                console.error('❌ [WebRTC] 无法连接到MediaMTX:', error);
                console.error('💡 [WebRTC] 请确保MediaMTX正在运行并监听8889端口');
            });
    },

    createPlayerUI: function() {
        console.log('🎨 [WebRTC] 创建播放器UI...');
        const playerHTML = `
            <div id="webrtcPlayerContainer">
                <div class="player-header">
                    <span class="player-title">📹 无人机实时画面 (WebRTC)</span>
                    <div class="player-controls">
                        <button id="webrtcFullscreenBtn" title="全屏">⛶</button>
                        <button id="webrtcMinimizeBtn" title="最小化">−</button>
                    </div>
                </div>
                <div id="webrtcStatusDiv" style="
                    position: absolute;
                    top: 40px;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    background: #f5f5f5;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    z-index: 1;
                "></div>
                <iframe
                    id="webrtcIframe"
                    src="${this.config.webrtcUrl}"
                    allow="camera;microphone;autoplay"
                    allowfullscreen
                    style="position: relative; z-index: 2;">
                </iframe>
            </div>
        `;

        document.body.insertAdjacentHTML('beforeend', playerHTML);
        this.elements.container = document.getElementById('webrtcPlayerContainer');
        this.elements.iframe = document.getElementById('webrtcIframe');
        this.elements.statusDiv = document.getElementById('webrtcStatusDiv');
        
        console.log('✅ [WebRTC] 播放器UI已创建');
        console.log('📺 [WebRTC] iframe元素:', this.elements.iframe);
        console.log('📊 [WebRTC] 状态显示元素:', this.elements.statusDiv);
        
        // 监听iframe加载事件
        this.elements.iframe.addEventListener('load', () => {
            console.log('✅ [WebRTC] iframe加载完成');
        });
        
        this.elements.iframe.addEventListener('error', (e) => {
            console.error('❌ [WebRTC] iframe加载错误:', e);
        });
    },

    bindEvents: function() {
        const self = this;

        // 全屏按钮
        const fullscreenBtn = document.getElementById('webrtcFullscreenBtn');
        if (fullscreenBtn) {
            fullscreenBtn.addEventListener('click', () => self.toggleFullscreen());
        }

        // 最小化按钮
        const minimizeBtn = document.getElementById('webrtcMinimizeBtn');
        if (minimizeBtn) {
            minimizeBtn.addEventListener('click', () => self.minimize());
        }

        // 拖拽功能
        this.initDragging();
    },

    initDragging: function() {
        const self = this;
        let isDragging = false;
        let startX, startY, startLeft, startTop;

        const header = document.querySelector('#webrtcPlayerContainer .player-header');
        if (!header) return;

        header.addEventListener('mousedown', function(e) {
            if (e.target.closest('.player-controls')) return;

            isDragging = true;
            startX = e.clientX;
            startY = e.clientY;
            
            const rect = self.elements.container.getBoundingClientRect();
            startLeft = rect.left;
            startTop = rect.top;

            e.preventDefault();
        });

        document.addEventListener('mousemove', function(e) {
            if (!isDragging) return;

            const deltaX = e.clientX - startX;
            const deltaY = e.clientY - startY;

            self.elements.container.style.left = (startLeft + deltaX) + 'px';
            self.elements.container.style.top = (startTop + deltaY) + 'px';
            self.elements.container.style.bottom = 'auto';
        });

        document.addEventListener('mouseup', function() {
            isDragging = false;
        });
    },

    toggleFullscreen: function() {
        const container = this.elements.container;
        
        if (!document.fullscreenElement) {
            if (container.requestFullscreen) {
                container.requestFullscreen();
            } else if (container.webkitRequestFullscreen) {
                container.webkitRequestFullscreen();
            }
        } else {
            if (document.exitFullscreen) {
                document.exitFullscreen();
            } else if (document.webkitExitFullscreen) {
                document.webkitExitFullscreen();
            }
        }
    },

    minimize: function() {
        console.log('📦 [WebRTC] 最小化播放器');
        this.elements.container.style.display = 'none';
        
        // 显示"打开直播"按钮
        const openLiveBtn = document.getElementById('openLiveBtn');
        if (openLiveBtn) {
            openLiveBtn.style.display = 'block';
            console.log('✅ [WebRTC] 已显示"打开直播"按钮');
        }
    },

    show: function() {
        console.log('👁️ [WebRTC] 显示播放器');
        if (this.elements.container) {
            this.elements.container.style.display = 'flex';
            console.log('✅ [WebRTC] 播放器已显示');
            
            // 隐藏"打开直播"按钮
            const openLiveBtn = document.getElementById('openLiveBtn');
            if (openLiveBtn) {
                openLiveBtn.style.display = 'none';
                console.log('✅ [WebRTC] 已隐藏"打开直播"按钮');
            }
        } else {
            console.error('❌ [WebRTC] 容器元素不存在');
        }
    }
};

// 页面加载完成后初始化
console.log('📄 [WebRTC] 文档状态:', document.readyState);

if (document.readyState === 'loading') {
    console.log('⏳ [WebRTC] 等待DOM加载...');
    document.addEventListener('DOMContentLoaded', function() {
        console.log('✅ [WebRTC] DOM已加载，1秒后初始化播放器');
        setTimeout(() => {
            webrtcPlayer.init();
            webrtcPlayer.show();
        }, 1000);
    });
} else {
    console.log('✅ [WebRTC] DOM已就绪，1秒后初始化播放器');
    setTimeout(() => {
        webrtcPlayer.init();
        webrtcPlayer.show();
    }, 1000);
}

// 全局暴露
window.webrtcPlayer = webrtcPlayer;