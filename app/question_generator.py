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
1. 题目分成两类：HR 面和 技术面
2. HR 面（category 为 "hr"）：考察职业规划、团队协作、沟通能力、离职动机、价值观匹配、自我认知等
3. 技术面（category 为 "technical"）：针对技能栈、项目技术细节、架构设计、编码能力、系统设计等
4. 每道题必须给出详细专业的参考答案（answer_text）
5. 题目数量根据简历内容动态决定（至少4题，至多12题），HR 面和 技术面都要有
6. 难度分为 easy / medium / hard，合理分布
7. 所有题目和答案使用中文

请严格按照以下 JSON 格式返回，不要包含任何额外文字：

```json
{{
  "questions": [
    {{
      "question_text": "题目内容",
      "category": "hr",
      "difficulty": "easy / medium / hard",
      "topic_area": "考察的技能或领域",
      "answer_text": "参考答案，详细专业的回答"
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
        max_tokens=8192,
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
                answer_text=q.get("answer_text", ""),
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
