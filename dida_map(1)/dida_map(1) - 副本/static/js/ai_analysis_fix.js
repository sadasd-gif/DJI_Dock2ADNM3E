// AI分析修复相关功能
console.log('AI分析修复模块已加载');

// 创建js目录
document.addEventListener('DOMContentLoaded', function() {
    console.log('应用AI分析修复');
    
    // 添加开始分析功能
    window.AiAnalysisService = window.AiAnalysisService || {};
    
    // 添加开始分析方法
    window.AiAnalysisService.startAnalysis = function() {
        console.log('开始AI分析');
        
        // 检查是否选择了图片
        if (!this.beforeImage || !this.afterImage) {
            alert('请先选择前时相和后时相图像');
            return;
        }
        
        // 获取任务名称
        const taskName = document.getElementById('aiTaskName').value || '变化分析任务';
        
        // 隐藏分析模态框，显示结果模态框
        this.hideAnalysisModal();
        this.showResultModal();
        
        // 显示加载中状态
        document.getElementById('aiResultContent').innerHTML = `
            <div style="margin: 20px 0; text-align: center;">
                <div class="loader"></div>
                <p>正在分析中，请稍候...</p>
            </div>
        `;
        
        // 模拟分析过程
        setTimeout(() => {
            // 显示分析结果
            document.getElementById('aiResultContent').innerHTML = `
                <div style="margin: 20px 0; text-align: center;">
                    <h4>任务状态: <span class="status-completed">已完成</span></h4>
                    <div class="progress-bar" style="width: 100%; height: 20px; background-color: #f3f3f3; border-radius: 10px; overflow: hidden; margin: 15px auto; max-width: 400px;">
                        <div class="progress-fill" style="width: 100%; height: 100%; background-color: #4CAF50;"></div>
                    </div>
                    <p>100% - 分析完成</p>
                </div>
            `;
            
            // 显示结果详情
            document.getElementById('aiResultDetails').style.display = 'block';
            
            // 显示分析统计数据
            document.getElementById('analysisStats').innerHTML = `
                <div style="padding: 15px; background-color: #f5f7fa; border-radius: 8px; margin-bottom: 15px;">
                    <h4 style="margin-top: 0; color: #333;">变化分析结果</h4>
                    <div style="margin: 10px 0;">
                        <strong>变化类别：</strong> 
                        <span class="status-processing" style="display: inline-block; padding: 4px 8px; border-radius: 4px; background-color: rgba(0,0,0,0.05);">
                            新建房屋
                        </span>
                    </div>
                    <div style="margin: 10px 0;">
                        <strong>分析原因：</strong>
                        <p style="margin: 5px 0 0 0; line-height: 1.5; color: #555;">通过对比前后时相图像，发现区域内新增了建筑物结构，这表明有新建房屋活动。</p>
                    </div>
                </div>
            `;
        }, 2000);
    };
}); 