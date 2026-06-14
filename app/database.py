import os
from dotenv import load_dotenv
from sqlalchemy import Column, Integer, String, Text, DateTime, func, create_engine, ForeignKey
from sqlalchemy.orm import DeclarativeBase

load_dotenv()


class Base(DeclarativeBase):
    pass


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(10), nullable=False)
    uploaded_at = Column(DateTime, server_default=func.now())
    status = Column(String(20), nullable=False, default="PENDING")
    progress_message = Column(Text, nullable=True)


class AnalysisResult(Base):
    __tablename__ = "analysis_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    raw_text = Column(Text, nullable=True)
    name = Column(String(100), nullable=True)
    title = Column(String(200), nullable=True)
    years_of_experience = Column(String(50), nullable=True)
    skills = Column(Text, nullable=True)
    work_experience = Column(Text, nullable=True)
    projects = Column(Text, nullable=True)
    education = Column(Text, nullable=True)
    key_strengths = Column(Text, nullable=True)
    potential_gaps = Column(Text, nullable=True)
    analysis_json = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class Question(Base):
    __tablename__ = "questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="CASCADE"), nullable=False)
    question_text = Column(Text, nullable=False)
    category = Column(String(20), nullable=False)
    difficulty = Column(String(10), nullable=False, default="medium")
    topic_area = Column(String(100), nullable=True)
    answer_text = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


def _get_db_url() -> str:
    if os.getenv("USE_SQLITE", "").strip() in ("1", "true", "yes"):
        _db_dir = os.path.dirname(os.path.abspath(__file__))
        return "sqlite:///" + os.path.join(_db_dir, "..", "resume_analysis.db").replace(os.sep, "/")

    host = os.getenv("PG_HOST", "localhost")
    port = os.getenv("PG_PORT", "5432")
    user = os.getenv("PG_USER", "postgres")
    password = os.getenv("PG_PASSWORD", "admin2026")
    database = os.getenv("PG_DATABASE", "resume_analyzer")
    return "postgresql://" + user + ":" + password + "@" + host + ":" + port + "/" + database


DB_URL = _get_db_url()


def get_engine():
    return create_engine(DB_URL, echo=False, pool_pre_ping=True)


def init_db():
    engine = get_engine()
    Base.metadata.create_all(engine)
    return engine


def get_session():
    from sqlalchemy.orm import sessionmaker
    engine = get_engine()
    Session = sessionmaker(bind=engine)
    return Session()
