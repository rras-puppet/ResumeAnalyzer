# 简历分析系统 (Resume Analyzer)

基于 LangChain + DeepSeek API 的智能简历分析工具。上传简历（PDF/Word），系统自动提取结构化信息并生成面试题目。

## 功能

- **简历解析** — 支持 PDF 和 Word (.docx) 格式，自动提取全文文本
- **AI 简历分析** — DeepSeek 大模型提取候选人信息：基本信息、技能清单、工作经历、项目经验、核心优势、潜在短板
- **智能出题** — 根据简历内容动态生成面试题目，包含技术题和行为题，标注难度等级
- **Web 界面** — 拖拽上传、实时分析、结构化的结果展示
- **数据持久化** — 默认 PostgreSQL（可切换 SQLite）存储所有分析记录

## 技术栈

| 层 | 技术 |
|---|---|
| 运行时 | Python 3.14+ |
| LLM 框架 | LangChain 1.3.6 + langchain-deepseek |
| 模型 | DeepSeek API |
| Web 框架 | FastAPI + Uvicorn |
| 模板 | Jinja2 |
| 文件解析 | pypdf (PDF) / python-docx (Word) |
| 数据库 | PostgreSQL（默认）/ SQLite（回退）|
| ORM | SQLAlchemy 2.0 |

## 快速开始

### 前置条件

- Python 3.14+
- `uv` 包管理器（推荐）或 `pip`
- DeepSeek API Key
- PostgreSQL 14+（使用 SQLite 可跳过）

### 安装

```bash
# 克隆项目后进入目录
cd langchain-project

# 安装依赖
uv sync

# 或使用 pip
pip install -r requirements.txt
```

### 数据库配置

#### 方式一：PostgreSQL（默认）

```bash
# 1. 创建数据库（需要 PostgreSQL 运行中）
psql -U postgres -c "CREATE DATABASE resume_analyzer;"

# 2. 创建数据表
psql -U postgres -d resume_analyzer -f sql/init.sql
```

#### 方式二：SQLite（本地开发）

将 `.env` 中的注释取消：

```env
USE_SQLITE=1
```

### 配置环境变量

在 `.env` 中配置以下参数（已预填默认值，按需修改）：

```env
# DeepSeek API Key（必需）
DEEPSEEK_API_KEY="sk-your-key-here"

# PostgreSQL 连接配置
PG_HOST=localhost
PG_PORT=5432
PG_USER=postgres
PG_PASSWORD=postgres
PG_DATABASE=resume_analyzer

# 设为 1 回退到 SQLite（本地开发）
# USE_SQLITE=1
```

### 启动

```bash
# 使用 uv
uv run python run.py

# 或直接使用 venv
.venv\Scripts\python.exe run.py
```

浏览器打开 [http://127.0.0.1:8000](http://127.0.0.1:8000)

## 项目结构

```
├── run.py                  # 服务入口
├── main.py                 # CLI 入口（实验用）
├── pyproject.toml          # 项目元数据和依赖
├── .env                    # API Key + 数据库配置
├── sql/
│   └── init.sql                    # 数据库初始化脚本（建表 + 索引 + 注释）
├── app/
│   ├── __init__.py
│   ├── database.py         # SQLAlchemy 数据模型（PG + SQLite）
│   ├── schemas.py          # Pydantic 响应模型
│   ├── resume_parser.py    # PDF/Word 文本提取
│   ├── resume_analyzer.py  # LLM 简历结构化分析
│   ├── question_generator.py  # LLM 面试题生成
│   └── templates/
│       ├── base.html       # 基础布局模板
│       ├── index.html      # 上传页面
│       └── result.html     # 结果展示页面
└── uploads/                # 上传文件临时存储
```

## API 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/` | 首页（上传页面） |
| POST | `/upload` | 上传简历文件（multipart/form-data） |
| GET | `/result/{id}` | 结果展示页面 |
| GET | `/api/result/{id}` | 获取分析结果 JSON |

### POST /upload

请求：`multipart/form-data`，字段名 `file`，支持 `.pdf` / `.docx`

响应：
```json
{
  "resume_id": 1,
  "filename": "张三_简历.pdf",
  "status": "completed"
}
```

### GET /api/result/{id}

响应示例：
```json
{
  "resume_id": 1,
  "filename": "张三_简历.pdf",
  "analysis": {
    "name": "张三",
    "title": "高级后端工程师",
    "years_of_experience": "5年",
    "skills": ["Python", "Java", "Docker"],
    "work_experience": [
      {
        "company": "某科技公司",
        "role": "后端工程师",
        "duration": "2020-2025",
        "key_responsibilities": ["架构设计", "API开发"],
        "tech_stack": ["Python", "FastAPI"]
      }
    ],
    "projects": [...],
    "education": "本科 计算机科学与技术",
    "key_strengths": ["项目经验丰富", "技术栈全面"],
    "potential_gaps": ["缺乏管理经验"]
  },
  "questions": [
    {
      "question_text": "请详细介绍你在 XX 项目中遇到的最大技术挑战及解决方案",
      "category": "technical",
      "difficulty": "hard",
      "topic_area": "系统架构"
    }
  ]
}
```

## 数据库

### 数据模型

#### resumes（简历记录）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | SERIAL | 主键 |
| filename | VARCHAR(255) | 原文件名 |
| file_type | VARCHAR(10) | pdf / docx |
| uploaded_at | TIMESTAMP | 上传时间 |

#### analysis_results（分析结果）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | SERIAL | 主键 |
| resume_id | INTEGER FK | 关联简历 ID |
| name / title / years_of_experience | VARCHAR | 基本信息 |
| skills / key_strengths / potential_gaps | TEXT (JSON) | 列表信息 |
| work_experience / projects | TEXT (JSON) | 结构化经历 |
| education | TEXT | 教育背景 |
| created_at | TIMESTAMP | 创建时间 |

#### questions（面试题目）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | SERIAL | 主键 |
| resume_id | INTEGER FK | 关联简历 ID |
| question_text | TEXT | 题目内容 |
| category | VARCHAR(20) | technical / behavioral |
| difficulty | VARCHAR(10) | easy / medium / hard |
| topic_area | VARCHAR(100) | 考察领域 |
| created_at | TIMESTAMP | 创建时间 |

### 切换数据库后端

系统默认使用 **PostgreSQL**。如需在本地开发时使用 SQLite，设置环境变量：

```env
USE_SQLITE=1
```

代码自动检测，无需修改任何其他文件。SQLite 数据库文件生成在项目根目录 `resume_analysis.db`。

## 使用流程

1. 打开首页，拖拽或点击选择简历文件
2. 系统自动上传并触发分析
3. 页面进入加载状态（后台依次执行：文件解析 → AI 分析 → 题目生成）
4. 完成后自动跳转到结果页，展示候选人概览、工作经历、项目经验、优势短板和面试题目

## 常见问题

**Q: 支持哪些文件格式？**
A: 支持 PDF (.pdf) 和 Word (.docx) 格式。

**Q: 生成的题目数量？**
A: AI 根据简历内容的丰富程度动态决定，通常在 3-12 题之间。

**Q: API Key 在哪里获取？**
A: 在 [DeepSeek 开放平台](https://platform.deepseek.com/) 注册获取。

**Q: 如何切换回 SQLite？**
A: 在 `.env` 中设置 `USE_SQLITE=1` 即可。

**Q: 数据库表如何创建？**
A: 首次启动时会自动通过 SQLAlchemy 的 `create_all()` 创建。手动建表脚本见 `sql/` 目录。
