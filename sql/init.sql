-- ===================================================
-- 简历分析系统 - 数据库初始化脚本
-- ===================================================
-- 使用方式:
--   1. 连接到 PostgreSQL 后执行:
--      psql -U postgres -f sql/init.sql
--
--   2. 如需单独创建数据库（需要 superuser 权限）:
--      CREATE DATABASE resume_analyzer
--          WITH ENCODING 'UTF8'
--          LC_COLLATE = 'zh_CN.UTF-8'
--          LC_CTYPE = 'zh_CN.UTF-8'
--          TEMPLATE template0;
--      psql -U postgres -d resume_analyzer -f sql/init.sql
--
--   3. 如果已有数据库，直接执行:
--      psql -U postgres -d resume_analyzer -f sql/init.sql
-- ===================================================

-- 简历记录表
CREATE TABLE IF NOT EXISTS resumes (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(10) NOT NULL,          -- pdf / docx
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 简历分析结果表
CREATE TABLE IF NOT EXISTS analysis_results (
    id SERIAL PRIMARY KEY,
    resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    raw_text TEXT,                           -- 简历原文
    name VARCHAR(100),                       -- 姓名
    title VARCHAR(200),                      -- 职位/头衔
    years_of_experience VARCHAR(50),         -- 工作年限
    skills TEXT,                             -- 技能清单 (JSON array)
    work_experience TEXT,                    -- 工作经历 (JSON array)
    projects TEXT,                           -- 项目经验 (JSON array)
    education TEXT,                          -- 教育背景
    key_strengths TEXT,                      -- 核心优势 (JSON array)
    potential_gaps TEXT,                     -- 潜在短板 (JSON array)
    analysis_json TEXT,                      -- 完整分析结果 (JSON)
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 面试题目表（含参考答案）
CREATE TABLE IF NOT EXISTS questions (
    id SERIAL PRIMARY KEY,
    resume_id INTEGER NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,              -- 题目内容
    category VARCHAR(20) NOT NULL,            -- technical / hr
    difficulty VARCHAR(10) NOT NULL DEFAULT 'medium',  -- easy / medium / hard
    topic_area VARCHAR(100),                  -- 考察技能/领域
    answer_text TEXT,                         -- AI 生成的参考答案
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_analysis_resume_id ON analysis_results(resume_id);
CREATE INDEX IF NOT EXISTS idx_questions_resume_id ON questions(resume_id);

-- 表注释
COMMENT ON TABLE resumes IS '简历上传记录';
COMMENT ON TABLE analysis_results IS 'AI 简历分析结果';
COMMENT ON TABLE questions IS 'AI 生成的面试题目（含参考答案）';
