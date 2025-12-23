// 文件上传相关功能
console.log('文件上传模块已加载');

// 文件上传处理
function handleFileUpload(file) {
    console.log('处理文件上传:', file.name);
    
    // 创建FormData对象
    const formData = new FormData();
    formData.append('file', file);
    formData.append('new_name', file.name);
    
    // 发送上传请求
    return $.ajax({
        url: 'http://localhost:8080/upload',
        type: 'POST',
        data: formData,
        processData: false,
        contentType: false,
        success: function(response) {
            console.log('文件上传成功:', response);
            return response;
        },
        error: function(xhr, status, error) {
            console.error('文件上传失败:', error);
            return { status: 'error', message: error };
        }
    });
}

// 文件夹上传处理
function handleFolderUpload(files, folderName) {
    console.log('处理文件夹上传:', folderName, '文件数量:', files.length);
    
    // 创建FormData对象
    const formData = new FormData();
    formData.append('folder_name', folderName);
    
    // 添加所有文件
    for (let i = 0; i < files.length; i++) {
        formData.append('files', files[i]);
    }
    
    // 发送上传请求
    return $.ajax({
        url: 'http://localhost:8080/upload_folder',
        type: 'POST',
        data: formData,
        processData: false,
        contentType: false,
        success: function(response) {
            console.log('文件夹上传成功:', response);
            return response;
        },
        error: function(xhr, status, error) {
            console.error('文件夹上传失败:', error);
            return { status: 'error', message: error };
        }
    });
}

// 初始化文件上传监听器
document.addEventListener('DOMContentLoaded', function() {
    // 文件输入框变化事件
    const fileInput = document.getElementById('fileInput');
    if (fileInput) {
        fileInput.addEventListener('change', function(event) {
            if (event.target.files.length > 0) {
                const file = event.target.files[0];
                console.log('选择了文件:', file.name);
            }
        });
    }
    
    // 文件夹输入框变化事件
    const folderInput = document.getElementById('folderInput');
    if (folderInput) {
        folderInput.addEventListener('change', function(event) {
            if (event.target.files.length > 0) {
                console.log('选择了文件夹，包含文件数量:', event.target.files.length);
            }
        });
    }
}); 