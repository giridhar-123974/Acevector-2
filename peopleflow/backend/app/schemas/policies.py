"""Pydantic schemas for Company Policy Knowledge Base and RAG Q&A."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PolicyCreateText(BaseModel):
    code: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=2, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    description: Optional[str] = None
    department_owner: str = Field(default="HR")
    content_text: str = Field(min_length=20)
    publish_immediately: bool = False


class PolicyVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    policy_id: int
    version_number: int
    file_name: Optional[str] = None
    file_type: str
    approval_status: str
    is_published: bool
    published_at: Optional[datetime] = None
    created_at: datetime
    extracted_text: Optional[str] = None


class PolicyOut(BaseModel):
    id: int
    code: str
    title: str
    category: str
    description: Optional[str] = None
    department_owner: str
    is_active: bool
    current_version_id: Optional[int] = None
    versions: List[PolicyVersionOut] = []
    created_at: datetime


class PolicyAskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class PolicyCitationOut(BaseModel):
    policy_id: int
    policy_code: str
    policy_title: str
    category: str
    version_number: int
    section_title: str
    excerpt: str
    score: float


class PolicySuggestedAction(BaseModel):
    label: str
    route: str
    request_template: str


class PolicyAskResponse(BaseModel):
    answered: bool
    answer: str
    citations: List[PolicyCitationOut]
    suggest_create_request: bool
    suggested_action: Optional[PolicySuggestedAction] = None
