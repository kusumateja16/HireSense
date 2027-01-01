from math import ceil
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, aliased

from app.database import get_db
from app.models.user import User, UserRole
from app.models.approval_history import RecruiterApprovalHistory
from app.core.dependencies import require_role
from app.schemas.admin import (
    RecruiterApprovalRequest,
    ApprovalHistoryResponse,
    RecruiterListResponse
)
from app.schemas.auth import UserResponse


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"]
)


@router.get(
    "/recruiters",
    response_model=RecruiterListResponse
)
def list_recruiters(
    approval_status: Literal[
        "pending", "approved", "rejected"
    ] = "pending",
    search: str | None = Query(
        default=None,
        min_length=1,
        max_length=100
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_role(UserRole.ADMIN))
):
    filters = [
        User.role == UserRole.RECRUITER,
        User.approval_status == approval_status
    ]

    search_term = (search or "").strip()

    if search_term:
        filters.append(
            or_(
                User.full_name.ilike(f"%{search_term}%"),
                User.email.ilike(f"%{search_term}%")
            )
        )

    query = db.query(User).filter(*filters)

    total = query.count()

    recruiters = (
        query.order_by(
            User.created_at.desc(),
            User.id.desc()
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    total_pages = ceil(total / page_size) if total else 0

    return {
        "items": recruiters,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages
    }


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
