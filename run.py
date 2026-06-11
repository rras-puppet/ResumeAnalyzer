import os
import json
import uuid
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from starlette.requests import Request
from jinja2 import Environment, FileSystemLoader

from app.database import init_db, get_session, Resume, AnalysisResult, Question
from app.resume_parser import parse_resume
from app.resume_analyzer import analyze_resume
from app.question_generator import generate_questions

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Direct Jinja2 - no Starlette wrapper
_jinja_env = Environment(
    loader=FileSystemLoader(os.path.join(BASE_DIR, "app/templates")),
    autoescape=True,
)

def render_html(request: Request, name: str, **context) -> HTMLResponse:
    template = _jinja_env.get_template(name)
    html = template.render(request=request, **context)
    return HTMLResponse(html)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="简历分析系统", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return render_html(request, "index.html")


@app.post("/upload")
async def upload_resume(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(400, "未选择文件")

    ext = Path(file.filename).suffix.lower()
    if ext not in (".pdf", ".docx"):
        raise HTTPException(400, "仅支持 PDF 和 Word (.docx) 格式")

    safe_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(UPLOAD_DIR, safe_name)
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    session = get_session()
    try:
        resume = Resume(filename=file.filename, file_type=ext.lstrip("."))
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    try:
        resume_text = parse_resume(file_path)
    except Exception as e:
        raise HTTPException(500, f"简历解析失败: {str(e)}")

    try:
        analysis = analyze_resume(resume_text, resume_id)
    except Exception as e:
        raise HTTPException(500, f"简历分析失败: {str(e)}")

    try:
        generate_questions(analysis, resume_id)
    except Exception as e:
        raise HTTPException(500, f"题目生成失败: {str(e)}")

    return {"resume_id": resume_id, "filename": file.filename, "status": "completed"}


@app.get("/result/{resume_id}", response_class=HTMLResponse)
async def result_page(request: Request, resume_id: int):
    return render_html(request, "result.html", resume_id=resume_id)


@app.get("/api/result/{resume_id}")
async def get_result(resume_id: int):
    session = get_session()
    try:
        resume = session.get(Resume, resume_id)
        if not resume:
            raise HTTPException(404, "未找到该简历")

        analysis = session.query(AnalysisResult).filter(
            AnalysisResult.resume_id == resume_id
        ).first()

        questions = session.query(Question).filter(
            Question.resume_id == resume_id
        ).all()

        analysis_data = {}
        if analysis:
            def safe_json_loads(val):
                if not val:
                    return []
                try:
                    return json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    return val or ""

            analysis_data = {
                "resume_id": analysis.resume_id,
                "filename": resume.filename,
                "name": analysis.name or "",
                "title": analysis.title or "",
                "years_of_experience": analysis.years_of_experience or "",
                "skills": safe_json_loads(analysis.skills),
                "work_experience": safe_json_loads(analysis.work_experience),
                "projects": safe_json_loads(analysis.projects),
                "education": analysis.education or "",
                "key_strengths": safe_json_loads(analysis.key_strengths),
                "potential_gaps": safe_json_loads(analysis.potential_gaps),
            }

        questions_data = [
            {
                "question_text": q.question_text,
                "category": q.category,
                "difficulty": q.difficulty,
                "topic_area": q.topic_area or "",
            "answer_text": q.answer_text or "",
            }
            for q in questions
        ]

        return {
            "resume_id": resume.id,
            "filename": resume.filename,
            "analysis": analysis_data,
            "questions": questions_data,
            "created_at": str(resume.uploaded_at) if resume.uploaded_at else "",
        }
    finally:
        session.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
