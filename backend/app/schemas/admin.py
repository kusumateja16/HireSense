from typing import Literal

from pydantic import BaseModel


class RecruiterApprovalRequest(BaseModel):
    approval_status: Literal["approved", "rejected"]
