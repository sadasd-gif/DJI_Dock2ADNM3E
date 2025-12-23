-- PostgreSQL数据库表结构
-- 用于图斑任务数据缓存和快速查询

-- 创建任务数据表
CREATE TABLE IF NOT EXISTS task_data (
    id SERIAL PRIMARY KEY,
    bsm VARCHAR(100) UNIQUE NOT NULL,
    spot_code VARCHAR(100),
    district VARCHAR(50),
    operators TEXT,
    create_time TIMESTAMP,
    status VARCHAR(20) DEFAULT 'pending',
    description TEXT,
    tbbsm TEXT,
    xzqdm VARCHAR(20),
    raw_data JSONB,
    synced_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    is_deleted BOOLEAN DEFAULT FALSE
);

-- 创建索引加速查询
CREATE INDEX IF NOT EXISTS idx_operators ON task_data USING gin(to_tsvector('simple', operators));
CREATE INDEX IF NOT EXISTS idx_district ON task_data(district);
CREATE INDEX IF NOT EXISTS idx_spot_code ON task_data(spot_code);
CREATE INDEX IF NOT EXISTS idx_create_time ON task_data(create_time DESC);
CREATE INDEX IF NOT EXISTS idx_synced_at ON task_data(synced_at DESC);
CREATE INDEX IF NOT EXISTS idx_is_deleted ON task_data(is_deleted) WHERE is_deleted = FALSE;

-- 创建同步日志表
CREATE TABLE IF NOT EXISTS sync_log (
    id SERIAL PRIMARY KEY,
    sync_type VARCHAR(20),  -- 'full' 或 'incremental'
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    total_records INTEGER,
    new_records INTEGER,
    updated_records INTEGER,
    deleted_records INTEGER,
    status VARCHAR(20),  -- 'success' 或 'failed'
    error_message TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 创建同步日志索引
CREATE INDEX IF NOT EXISTS idx_sync_log_created_at ON sync_log(created_at DESC);

-- 添加表注释
COMMENT ON TABLE task_data IS '图斑任务数据表';
COMMENT ON TABLE sync_log IS '数据同步日志表';

-- 添加字段注释
COMMENT ON COLUMN task_data.bsm IS '业务标识码（唯一）';
COMMENT ON COLUMN task_data.spot_code IS '图斑编码';
COMMENT ON COLUMN task_data.district IS '行政区';
COMMENT ON COLUMN task_data.operators IS '作业人员（逗号分隔）';
COMMENT ON COLUMN task_data.create_time IS '创建时间';
COMMENT ON COLUMN task_data.status IS '任务状态';
COMMENT ON COLUMN task_data.tbbsm IS '图斑标识码';
COMMENT ON COLUMN task_data.xzqdm IS '行政区代码';
COMMENT ON COLUMN task_data.raw_data IS '原始JSON数据';
COMMENT ON COLUMN task_data.synced_at IS '同步时间';
COMMENT ON COLUMN task_data.updated_at IS '更新时间';
COMMENT ON COLUMN task_data.is_deleted IS '是否已删除';

-- 显示创建结果
\echo '✅ 表结构创建完成！'
\echo ''
\echo '📊 查看表结构：'
\echo '  \d task_data'
\echo '  \d sync_log'
\echo ''
\echo '📈 查看索引：'
\echo '  \di'