import json
import os
from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek
from langchain_core.prompts import ChatPromptTemplate
from app.database import Question, get_session

load_dotenv()

QUESTION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个专业的面试官。根据简历分析结果，为该候选人生成面试题目。

要求：
1. 题目的数量根据简历内容的丰富程度动态决定（至少3题，至多12题）
2. 包含技术题和行为题两种类型
3. 技术题针对简历中的技能栈、项目技术细节、架构选择等
4. 行为题针对项目经历中的角色、团队协作、冲突处理、决策过程等
5. 难度分为 easy / medium / hard，合理分布
6. 所有题目使用中文

请严格按照以下 JSON 格式返回，不要包含任何额外文字：

```json
{{
  "questions": [
    {{
      "question_text": "题目内容",
      "category": "technical 或 behavioral",
      "difficulty": "easy / medium / hard",
      "topic_area": "考察的技能或领域"
    }}
  ]
}}
```"""),
    ("human", """请根据以下简历分析结果生成面试题目：

## 基本信息
姓名：{name}
职位：{title}
工作年限：{years_of_experience}

## 技能清单
{skills}

## 工作经历
{work_experience}

## 项目经验
{projects}

## 教育背景
{education}

## 核心优势
{key_strengths}

## 可能的短板
{potential_gaps}
""")
])


def generate_questions(analysis: dict, resume_id: int) -> list[dict]:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY not found in .env")

    llm = ChatDeepSeek(
        api_key=api_key,
        model="deepseek-chat",
        temperature=0.3,
        max_tokens=4096,
    )

    chain = QUESTION_PROMPT | llm

    skills_text = "、".join(analysis.get("skills", [])) or "未提取"
    exp_text = _format_work_experience(analysis.get("work_experience", []))
    projects_text = _format_projects(analysis.get("projects", []))

    response = chain.invoke({
        "name": analysis.get("name", "未知") or "未知",
        "title": analysis.get("title", "未知") or "未知",
        "years_of_experience": analysis.get("years_of_experience", "未知") or "未知",
        "skills": skills_text,
        "work_experience": exp_text or "未提取",
        "projects": projects_text or "未提取",
        "education": analysis.get("education", "未提取") or "未提取",
        "key_strengths": "、".join(analysis.get("key_strengths", [])) or "未提取",
        "potential_gaps": "、".join(analysis.get("potential_gaps", [])) or "未提取",
    })

    content = response.content.strip()
    if content.startswith("```json"):
        content = content[7:]
    if content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
    content = content.strip()

    result = json.loads(content)
    questions = result.get("questions", [])

    session = get_session()
    try:
        for q in questions:
            question = Question(
                resume_id=resume_id,
                question_text=q["question_text"],
                category=q["category"],
                difficulty=q.get("difficulty", "medium"),
                topic_area=q.get("topic_area", ""),
            )
            session.add(question)
        session.commit()
    finally:
        session.close()

    return questions


def _format_work_experience(exp_list: list) -> str:
    if not exp_list:
        return ""
    parts = []
    for exp in exp_list:
        company = exp.get("company", "")
        role = exp.get("role", "")
        duration = exp.get("duration", "")
        resp = "\n".join(f"    - {r}" for r in exp.get("key_responsibilities", []))
        tech = "、".join(exp.get("tech_stack", []))
        block = f"  {company} - {role} ({duration})"
        if resp:
            block += f"\n  职责：\n{resp}"
        if tech:
            block += f"\n  技术栈：{tech}"
        parts.append(block)
    return "\n".join(parts)


def _format_projects(proj_list: list) -> str:
    if not proj_list:
        return ""
    parts = []
    for proj in proj_list:
        name = proj.get("name", "")
        desc = proj.get("description", "")
        tech = "、".join(proj.get("tech_stack", []))
        block = f"  {name}"
        if desc:
            block += f"\n    描述：{desc}"
        if tech:
            block += f"\n    技术栈：{tech}"
        parts.append(block)
    return "\n".join(parts)
