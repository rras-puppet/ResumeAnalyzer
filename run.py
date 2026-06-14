import os
import json
import uuid
import asyncio
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse, StreamingResponse
from starlette.requests import Request
from jinja2 import Environment, FileSystemLoader

from app.database import init_db, get_session, Resume, AnalysisResult, Question
from app.resume_parser import parse_resume
from app.resume_analyzer import analyze_resume
from app.question_generator import generate_questions

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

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


# ── Background pipeline ─────────────────────────────────────────

def _run_pipeline(
    file_path: str,
    filename: str,
    resume_id: int,
    file_type: str,
    jd_text: str | None = None,
) -> None:
    """Synchronous pipeline executed in a thread pool."""
    _update_status(resume_id, "PARSING", "正在解析简历文件...")
    try:
        resume_text = parse_resume(file_path)

        _update_status(resume_id, "ANALYZING", "正在使用 AI 分析简历...")
        analysis = analyze_resume(resume_text, resume_id, jd_text)

        _update_status(resume_id, "GENERATING", "正在生成面试题目...")
        generate_questions(analysis, resume_id)

        _update_status(resume_id, "COMPLETED", "分析完成")
    except Exception as e:
        _update_status(resume_id, "FAILED", str(e))


def _update_status(resume_id: int, status: str, message: str) -> None:
    """Update the status and progress_message for a resume record."""
    session = get_session()
    try:
        resume = session.get(Resume, resume_id)
        if resume:
            resume.status = status
            resume.progress_message = message
            session.commit()
    finally:
        session.close()


# ── Upload (async, returns immediately) ─────────────────────────

@app.post("/upload")
async def upload_resume(
    file: UploadFile = File(...),
    jd_text: str = Form(""),
    background_tasks: BackgroundTasks = None,
):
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
        resume = Resume(
            filename=file.filename,
            file_type=ext.lstrip("."),
            status="PENDING",
            progress_message="文件已上传，等待处理...",
        )
        session.add(resume)
        session.commit()
        resume_id = resume.id
    finally:
        session.close()

    # Fire-and-forget in thread pool
    asyncio.create_task(
        asyncio.to_thread(
            _run_pipeline, file_path, file.filename, resume_id, ext.lstrip("."), jd_text
        )
    )

    return {"resume_id": resume_id, "filename": file.filename, "status": "pending"}


# ── SSE progress stream ─────────────────────────────────────────

@app.get("/api/stream/{resume_id}")
async def stream_progress(resume_id: int):
    async def event_generator():
        while True:
            session = get_session()
            try:
                resume = session.get(Resume, resume_id)
                if not resume:
                    yield f"event: error\ndata: {json.dumps({'detail': '未找到该记录'})}\n\n"
                    break

                data = json.dumps({
                    "status": resume.status,
                    "message": resume.progress_message or "",
                })
                yield f"data: {data}\n\n"

                if resume.status in ("COMPLETED", "FAILED"):
                    break
            finally:
                session.close()

            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ── Pages ────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return render_html(request, "index.html")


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

            # Extract JD matching data from analysis_json
            _jd_data = {}
            if analysis.analysis_json:
                try:
                    _parsed = json.loads(analysis.analysis_json)
                    _jd_data = {
                        "jd_match_score": _parsed.get("jd_match_score"),
                        "match_highlights": _parsed.get("match_highlights", []),
                        "match_gaps": _parsed.get("match_gaps", []),
                        "hiring_recommendation": _parsed.get("hiring_recommendation", ""),
                    }
                except (json.JSONDecodeError, TypeError):
                    pass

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
                "status": resume.status,
                "progress_message": resume.progress_message or "",
                **_jd_data,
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
            "status": resume.status,
            "created_at": str(resume.uploaded_at) if resume.uploaded_at else "",
        }
    finally:
        session.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
