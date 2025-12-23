# 模拟数据 vs 真实数据 - 照片分类完整对比

## 📋 概述

本文档详细对比模拟数据和真实API数据在照片分类流程中的区别和相同点。

---

## 🔄 完整数据流程对比

### 阶段1️⃣：数据获取

#### 真实API数据
```python
# task_service.py - query_tasks()
response = requests.post(
    "https://hngtdcy.cn:4443/webapi/api/vlist",
    json={
        "ywlx": "ndbg2025",
        "xzqdm": "",
        "userxzqdm": "430112",  # 望城区
        "taskid": 672,
        ...
    }
)

# 从API响应提取数据
for item in response_data["data"]["records"]:
    task = {
        "spot_code": item.get("jcbh", ""),      # 从API获取
        "tbbsm": item.get("tbbsm", ""),         # 真实UUID
        "xzqdm": item.get("xzqdm", ""),         # 真实行政区代码
        "operators": item.get("ffzt", ""),      # 真实作业人员
        ...
    }
```

**数据示例**：
```json
{
  "spot_code": "430112NDBGZZ2025000001",
  "tbbsm": "1d799249d04a48edbd032d10be7a32ef",
  "xzqdm": "430112",
  "operators": "张三,李四"
}
```

#### 模拟数据
```python
# task_service.py - _generate_mock_data()
district_code = "430103" if district == "天心区" else "430104"

task = {
    "spot_code": f"{district_code}NDBGZZ2025{task_index:06d}",  # 代码生成
    "tbbsm": f"{task_index}d799249d04a48edbd032d10be7a32{task_index:02d}",  # 模拟UUID
    "xzqdm": district_code,                                      # 固定代码
    "operators": ",".join(task_operators),                       # 模拟人员
    ...
}
```

**数据示例**：
```json
{
  "spot_code": "430103NDBGZZ2025000001",
  "tbbsm": "1d799249d04a48edbd032d10be7a3201",
  "xzqdm": "430103",
  "operators": "梁训嘉,杨凯钧"
}
```

---

### 阶段2️⃣：生成航线

#### 真实API数据
```python
# waypoint_handler.py - handle_generate_batch_routes()

# 1. 从真实API数据获取图斑信息
for task in tasks:
    spot_code = task.get('spotCode')  # 430112NDBGZZ2025000001
    tbbsm = task.get('tbbsm')         # 真实UUID
    xzqdm = task.get('xzqdm')         # 430112
    rings_data = task.get('rings')    # 真实边界数据

# 2. 解析真实边界数据
parsed_rings = json.loads(rings_data)
ring = parsed_rings['rings'][0]
ring_lngs = [coord[0] for coord in ring]
ring_lats = [coord[1] for coord in ring]

# 3. 计算真实图斑中心
center_lng = (max(ring_lngs) + min(ring_lngs)) / 2
center_lat = (max(ring_lats) + min(ring_lats)) / 2

# 4. 生成航点，记录spotCode
all_waypoints.append({
    'coords': f"{center_lng},{center_lat}",
    'center': (center_lng, center_lat),
    'spotCode': spot_code  # 🔥 430112NDBGZZ2025000001
})
```

**航点数据结构**：
```json
{
  "coords": "114.123456,30.456789",
  "center": [114.123456, 30.456789],
  "spotCode": "430112NDBGZZ2025000001"
}
```

#### 模拟数据
```python
# waypoint_handler.py - handle_generate_batch_routes()

# 1. 从模拟数据获取图斑信息
for task in tasks:
    spot_code = task.get('spotCode')  # 430103NDBGZZ2025000001
    tbbsm = task.get('tbbsm')         # 模拟UUID
    xzqdm = task.get('xzqdm')         # 430103
    rings_data = task.get('rings')    # 模拟边界数据

# 2. 解析模拟边界数据（结构相同）
parsed_rings = json.loads(rings_data)
ring = parsed_rings['rings'][0]
ring_lngs = [coord[0] for coord in ring]
ring_lats = [coord[1] for coord in ring]

# 3. 计算模拟图斑中心
center_lng = (max(ring_lngs) + min(ring_lngs)) / 2
center_lat = (max(ring_lats) + min(ring_lats)) / 2

# 4. 生成航点，记录spotCode
all_waypoints.append({
    'coords': f"{center_lng},{center_lat}",
    'center': (center_lng, center_lat),
    'spotCode': spot_code  # 🔥 430103NDBGZZ2025000001
})
```

**航点数据结构**：
```json
{
  "coords": "114.100000,30.100000",
  "center": [114.100000, 30.100000],
  "spotCode": "430103NDBGZZ2025000001"
}
```

---

### 阶段3️⃣：设置任务上下文

#### 真实API数据
```python
# task_context_manager.py - set_task_context()

# 输入数据
clusters = [
    {
        'cluster_id': 1,
        'tasks': [
            {
                'spotCode': '430112NDBGZZ2025000001',
                'center': [114.123, 30.456],
                'tbbsm': '1d799249d04a48edbd032d10be7a32ef',
                'xzqdm': '430112'
            }
        ],
        'waypoints': [
            {
                'lng': 114.122, 'lat': 30.455,
                'spotCode': '430112NDBGZZ2025000001',
                'center': [114.123, 30.456]
            },
            {
                'lng': 114.124, 'lat': 30.457,
                'spotCode': '430112NDBGZZ2025000001',
                'center': [114.123, 30.456]
            }
        ]
    }
]

# 处理逻辑
for task in tasks:
    spot_code = task.get('spotCode')  # 430112NDBGZZ2025000001
    center = task.get('center')       # [114.123, 30.456]
    
    # 找到属于该图版的所有航点
    plot_waypoints = []
    for wp in waypoints:
        if wp.get('spotCode') == spot_code:  # 🔥 通过spotCode匹配
            plot_waypoints.append({
                'index': idx,
                'lng': wp.get('lng'),
                'lat': wp.get('lat')
            })
    
    # 建立映射
    cluster_data['plots'][spot_code] = {
        'center': center,
        'waypoints': plot_waypoints
    }
```

**任务上下文数据结构**：
```json
{
  "run_id": "batch20250608123456",
  "clusters": {
    "1": {
      "plots": {
        "430112NDBGZZ2025000001": {
          "center": [114.123, 30.456],
          "waypoints": [
            {"index": 0, "lng": 114.122, "lat": 30.455},
            {"index": 1, "lng": 114.124, "lat": 30.457}
          ]
        }
      }
    }
  }
}
```

#### 模拟数据
```python
# task_context_manager.py - set_task_context()

# 输入数据
clusters = [
    {
        'cluster_id': 1,
        'tasks': [
            {
                'spotCode': '430103NDBGZZ2025000001',
                'center': [114.100, 30.100],
                'tbbsm': '1d799249d04a48edbd032d10be7a3201',
                'xzqdm': '430103'
            }
        ],
        'waypoints': [
            {
                'lng': 114.099, 'lat': 30.099,
                'spotCode': '430103NDBGZZ2025000001',
                'center': [114.100, 30.100]
            },
            {
                'lng': 114.101, 'lat': 30.101,
                'spotCode': '430103NDBGZZ2025000001',
                'center': [114.100, 30.100]
            }
        ]
    }
]

# 处理逻辑（完全相同）
for task in tasks:
    spot_code = task.get('spotCode')  # 430103NDBGZZ2025000001
    center = task.get('center')       # [114.100, 30.100]
    
    # 找到属于该图版的所有航点
    plot_waypoints = []
    for wp in waypoints:
        if wp.get('spotCode') == spot_code:  # 🔥 通过spotCode匹配
            plot_waypoints.append({
                'index': idx,
                'lng': wp.get('lng'),
                'lat': wp.get('lat')
            })
    
    # 建立映射
    cluster_data['plots'][spot_code] = {
        'center': center,
        'waypoints': plot_waypoints
    }
```

**任务上下文数据结构**：
```json
{
  "run_id": "batch20250608123456",
  "clusters": {
    "1": {
      "plots": {
        "430103NDBGZZ2025000001": {
          "center": [114.100, 30.100],
          "waypoints": [
            {"index": 0, "lng": 114.099, "lat": 30.099},
            {"index": 1, "lng": 114.101, "lat": 30.101}
          ]
        }
      }
    }
  }
}
```

---

### 阶段4️⃣：照片回传匹配

#### 真实API数据
```python
# task_context_manager.py - match_photo()

# 照片GPS: (30.455, 114.122)

# 遍历所有航点
for cluster_id, cluster_data in self.current_task['clusters'].items():
    for spot_code, plot_data in cluster_data['plots'].items():
        # spot_code = '430112NDBGZZ2025000001'
        for waypoint in plot_data['waypoints']:
            # waypoint = {'index': 0, 'lng': 114.122, 'lat': 30.455}
            distance = haversine(30.455, 114.122, 30.455, 114.122)
            # distance = 0米 ✅ 最近
            
            if distance < min_distance:
                matched_spot_code = spot_code  # 430112NDBGZZ2025000001

# 返回结果
return {
    'matched': True,
    'spot_code': '430112NDBGZZ2025000001',
    'cluster_id': '1',
    'waypoint_index': 0,
    'distance': 0.0
}
```

**照片保存路径**：
```
uploaded_photos/430112NDBGZZ2025000001/photo_001.jpg
```

#### 模拟数据
```python
# task_context_manager.py - match_photo()

# 照片GPS: (30.099, 114.099)

# 遍历所有航点
for cluster_id, cluster_data in self.current_task['clusters'].items():
    for spot_code, plot_data in cluster_data['plots'].items():
        # spot_code = '430103NDBGZZ2025000001'
        for waypoint in plot_data['waypoints']:
            # waypoint = {'index': 0, 'lng': 114.099, 'lat': 30.099}
            distance = haversine(30.099, 114.099, 30.099, 114.099)
            # distance = 0米 ✅ 最近
            
            if distance < min_distance:
                matched_spot_code = spot_code  # 430103NDBGZZ2025000001

# 返回结果
return {
    'matched': True,
    'spot_code': '430103NDBGZZ2025000001',
    'cluster_id': '1',
    'waypoint_index': 0,
    'distance': 0.0
}
```

**照片保存路径**：
```
uploaded_photos/430103NDBGZZ2025000001/photo_001.jpg
```

---

## 📊 核心区别总结表

| 特征 | 真实API数据 | 模拟数据 | 是否影响照片分类 |
|------|-----------|---------|----------------|
| **spotCode来源** | API的`jcbh`字段 | 代码生成 | ❌ 不影响 |
| **spotCode格式** | `430112NDBGZZ2025000001` | `430103NDBGZZ2025000001` | ❌ 不影响 |
| **行政区代码** | `430112`（望城区） | `430103`（天心区）或`430104`（岳麓区） | ❌ 不影响 |
| **tbbsm** | 真实UUID | 模拟UUID | ❌ 不影响 |
| **边界数据** | 真实rings | 模拟rings | ❌ 不影响 |
| **center计算** | 根据真实边界计算 | 根据模拟边界计算 | ❌ 不影响 |
| **航点生成** | 基于真实边界 | 基于模拟边界 | ❌ 不影响 |
| **航点记录spotCode** | ✅ 是 | ✅ 是 | ✅ 关键 |
| **任务上下文建立** | 按spotCode分组 | 按spotCode分组 | ✅ 关键 |
| **照片匹配算法** | 找最近航点 | 找最近航点 | ✅ 关键 |
| **照片分类依据** | spotCode | spotCode | ✅ 关键 |
| **文件夹命名** | `430112NDBGZZ2025000001` | `430103NDBGZZ2025000001` | ❌ 不影响 |

---

## 🎯 照片分类的核心逻辑（完全相同）

### 1. 航点归属识别
```python
# 两种数据都是通过spotCode识别航点归属
for wp in waypoints:
    if wp.get('spotCode') == spot_code:  # 🔥 关键匹配
        plot_waypoints.append(wp)
```

### 2. 照片匹配
```python
# 两种数据都是直接找最近的航点
for spot_code, plot_data in all_plots:
    for waypoint in plot_data['waypoints']:
        distance = haversine(照片GPS, 航点GPS)
        if distance < min_distance:
            matched_spot_code = spot_code  # 航点所属的图版
```

### 3. 照片保存
```python
# 两种数据都是按spotCode创建文件夹
save_folder = os.path.join(upload_folder, matched_spot_code)
# 真实数据: uploaded_photos/430112NDBGZZ2025000001/
# 模拟数据: uploaded_photos/430103NDBGZZ2025000001/
```

---

## ✅ 结论

### 相同点（照片分类核心）
1. ✅ **航点记录spotCode**：两种数据的航点都记录了所属图版的spotCode
2. ✅ **任务上下文建立**：都是按spotCode将航点分组到对应图版
3. ✅ **匹配算法**：都是直接找最近的航点，该航点所属的图版就是照片所属的图版
4. ✅ **分类依据**：都是用spotCode作为文件夹名称
5. ✅ **分类逻辑**：完全相同，不会因数据来源不同而改变

### 不同点（数据来源）
1. ❌ **spotCode值**：真实数据从API获取，模拟数据代码生成
2. ❌ **行政区代码**：真实数据是430112，模拟数据是430103/430104
3. ❌ **边界数据**：真实数据来自API，模拟数据是代码生成
4. ❌ **GPS坐标**：真实数据是实际坐标，模拟数据是模拟坐标

### 最终结论
**照片分类的逻辑和准确性与数据来源无关**，只要：
- 航点记录了spotCode
- 任务上下文正确建立
- 匹配算法正确实现

那么无论是真实数据还是模拟数据，照片都会被正确分类到对应的图版文件夹中。

**唯一的区别**：文件夹名称不同（spotCode不同），但分类逻辑完全相同。
