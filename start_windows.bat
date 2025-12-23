@echo off
chcp 65001 >nul
echo ========================================
echo 无人机航线规划系统 - Windows启动脚本
echo ========================================
echo.

echo [1/3] 启动后端服务 (8080端口)...
start "后端服务" cmd /k "cd /d "%~dp0DJ_Dock2" && if exist venv\Scripts\activate.bat (venv\Scripts\activate.bat) && python app.py"

echo [2/3] 等待后端启动...
timeout /t 5 /nobreak >nul

echo [3/3] 启动前端服务 (8888端口)...
start "前端服务" cmd /k "cd /d "%~dp0dida_map(1)\dida_map(1) - 副本" && python frontend_server.py"

echo.
echo ========================================
echo ✅ 系统启动完成！
echo ========================================
echo.
echo 📱 前端访问: http://localhost:8888
echo 🔧 后端API: http://localhost:8080
echo 📺 直播流: http://localhost:8889/drone/
echo.
echo 💡 提示: 关闭此窗口不会停止服务
echo    请关闭对应的服务窗口来停止服务
echo.
pause