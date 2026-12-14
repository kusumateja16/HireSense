from sqlalchemy import Column, Integer, DateTime, ForeignKey, String, Float, UniqueConstraint
from sqlalchemy.sql import func
from app.database import Base


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)

    candidate_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)

    status = Column(String(50), nullable=False, default="applied")
    match_score = Column(Float, nullable=True)

    applied_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("candidate_id", "job_id", name="unique_candidate_job"),
    )
