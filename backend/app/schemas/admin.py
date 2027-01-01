from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.auth import UserResponse


class RecruiterApprovalRequest(BaseModel):
    approval_status: Literal["approved", "rejected"]


class ApprovalHistoryResponse(BaseModel):
    id: int
    recruiter_id: int
    admin_id: int
    admin_name: str
    admin_email: str
    previous_status: str
    new_status: str
    created_at: datetime


class RecruiterListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
