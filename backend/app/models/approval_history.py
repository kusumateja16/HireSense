from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    CheckConstraint
)
from sqlalchemy.sql import func

from app.database import Base


class RecruiterApprovalHistory(Base):
    __tablename__ = "recruiter_approval_history"

    __table_args__ = (
        CheckConstraint(
            "previous_status IN ('pending', 'approved', 'rejected')",
            name="check_previous_approval_status"
        ),
        CheckConstraint(
            "new_status IN ('pending', 'approved', 'rejected')",
            name="check_new_approval_status"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    recruiter_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    admin_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    previous_status = Column(String(20), nullable=False)
    new_status = Column(String(20), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
