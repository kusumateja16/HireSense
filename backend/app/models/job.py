from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.sql import func
from app.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    recruiter_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    title = Column(String(150), nullable=False)
    company = Column(String(150), nullable=False)
    location = Column(String(150), nullable=True)
    job_type = Column(String(50), nullable=True)

    description = Column(Text, nullable=False)
    required_skills = Column(Text, nullable=True)
    experience_level = Column(String(100), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
