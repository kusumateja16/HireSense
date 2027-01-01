from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.models.user import User, UserRole
from app.models.approval_history import RecruiterApprovalHistory
from app.core.dependencies import require_role
from app.schemas.admin import (
    RecruiterApprovalRequest,
    ApprovalHistoryResponse
)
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

    previous_status = recruiter.approval_status
    new_status = approval_data.approval_status

    # Record only actual status changes.
    if previous_status != new_status:
        history_entry = RecruiterApprovalHistory(
            recruiter_id=recruiter.id,
            admin_id=admin_user.id,
            previous_status=previous_status,
            new_status=new_status
        )

        recruiter.approval_status = new_status
        db.add(history_entry)

        try:
            # Both changes are saved atomically.
            db.commit()
            db.refresh(recruiter)
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail="Could not update recruiter approval status"
            )

    return recruiter


@router.get(
    "/recruiters/{recruiter_id}/history",
    response_model=list[ApprovalHistoryResponse]
)
def get_recruiter_approval_history(
    recruiter_id: int,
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

    AdminUser = aliased(User)

    history_records = (
        db.query(RecruiterApprovalHistory, AdminUser)
        .join(
            AdminUser,
            RecruiterApprovalHistory.admin_id == AdminUser.id
        )
        .filter(
            RecruiterApprovalHistory.recruiter_id == recruiter_id
        )
        .order_by(
            RecruiterApprovalHistory.created_at.desc(),
            RecruiterApprovalHistory.id.desc()
        )
        .all()
    )

    return [
        ApprovalHistoryResponse(
            id=history.id,
            recruiter_id=history.recruiter_id,
            admin_id=history.admin_id,
            admin_name=admin.full_name,
            admin_email=admin.email,
            previous_status=history.previous_status,
            new_status=history.new_status,
            created_at=history.created_at
        )
        for history, admin in history_records
    ]
