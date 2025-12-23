// jQuery最小实现
console.log('jQuery库已加载');

// 创建一个简单的jQuery实现
window.$ = window.jQuery = function(selector) {
    // 简单的选择器实现
    const elements = typeof selector === 'string' 
        ? document.querySelectorAll(selector)
        : [selector];
    
    // 返回jQuery对象
    return {
        // 基本DOM操作
        html: function(content) {
            if (content === undefined) {
                return elements[0] ? elements[0].innerHTML : '';
            }
            elements.forEach(el => {
                if (el) el.innerHTML = content;
            });
            return this;
        },
        text: function(content) {
            if (content === undefined) {
                return elements[0] ? elements[0].textContent : '';
            }
            elements.forEach(el => {
                if (el) el.textContent = content;
            });
            return this;
        },
        show: function() {
            elements.forEach(el => {
                if (el) el.style.display = '';
            });
            return this;
        },
        hide: function() {
            elements.forEach(el => {
                if (el) el.style.display = 'none';
            });
            return this;
        },
        
        // 事件处理
        on: function(event, callback) {
            elements.forEach(el => {
                if (el) el.addEventListener(event, callback);
            });
            return this;
        },
        click: function(callback) {
            return this.on('click', callback);
        },
        
        // AJAX实现
        ajax: function(options) {
            console.log('发送AJAX请求:', options);
            return new Promise((resolve, reject) => {
                setTimeout(() => {
                    // 模拟响应
                    if (options.url.includes('route/list')) {
                        resolve({
                            code: 0,
                            message: '成功',
                            data: {
                                list: [
                                    {
                                        id: 'wayline_001',
                                        name: '测试航线1',
                                        created_at: '2024-01-01T00:00:00Z'
                                    }
                                ]
                            }
                        });
                    } else {
                        resolve({
                            status: 'success',
                            message: '操作成功'
                        });
                    }
                }, 500);
            });
        }
    };
};

// 添加全局方法
$.ajax = function(options) {
    return $(document).ajax(options);
}; 