# 简历分析系统 (Resume Analyzer)

基于 LangChain + DeepSeek API 的智能简历分析工具。上传简历（PDF/Word），系统自动提取结构化信息并生成面试题目。

## 功能

- **简历解析** — 支持 PDF 和 Word (.docx) 格式，自动提取全文文本
- **AI 简历分析** — DeepSeek 大模型提取候选人信息：基本信息、技能清单、工作经历、项目经验、核心优势、潜在短板
- **智能出题** — 根据简历内容动态生成面试题目，包含技术题和行为题，标注难度等级
- **Web 界面** — 拖拽上传、实时分析、结构化的结果展示
- **数据持久化** — SQLite 存储所有分析记录，支持历史回溯

## 技术栈

| 层 | 技术 |
|---|---|
| 运行时 | Python 3.14+ |
| LLM 框架 | LangChain 1.3.6 + langchain-deepseek |
| 模型 | DeepSeek API |
| Web 框架 | FastAPI + Uvicorn |
| 模板 | Jinja2 |
| 文件解析 | pypdf (PDF) / python-docx (Word) |
| 数据库 | SQLite + SQLAlchemy |

## 快速开始

### 前置条件

- Python 3.14+
- `uv` 包管理器（推荐）或 `pip`
- DeepSeek API Key

### 安装

```bash
# 克隆项目后进入目录
cd langchain-project

# 安装依赖
uv sync

# 或使用 pip
pip install -r requirements.txt
```

### 配置

在项目根目录创建 `.env` 文件（已存在则跳过）：

```env
DEEPSEEK_API_KEY="your-api-key-here"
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
├── .env                    # API Key 配置
├── app/
│   ├── __init__.py
│   ├── database.py         # SQLAlchemy 数据模型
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

## 数据模型

### resumes（简历记录）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | int | 主键 |
| filename | str | 原文件名 |
| file_type | str | pdf / docx |
| uploaded_at | datetime | 上传时间 |

### analysis_results（分析结果）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | int | 主键 |
| resume_id | int | 关联简历 ID |
| name / title / years_of_experience | str | 基本信息 |
| skills / key_strengths / potential_gaps | JSON array | 列表信息 |
| work_experience / projects | JSON array | 结构化经历 |
| education | str | 教育背景 |

### questions（面试题目）
| 字段 | 类型 | 说明 |
|---|---|---|
| id | int | 主键 |
| resume_id | int | 关联简历 ID |
| question_text | str | 题目内容 |
| category | str | technical / behavioral |
| difficulty | str | easy / medium / hard |
| topic_area | str | 考察领域 |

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

**Q: 数据存储在哪里？**
A: 所有数据存储在项目根目录的 `resume_analysis.db` SQLite 文件中。
