import json
import os
from typing import TypeVar

from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel

from app.database import AnalysisResult, get_session
from app.schemas import ResumeAnalysis

load_dotenv()

ANALYSIS_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一位专业的简历分析师。仔细分析以下简历内容，提取结构化的候选人信息。

{jd_instructions}

要求：
1. 严格按 JSON Schema 输出，不要添加任何 Markdown 代码块标记或多余的解释文字。
2. 如果简历中缺少某项信息，在对应字段填 null 或空数组，严禁捏造。
3. 技能清单、工作经历、项目经验等列表字段，尽可能提取完整。

{_retry_hint}"""),
    ("human", "请分析以下简历内容：\n\n{resume_text}"),
])

T = TypeVar("T", bound=BaseModel)


def _clean_json_response(content: str) -> str:
    """Remove markdown code fences and extraneous text wrapping JSON."""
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
    """
    Invoke LLM with structured output binding, retrying up to max_retries times.

    Strategy:
    1. Primary: with_structured_output(method='json_mode').
    2. Retry: inject error feedback into _retry_hint field.
    3. Final fallback: raw text extraction + manual JSON cleaning + Pydantic validation.
    """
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

            # Final attempt: fall back to raw chain + manual extraction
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


def analyze_resume(
    resume_text: str,
    resume_id: int,
    jd_text: str | None = None,
) -> dict:
    """Analyze resume text and persist results to database."""
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY not found in .env")

    llm = ChatDeepSeek(
        api_key=api_key,
        model="deepseek-chat",
        temperature=0.1,
        max_tokens=4096,
    )

    prompt_data = {
        "resume_text": resume_text,
        "jd_instructions": _build_jd_instructions(jd_text),
        "_retry_hint": "",
    }

    analysis = _invoke_structured_with_retry(
        llm, ANALYSIS_PROMPT, ResumeAnalysis, prompt_data, max_retries=3
    )

    result = analysis.model_dump()

    session = get_session()
    try:
        db_result = AnalysisResult(
            resume_id=resume_id,
            raw_text=resume_text,
            name=result.get("name", ""),
            title=result.get("title", ""),
            years_of_experience=result.get("years_of_experience", ""),
            skills=json.dumps(result.get("skills", []), ensure_ascii=False),
            work_experience=json.dumps(
                result.get("work_experience", []), ensure_ascii=False
            ),
            projects=json.dumps(result.get("projects", []), ensure_ascii=False),
            education=result.get("education", ""),
            key_strengths=json.dumps(
                result.get("key_strengths", []), ensure_ascii=False
            ),
            potential_gaps=json.dumps(
                result.get("potential_gaps", []), ensure_ascii=False
            ),
            analysis_json=json.dumps(result, ensure_ascii=False),
        )
        session.add(db_result)
        session.commit()
    finally:
        session.close()

    return result


def _build_jd_instructions(jd_text: str | None) -> str:
    """Build JD matching instructions block for the prompt."""
    if not jd_text or not jd_text.strip():
        return (
            "## 人岗匹配\n"
            "未提供目标岗位描述（JD），跳过人岗匹配打分。"
            "请将 jd_match_score 设为 null，match_highlights 和 match_gaps 留空数组，"
            "hiring_recommendation 留空字符串。"
        )
    return (
        "## 人岗匹配要求\n"
        f"目标岗位描述：\n{jd_text.strip()}\n\n"
        "请根据上述 JD 对候选人进行匹配度评估：\n"
        "- jd_match_score (0-100)：严格对比简历与 JD。"
        "核心技能匹配占 40%、经验相关度 30%、潜力与软实力 20%、学历背景 10%。"
        "若完全无关应低于 30 分。\n"
        "- match_highlights：候选人与 JD 高度契合的核心优势列表。\n"
        "- match_gaps：JD 中要求但简历中缺失的关键技能或经验列表。\n"
        '- hiring_recommendation：录用建议，取值为 [强烈推荐]/[推荐]/[勉强]/[不推荐]，'
        "附简短理由（50 字内）。"
    )
