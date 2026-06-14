import json
import os
from typing import TypeVar

from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from app.database import Question, get_session
from app.schemas import InterviewQuestions

load_dotenv()

QUESTION_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位资深面试官。根据简历分析结果，为候选人生成高质量面试题库。

要求：
1. 返回纯 JSON 字符串，严格匹配 JSON Schema，不要添加任何代码块标记或解释文字。
2. 题目分类：technical（技术深度题/项目实战题）和 behavioral（行为面试题/软素质题）。
3. 难度合理分布：easy / medium / hard。
4. 数量 5-8 题，确保技术题和行为题都有覆盖。
5. 每道题必须提供详细的参考答案（answer_text）。
6. 使用中文出题。

{_retry_hint}"""),
    ("human", """请根据以下简历分析结果，为该候选人生成面试题目：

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

## 潜在短板
{potential_gaps}
"""),
])

T = TypeVar("T", bound=BaseModel)


def _clean_json_response(content: str) -> str:
    text = content.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def _invoke_structured_with_retry(
    llm: ChatDeepSeek,
    prompt: ChatPromptTemplate,
    model_class: type[T],
    prompt_data: dict,
    max_retries: int = 3,
) -> T:
    structured_llm = llm.with_structured_output(model_class, method="json_mode")
    structured_chain = prompt | structured_llm
    raw_chain = prompt | llm

    for attempt in range(1, max_retries + 1):
        try:
            return structured_chain.invoke(prompt_data)
        except Exception as e:
            if attempt < max_retries:
                prompt_data = {
                    **prompt_data,
                    "_retry_hint": (
                        "【重试提示】上一次的返回格式有误，无法自动解析。\n"
                        f"错误信息：{e}\n"
                        "请严格返回符合 JSON Schema 的纯 JSON 字符串，"
                        "不要包含任何代码块标记或额外文字。"
                    ),
                }
                continue

            try:
                response = raw_chain.invoke(prompt_data)
                cleaned = _clean_json_response(response.content)
                return model_class.model_validate_json(cleaned)
            except Exception as final_e:
                raise ValueError(
                    f"Failed to parse {model_class.__name__} after {max_retries} attempts:\n"
                    f"  Last structured error: {e}\n"
                    f"  Fallback error: {final_e}"
                )

    raise RuntimeError("Unreachable")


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

    skills_text = "、".join(analysis.get("skills", [])) or "未提取"
    exp_text = _format_work_experience(analysis.get("work_experience", []))
    projects_text = _format_projects(analysis.get("projects", []))

    prompt_data = {
        "name": analysis.get("name", "未知") or "未知",
        "title": analysis.get("title", "未知") or "未知",
        "years_of_experience": analysis.get("years_of_experience", "未知") or "未知",
        "skills": skills_text,
        "work_experience": exp_text or "未提取",
        "projects": projects_text or "未提取",
        "education": analysis.get("education", "未提取") or "未提取",
        "key_strengths": "、".join(analysis.get("key_strengths", [])) or "未提取",
        "potential_gaps": "、".join(analysis.get("potential_gaps", [])) or "未提取",
        "jd_text": analysis.get("jd_text", ""),
        "_retry_hint": "",
    }

    result = _invoke_structured_with_retry(
        llm, QUESTION_PROMPT, InterviewQuestions, prompt_data, max_retries=3
    )

    questions = [q.model_dump() for q in result.questions]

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
