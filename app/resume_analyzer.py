import json
import os
from dotenv import load_dotenv
from langchain_deepseek import ChatDeepSeek
from langchain_core.prompts import ChatPromptTemplate
from app.database import AnalysisResult, get_session

load_dotenv()

ANALYSIS_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """你是一个专业的简历分析师。请仔细分析以下简历内容，提取结构化的信息。

请严格按照以下 JSON 格式返回分析结果，不要包含任何额外的文字说明：

```json
{{
  "name": "姓名（如无法识别则留空）",
  "title": "当前职位/头衔",
  "years_of_experience": "工作年限描述",
  "skills": ["技能1", "技能2"],
  "work_experience": [
    {{
      "company": "公司名称",
      "role": "职位",
      "duration": "时间",
      "key_responsibilities": ["职责1", "职责2"],
      "tech_stack": ["技术1", "技术2"]
    }}
  ],
  "projects": [
    {{
      "name": "项目名称",
      "description": "项目描述",
      "tech_stack": ["技术1", "技术2"]
    }}
  ],
  "education": "教育背景",
  "key_strengths": ["优势1", "优势2"],
  "potential_gaps": ["可能的短板1", "可能的短板2"]
}}
```"""),
    ("human", "{resume_text}")
])


def analyze_resume(resume_text: str, resume_id: int) -> dict:
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY not found in .env")

    llm = ChatDeepSeek(
        api_key=api_key,
        model="deepseek-chat",
        temperature=0.1,
        max_tokens=4096,
    )

    chain = ANALYSIS_PROMPT | llm
    response = chain.invoke({"resume_text": resume_text})

    content = response.content.strip()
    if content.startswith("```json"):
        content = content[7:]
    if content.startswith("```"):
        content = content[3:]
    if content.endswith("```"):
        content = content[:-3]
    content = content.strip()

    analysis = json.loads(content)

    session = get_session()
    try:
        result = AnalysisResult(
            resume_id=resume_id,
            raw_text=resume_text,
            name=analysis.get("name", ""),
            title=analysis.get("title", ""),
            years_of_experience=analysis.get("years_of_experience", ""),
            skills=json.dumps(analysis.get("skills", []), ensure_ascii=False),
            work_experience=json.dumps(analysis.get("work_experience", []), ensure_ascii=False),
            projects=json.dumps(analysis.get("projects", []), ensure_ascii=False),
            education=analysis.get("education", ""),
            key_strengths=json.dumps(analysis.get("key_strengths", []), ensure_ascii=False),
            potential_gaps=json.dumps(analysis.get("potential_gaps", []), ensure_ascii=False),
            analysis_json=json.dumps(analysis, ensure_ascii=False),
        )
        session.add(result)
        session.commit()
    finally:
        session.close()

    return analysis
