// ODM处理相关功能
console.log('ODM模块已加载');

// ODM处理函数
function processODM(folderName) {
    console.log('开始ODM处理:', folderName);
    
    // 发送处理请求
    return $.ajax({
        url: 'http://localhost:8080/odm',
        type: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            folder_name: folderName
        }),
        success: function(response) {
            console.log('ODM处理请求成功:', response);
            return response;
        },
        error: function(xhr, status, error) {
            console.error('ODM处理请求失败:', error);
            return { status: 'error', message: error };
        }
    });
}

// 初始化ODM相关功能
document.addEventListener('DOMContentLoaded', function() {
    // ODM处理按钮点击事件
    const odmProcessBtn = document.getElementById('odmProcessBtn');
    if (odmProcessBtn) {
        odmProcessBtn.addEventListener('click', function() {
            console.log('点击了ODM处理按钮');
            
            // 显示ODM模态框
            const odmModal = document.getElementById('odmModal');
            if (odmModal) {
                odmModal.style.display = 'block';
            }
        });
    }
    
    // 关闭ODM模态框按钮点击事件
    const closeOdmModal = document.getElementsByClassName('close-odm-modal')[0];
    if (closeOdmModal) {
        closeOdmModal.addEventListener('click', function() {
            const odmModal = document.getElementById('odmModal');
            if (odmModal) {
                odmModal.style.display = 'none';
            }
        });
    }
}); 