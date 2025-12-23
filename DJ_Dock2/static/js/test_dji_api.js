// DJI API测试脚本

// 正确的认证信息
const projectUuid = "8c9a5b17-c614-422b-a823-0cfdd30e495e";
const userToken = "eyJhbGciOiJIUzUxMiIsImNyaXQiOlsidHlwIiwiYWxnIiwia2lkIl0sImtpZCI6IjhiZmRiZmRkLWM4OGYtNGE5Yi04NzI3LWQ0ZGYzYWE5OTJlOSIsInR5cCI6IkpXVCJ9.eyJhY2NvdW50IjoiMTgyODg1ODg4NDgiLCJleHAiOjIwNjM4NTkzODksIm5iZiI6MTc0ODMyNjU4OSwib3JnYW5pemF0aW9uX3V1aWQiOiI5N2M2OGYyMy02ZjgzLTQwOTMtOGUwZi0zMWU4YmUxZGUxODgiLCJwcm9qZWN0X3V1aWQiOiIiLCJzdWIiOiJmaDIiLCJ1c2VyX2lkIjoiMTg1MzQ2MzIwNTY2NjYzNTc3NiJ9.MhDbWvISxZ9BEjKIREka2InNk85RUsE4nORoUjRT89zBhxKcxZDj2sQm9n03RccGPsNKSPd3Od1YgFJsqSggFw";

// 测试按钮绑定函数
function setupTestButtons() {
  const container = document.querySelector('.container');
  
  if (container) {
    // 创建测试区域
    const testSection = document.createElement('div');
    testSection.className = 'feature-section';
    testSection.innerHTML = `
      <h2 class="feature-title">DJI API 测试</h2>
      <div class="button-group">
        <button id="testDjiApiBtn" class="btn btn-primary">测试DJI API连接</button>
        <button id="testWaylineListBtn" class="btn btn-primary">获取航线列表</button>
      </div>
      <div id="testResult" style="margin-top: 20px; padding: 10px; border: 1px solid #ddd; border-radius: 5px; display: none;">
        <h3>测试结果</h3>
        <pre id="testResultContent" style="background: #f9f9f9; padding: 10px; border-radius: 3px; overflow: auto;"></pre>
      </div>
    `;
    
    container.appendChild(testSection);
    
    // 绑定测试按钮事件
    document.getElementById('testDjiApiBtn').addEventListener('click', testDjiApiConnection);
    document.getElementById('testWaylineListBtn').addEventListener('click', testWaylineList);
  }
}

// 测试DJI API连接
function testDjiApiConnection() {
  const resultArea = document.getElementById('testResult');
  const resultContent = document.getElementById('testResultContent');
  
  resultArea.style.display = 'block';
  resultContent.textContent = '正在测试DJI API连接...';
  
  // 构建测试URL
  const testUrl = `/api/route/test?projectUuid=${projectUuid}&userToken=${userToken}`;
  
  // 发送请求
  fetch(testUrl)
    .then(response => response.json())
    .then(data => {
      resultContent.textContent = JSON.stringify(data, null, 2);
    })
    .catch(error => {
      resultContent.textContent = `请求失败: ${error.message}`;
    });
}

// 测试获取航线列表
function testWaylineList() {
  const resultArea = document.getElementById('testResult');
  const resultContent = document.getElementById('testResultContent');
  
  resultArea.style.display = 'block';
  resultContent.textContent = '正在获取航线列表...';
  
  // 构建API URL，使用正确的值
  const apiUrl = `/api/route/list?projectUuid=${projectUuid}&userToken=${userToken}`;
  
  // 发送请求
  fetch(apiUrl)
    .then(response => response.json())
    .then(data => {
      resultContent.textContent = JSON.stringify(data, null, 2);
    })
    .catch(error => {
      resultContent.textContent = `请求失败: ${error.message}`;
    });
}

// 当页面加载完成后初始化测试按钮
document.addEventListener('DOMContentLoaded', setupTestButtons); 