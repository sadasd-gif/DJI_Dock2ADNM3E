// OpenLayers最小实现
console.log('OpenLayers库已加载');

// 创建一个简单的命名空间
var ol = {
    Map: function(options) {
        console.log('创建地图实例', options);
        return {
            addLayer: function() { console.log('添加图层'); },
            getView: function() { 
                return {
                    setCenter: function() { console.log('设置地图中心'); },
                    setZoom: function() { console.log('设置缩放级别'); }
                };
            }
        };
    },
    View: function() {
        return {
            setCenter: function() { console.log('设置视图中心'); },
            setZoom: function() { console.log('设置视图缩放级别'); }
        };
    },
    layer: {
        Tile: function() { return {}; }
    },
    source: {
        OSM: function() { return {}; }
    },
    proj: {
        fromLonLat: function(coords) { return coords; },
        toLonLat: function(coords) { return coords; }
    }
}; 