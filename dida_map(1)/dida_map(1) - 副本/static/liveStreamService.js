// 🎥 直播服务模块
console.log('直播服务模块已加载');

const liveStreamService = {
    // 后端API配置
    apiBaseUrl: 'http://localhost:8080',
    
    // 直播源配置（本地缓存）
    streamSources: {
        'jichang': {
            name: '机场实时画面',
            rtmpUrl: 'rtmp://120.53.234.253:1935/live/jichang',
            hlsUrl: 'http://120.53.234.253:8080/live/jichang.m3u8',
            icon: '🏢'
        },
        'wurenjiguang': {
            name: '无人机广角画面',
            rtmpUrl: 'rtmp://120.53.234.253:1935/live/wurenjiguang', 
            hlsUrl: 'http://120.53.234.253:8080/live/wurenjiguang.m3u8',
            icon: '🚁'
        },
        'wurenjibianjiao': {
            name: '无人机变焦画面',
            rtmpUrl: 'rtmp://120.53.234.253:1935/live/wurenjibianjiao',
            hlsUrl: 'http://120.53.234.253:8080/live/wurenjibianjiao.m3u8', 
            icon: '🔍'
        }
    },

    // 当前播放的流
    currentStream: null,

    /**
     * 获取所有直播源
     * @returns {object} 直播源配置
     */
    getStreamSources: function() {
        return this.streamSources;
    },

    /**
     * 获取指定直播源信息
     * @param {string} streamKey - 流密钥
     * @returns {object} 直播源信息
     */
    getStreamInfo: function(streamKey) {
        return this.streamSources[streamKey] || null;
    },

    /**
     * 检测流是否可用
     * @param {string} streamKey - 流密钥
     * @returns {Promise} 检测结果
     */
    checkStreamAvailability: function(streamKey) {
        console.log(`🔍 检测流可用性: ${streamKey}`);
        
        return new Promise((resolve) => {
            const streamInfo = this.getStreamInfo(streamKey);
            if (!streamInfo) {
                resolve({ available: false, error: '流配置不存在' });
                return;
            }

            // 尝试检测HLS流
            const video = document.createElement('video');
            video.style.display = 'none';
            document.body.appendChild(video);

            let timeoutId = setTimeout(() => {
                document.body.removeChild(video);
                resolve({ 
                    available: false, 
                    error: '连接超时',
                    streamKey: streamKey,
                    streamInfo: streamInfo
                });
            }, 5000);

            video.addEventListener('loadstart', function() {
                clearTimeout(timeoutId);
                document.body.removeChild(video);
                resolve({ 
                    available: true, 
                    streamKey: streamKey,
                    streamInfo: streamInfo
                });
            });

            video.addEventListener('error', function() {
                clearTimeout(timeoutId);
                document.body.removeChild(video);
                // 即使检测失败，仍然尝试播放（可能是检测方式问题）
                resolve({ 
                    available: true, 
                    warning: '预检测失败，但仍可尝试播放',
                    streamKey: streamKey,
                    streamInfo: streamInfo
                });
            });

            // 尝试加载HLS流
            video.src = streamInfo.hlsUrl;
            video.load();
        });
    },

    /**
     * 记录当前播放的流
     * @param {string} streamKey - 流密钥
     */
    setCurrentStream: function(streamKey) {
        this.currentStream = streamKey;
        console.log(`📺 当前播放流: ${streamKey}`);
    },

    /**
     * 获取当前播放的流
     * @returns {string} 当前流密钥
     */
    getCurrentStream: function() {
        return this.currentStream;
    },

    /**
     * 清除当前流
     */
    clearCurrentStream: function() {
        this.currentStream = null;
        console.log('⏹️ 清除当前播放流');
    },

    /**
     * 从后端获取直播源信息
     * @returns {Promise} 直播源数据
     */
    fetchStreamSourcesFromAPI: function() {
        console.log('🌐 从后端获取直播源信息');
        
        return new Promise((resolve, reject) => {
            $.ajax({
                url: `${this.apiBaseUrl}/api/live/sources`,
                type: 'GET',
                timeout: 10000,
                success: function(response) {
                    console.log('✅ 获取直播源成功:', response);
                    if (response.code === 0 && response.data) {
                        resolve(response.data);
                    } else {
                        reject(new Error(response.message || '获取直播源失败'));
                    }
                },
                error: function(xhr, status, error) {
                    console.warn('⚠️ 后端API不可用，使用本地配置:', error);
                    // 后端不可用时使用本地配置
                    resolve({
                        sources: this.streamSources,
                        total: Object.keys(this.streamSources).length,
                        server_info: {
                            rtmp_server: "120.53.234.253:1935",
                            hls_server: "120.53.234.253:8080", 
                            application: "live"
                        }
                    });
                }.bind(this)
            });
        });
    },

    /**
     * 检查指定流的状态（通过后端API）
     * @param {string} streamKey - 流密钥
     * @returns {Promise} 流状态
     */
    checkStreamStatusViaAPI: function(streamKey) {
        console.log(`🔍 通过API检查流状态: ${streamKey}`);
        
        return new Promise((resolve, reject) => {
            $.ajax({
                url: `${this.apiBaseUrl}/api/live/status/${streamKey}`,
                type: 'GET',
                timeout: 8000,
                success: function(response) {
                    console.log(`📊 流 ${streamKey} 状态:`, response);
                    if (response.code === 0 && response.data) {
                        resolve(response.data);
                    } else {
                        reject(new Error(response.message || '获取流状态失败'));
                    }
                },
                error: function(xhr, status, error) {
                    console.warn(`⚠️ API检查失败，使用本地检查: ${error}`);
                    // API失败时使用本地检查
                    this.checkStreamAvailability(streamKey).then(resolve).catch(reject);
                }.bind(this)
            });
        });
    },

    /**
     * 批量检查所有流状态
     * @returns {Promise} 所有流的状态
     */
    checkAllStreamsStatus: function() {
        console.log('🔍 批量检查所有流状态');
        
        return new Promise((resolve, reject) => {
            $.ajax({
                url: `${this.apiBaseUrl}/api/live/control`,
                type: 'POST',
                contentType: 'application/json',
                data: JSON.stringify({
                    action: 'status_check'
                }),
                timeout: 15000,
                success: function(response) {
                    console.log('📊 所有流状态:', response);
                    if (response.code === 0 && response.data) {
                        resolve(response.data);
                    } else {
                        reject(new Error(response.message || '批量检查失败'));
                    }
                },
                error: function(xhr, status, error) {
                    console.warn('⚠️ 批量检查API失败，使用本地检查:', error);
                    // API失败时逐个本地检查
                    this._checkAllStreamsLocally().then(resolve).catch(reject);
                }.bind(this)
            });
        });
    },

    /**
     * 本地逐个检查所有流
     * @returns {Promise} 所有流的状态
     */
    _checkAllStreamsLocally: function() {
        const promises = Object.keys(this.streamSources).map(streamKey => {
            return this.checkStreamAvailability(streamKey).then(result => {
                return { [streamKey]: result };
            });
        });
        
        return Promise.all(promises).then(results => {
            const allStatus = {};
            results.forEach(result => {
                Object.assign(allStatus, result);
            });
            return { all_streams: allStatus };
        });
    }
};

// 全局暴露服务
window.liveStreamService = liveStreamService;