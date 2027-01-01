from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.core.dependencies import require_role
from app.schemas.admin import RecruiterApprovalRequest
from app.schemas.auth import UserResponse


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"]
)


@router.get(
    "/recruiters",
    response_model=list[UserResponse]
)
def list_recruiters(
    approval_status: Literal[
        "pending", "approved", "rejected"
    ] = "pending",
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role(UserRole.ADMIN))
):
    recruiters = db.query(User).filter(
        User.role == UserRole.RECRUITER,
        User.approval_status == approval_status
    ).order_by(User.created_at.desc()).all()

    return recruiters


@router.patch(
    "/recruiters/{recruiter_id}/approval",
    response_model=UserResponse
)
def update_recruiter_approval(
    recruiter_id: int,
    approval_data: RecruiterApprovalRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role(UserRole.ADMIN))
):
    recruiter = db.query(User).filter(
        User.id == recruiter_id,
        User.role == UserRole.RECRUITER
    ).first()

    if recruiter is None:
        raise HTTPException(
            status_code=404,
            detail="Recruiter account not found"
        )

    recruiter.approval_status = approval_data.approval_status

    try:
        db.commit()
        db.refresh(recruiter)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update recruiter approval status"
        )

    return recruiter
