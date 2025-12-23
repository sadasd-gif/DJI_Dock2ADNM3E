/**
 * 航线信息下载助手
 * 用于生成Excel和PNG路线图
 */

class RouteDownloadHelper {
    constructor() {
        this.ensureLibraries();
    }

    /**
     * 确保所需的库已加载
     */
    ensureLibraries() {
        // 检查xlsx库
        if (typeof XLSX === 'undefined') {
            console.log('Loading SheetJS library...');
            const script = document.createElement('script');
            script.src = 'https://cdn.sheetjs.com/xlsx-0.20.1/package/dist/xlsx.full.min.js';
            document.head.appendChild(script);
        }

        // 检查JSZip库
        if (typeof JSZip === 'undefined') {
            console.log('Loading JSZip library...');
            const script = document.createElement('script');
            script.src = 'https://cdnjs.cloudflare.com/ajax/libs/jszip/3.10.1/jszip.min.js';
            document.head.appendChild(script);
        }
    }

    /**
     * 等待库加载完成
     */
    async waitForLibraries() {
        let attempts = 0;
        while ((typeof XLSX === 'undefined' || typeof JSZip === 'undefined') && attempts < 50) {
            await new Promise(resolve => setTimeout(resolve, 100));
            attempts++;
        }

        if (typeof XLSX === 'undefined' || typeof JSZip === 'undefined') {
            throw new Error('Failed to load required libraries');
        }
    }

    /**
     * 生成Excel文件
     * @param {Array} waypoints - 航点数据
     * @param {String} routeName - 航线名称
     * @returns {Blob} Excel文件Blob
     */
    generateExcel(waypoints, routeName) {
        console.log('生成Excel文件，航点数量:', waypoints.length);

        // 准备数据
        const data = [
            ['航点序号', '经度(Longitude)', '纬度(Latitude)', '高度(m)', '备注']
        ];

        waypoints.forEach((wp, index) => {
            data.push([
                index + 1,
                Number(wp.longitude).toFixed(7),
                Number(wp.latitude).toFixed(7),
                wp.altitude || wp.height || 'N/A',
                `航点${index + 1}`
            ]);
        });

        // 添加统计信息
        data.push([]);
        data.push(['航线名称:', routeName]);
        data.push(['航点总数:', waypoints.length]);
        data.push(['生成时间:', new Date().toLocaleString('zh-CN')]);

        // 创建工作簿
        const wb = XLSX.utils.book_new();
        const ws = XLSX.utils.aoa_to_sheet(data);

        // 设置列宽
        ws['!cols'] = [
            { wch: 12 }, // 航点序号
            { wch: 18 }, // 经度
            { wch: 18 }, // 纬度
            { wch: 12 }, // 高度
            { wch: 20 }  // 备注
        ];

        // 添加工作表
        XLSX.utils.book_append_sheet(wb, ws, '航点信息');

        // 生成Excel文件
        const wbout = XLSX.write(wb, { bookType: 'xlsx', type: 'array' });
        return new Blob([wbout], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
    }

    /**
     * 生成PNG路线图
     * @param {Array} waypoints - 航点数据
     * @param {String} routeName - 航线名称
     * @returns {Promise<Blob>} PNG文件Blob
     */
    async generateRoutePNG(waypoints, routeName) {
        console.log('生成PNG路线图，航点数量:', waypoints.length);

        return new Promise((resolve) => {
            // 创建Canvas
            const canvas = document.createElement('canvas');
            canvas.width = 1200;
            canvas.height = 900;
            const ctx = canvas.getContext('2d');

            // 设置背景色
            ctx.fillStyle = '#FFFFFF';
            ctx.fillRect(0, 0, canvas.width, canvas.height);

            // 绘制标题
            ctx.fillStyle = '#000000';
            ctx.font = 'bold 24px Arial, "Microsoft YaHei", sans-serif';
            ctx.textAlign = 'center';
            ctx.fillText(`航线路线图 - ${routeName}`, canvas.width / 2, 40);

            // 计算坐标范围
            const padding = 100;
            const plotWidth = canvas.width - 2 * padding;
            const plotHeight = canvas.height - 2 * padding - 80;

            const lons = waypoints.map(wp => wp.longitude);
            const lats = waypoints.map(wp => wp.latitude);
            let minLon = Math.min(...lons);
            let maxLon = Math.max(...lons);
            let minLat = Math.min(...lats);
            let maxLat = Math.max(...lats);

            // 添加边距
            const lonRange = maxLon - minLon || 0.001;
            const latRange = maxLat - minLat || 0.001;
            minLon -= lonRange * 0.1;
            maxLon += lonRange * 0.1;
            minLat -= latRange * 0.1;
            maxLat += latRange * 0.1;

            // 坐标转换函数
            const toPixel = (lon, lat) => {
                const x = padding + (lon - minLon) / (maxLon - minLon) * plotWidth;
                const y = padding + 80 + (maxLat - lat) / (maxLat - minLat) * plotHeight;
                return { x, y };
            };

            // 绘制网格
            ctx.strokeStyle = '#E6E6E6';
            ctx.lineWidth = 1;
            for (let i = 0; i <= 4; i++) {
                // 垂直线
                const x = padding + i * plotWidth / 4;
                ctx.beginPath();
                ctx.moveTo(x, padding + 80);
                ctx.lineTo(x, canvas.height - padding);
                ctx.stroke();

                // 水平线
                const y = padding + 80 + i * plotHeight / 4;
                ctx.beginPath();
                ctx.moveTo(padding, y);
                ctx.lineTo(canvas.width - padding, y);
                ctx.stroke();
            }

            // 绘制边框
            ctx.strokeStyle = '#000000';
            ctx.lineWidth = 2;
            ctx.strokeRect(padding, padding + 80, plotWidth, plotHeight);

            // 绘制航线（连线）
            if (waypoints.length > 1) {
                ctx.strokeStyle = '#2196F3';
                ctx.lineWidth = 3;
                ctx.beginPath();
                
                const firstPoint = toPixel(waypoints[0].longitude, waypoints[0].latitude);
                ctx.moveTo(firstPoint.x, firstPoint.y);
                
                for (let i = 1; i < waypoints.length; i++) {
                    const point = toPixel(waypoints[i].longitude, waypoints[i].latitude);
                    ctx.lineTo(point.x, point.y);
                }
                ctx.stroke();
            }

            // 绘制航点
            waypoints.forEach((wp, index) => {
                const { x, y } = toPixel(wp.longitude, wp.latitude);

                // 确定颜色
                let color;
                let radius;
                if (index === 0) {
                    color = '#4CAF50'; // 起点 - 绿色
                    radius = 8;
                } else if (index === waypoints.length - 1) {
                    color = '#F44336'; // 终点 - 红色
                    radius = 8;
                } else {
                    color = '#2196F3'; // 中间点 - 蓝色
                    radius = 6;
                }

                // 绘制圆点
                ctx.fillStyle = color;
                ctx.beginPath();
                ctx.arc(x, y, radius, 0, 2 * Math.PI);
                ctx.fill();
                ctx.strokeStyle = '#000000';
                ctx.lineWidth = 1;
                ctx.stroke();

                // 绘制航点编号（起点、终点和每5个航点）
                if (index === 0 || index === waypoints.length - 1 || index % 5 === 0) {
                    ctx.fillStyle = '#000000';
                    ctx.font = '12px Arial';
                    ctx.textAlign = 'center';
                    ctx.fillText(`P${index + 1}`, x, y - radius - 5);
                }
            });

            // 绘制图例
            const legendY = canvas.height - padding + 20;
            const legendItems = [
                { label: '起点', color: '#4CAF50' },
                { label: '航点', color: '#2196F3' },
                { label: '终点', color: '#F44336' }
            ];

            let legendX = padding;
            ctx.font = '12px Arial, "Microsoft YaHei"';
            ctx.textAlign = 'left';

            legendItems.forEach(item => {
                // 绘制圆点
                ctx.fillStyle = item.color;
                ctx.beginPath();
                ctx.arc(legendX + 5, legendY + 5, 5, 0, 2 * Math.PI);
                ctx.fill();
                ctx.strokeStyle = '#000000';
                ctx.lineWidth = 1;
                ctx.stroke();

                // 绘制文字
                ctx.fillStyle = '#000000';
                ctx.fillText(item.label, legendX + 20, legendY + 10);
                legendX += 100;
            });

            // 添加统计信息
            ctx.fillStyle = '#000000';
            ctx.font = '12px Arial';
            ctx.textAlign = 'right';
            ctx.fillText(`航点总数: ${waypoints.length}`, canvas.width - padding, legendY + 10);

            // 转换为Blob
            canvas.toBlob((blob) => {
                resolve(blob);
            }, 'image/png');
        });
    }

    /**
     * 下载航线信息（Excel + PNG）
     * @param {String} routeId - 航线ID
     * @param {String} routeName - 航线名称
     */
    async downloadRouteInfo(routeId, routeName) {
        try {
            console.log('开始下载航线信息:', routeId, routeName);
            
            // 显示处理中提示
            if (typeof showProcessingModal === 'function') {
                showProcessingModal();
            }

            // 等待库加载
            await this.waitForLibraries();

            // 获取航点数据
            console.log('获取航点数据...');
            const response = await fetch(`http://localhost:8080/api/route/preview?filename=${encodeURIComponent(routeId)}`);
            
            if (!response.ok) {
                throw new Error(`获取航点数据失败: ${response.status}`);
            }

            const data = await response.json();
            
            // 提取航点数据
            let waypoints = [];
            if (Array.isArray(data.waypoints) && data.waypoints.length > 0) {
                waypoints = data.waypoints;
            } else if (Array.isArray(data.coordinates) && data.coordinates.length > 0) {
                waypoints = data.coordinates;
            } else {
                throw new Error('找不到有效的航点数据');
            }

            console.log(`成功获取 ${waypoints.length} 个航点`);

            // 生成Excel
            console.log('生成Excel文件...');
            const excelBlob = this.generateExcel(waypoints, routeName);

            // 生成PNG
            console.log('生成PNG路线图...');
            const pngBlob = await this.generateRoutePNG(waypoints, routeName);

            // 创建ZIP文件
            console.log('打包ZIP文件...');
            const zip = new JSZip();
            
            const safeRouteName = routeName.replace(/[^a-zA-Z0-9\u4e00-\u9fa5_-]/g, '_');
            zip.file(`${safeRouteName}_航点信息.xlsx`, excelBlob);
            zip.file(`${safeRouteName}_路线图.png`, pngBlob);
            
            // 添加说明文件
            const readme = `航线信息包
==================

航线名称: ${routeName}
航线ID: ${routeId}
航点总数: ${waypoints.length}
生成时间: ${new Date().toLocaleString('zh-CN')}

包含文件:
1. ${safeRouteName}_航点信息.xlsx - 航点经纬度坐标Excel表格
2. ${safeRouteName}_路线图.png - 航线路线可视化图

使用说明:
- Excel文件包含所有航点的经度、纬度、高度等信息
- PNG图片展示了航线的路径和航点分布
- 绿色圆点表示起点，红色圆点表示终点，蓝色圆点表示中间航点
`;
            zip.file('说明.txt', readme);

            // 生成ZIP并下载
            console.log('生成ZIP文件...');
            const zipBlob = await zip.generateAsync({ type: 'blob' });

            // 下载文件
            const timestamp = new Date().toISOString().replace(/[:.]/g, '-').substring(0, 19);
            const filename = `${safeRouteName}_航线信息_${timestamp}.zip`;
            
            const a = document.createElement('a');
            a.href = URL.createObjectURL(zipBlob);
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            URL.revokeObjectURL(a.href);

            // 隐藏处理中提示
            if (typeof hideProcessingModal === 'function') {
                hideProcessingModal();
            }

            // 显示成功提示
            if (typeof showMessage === 'function') {
                showMessage(`航线信息下载成功: ${filename}`);
            }

            console.log('航线信息下载完成:', filename);

        } catch (error) {
            console.error('下载航线信息失败:', error);
            
            // 隐藏处理中提示
            if (typeof hideProcessingModal === 'function') {
                hideProcessingModal();
            }

            // 显示错误提示
            if (typeof showMessage === 'function') {
                showMessage(`下载航线信息失败: ${error.message}`);
            } else {
                alert(`下载航线信息失败: ${error.message}`);
            }
        }
    }
}

// 创建全局实例
window.routeDownloadHelper = new RouteDownloadHelper();

// 导出下载函数供其他脚本调用
window.downloadRouteInfo = (routeId, routeName) => {
    window.routeDownloadHelper.downloadRouteInfo(routeId, routeName);
};










