"""Company Policy Knowledge Base management, versioning, publishing, and RAG Q&A endpoints."""

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.ai.rag import answer_policy_question, extract_text_from_bytes, index_policy_version
from app.api.deps import get_client_ip, get_user_permissions, require_permissions
from app.core.config import settings
from app.core.database import get_db, transactional_session
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, PeopleFlowError
from app.models.auth import User
from app.models.knowledge import Policy, PolicyVersion
from app.schemas.policies import (
    PolicyAskRequest,
    PolicyAskResponse,
    PolicyCreateText,
    PolicyOut,
    PolicyVersionOut,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/policies", tags=["Policies & Knowledge Base"])

ALLOWED_POLICY_EXTENSIONS = {".pdf", ".docx", ".md", ".txt"}


def _serialize_policy(policy: Policy, include_unpublished: bool) -> PolicyOut:
    versions = [
        PolicyVersionOut.model_validate(v)
        for v in policy.versions
        if include_unpublished or (v.approval_status == "Approved" and v.is_published)
    ]
    return PolicyOut(
        id=policy.id,
        code=policy.code,
        title=policy.title,
        category=policy.category,
        description=policy.description,
        department_owner=policy.department_owner,
        is_active=policy.is_active,
        current_version_id=policy.current_version_id,
        versions=versions,
        created_at=policy.created_at,
    )


@router.get("", response_model=List[PolicyOut])
def list_policies(
    category: Optional[str] = Query(default=None),
    include_drafts: bool = Query(default=False),
    current_user: User = Depends(require_permissions("policies:read")),
    db: Session = Depends(get_db),
):
    """List company policies; drafts are hidden unless the caller has policies:manage permission."""
    perms = get_user_permissions(current_user)
    can_manage = "policies:manage" in perms
    show_unpublished = include_drafts and can_manage

    query = db.query(Policy).filter(Policy.is_active.is_(True))
    if category:
        query = query.filter(Policy.category == category)
    policies = query.order_by(Policy.category.asc(), Policy.title.asc()).all()

    results = []
    for p in policies:
        serialized = _serialize_policy(p, include_unpublished=show_unpublished)
        if show_unpublished or serialized.versions:
            results.append(serialized)
    return results


@router.post("/text", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
def create_policy_from_text(
    request: Request,
    payload: PolicyCreateText,
    current_user: User = Depends(require_permissions("policies:manage")),
    db: Session = Depends(get_db),
):
    """Create a policy or add a new version from markdown/text content."""
    perms = get_user_permissions(current_user)
    if payload.publish_immediately and "policies:publish" not in perms:
        raise ForbiddenError("Publishing a policy requires policies:publish permission (HR Manager / Super Admin).")

    code_upper = payload.code.upper().strip()
    now = datetime.now(timezone.utc)

    with transactional_session(db):
        policy = db.query(Policy).filter(Policy.code == code_upper).first()
        if not policy:
            policy = Policy(
                code=code_upper,
                title=payload.title,
                category=payload.category,
                description=payload.description,
                department_owner=payload.department_owner,
            )
            db.add(policy)
            db.flush()

        next_version_num = (
            max([v.version_number for v in policy.versions], default=0) + 1
        )
        version = PolicyVersion(
            policy_id=policy.id,
            version_number=next_version_num,
            file_name=f"{code_upper.lower()}_v{next_version_num}.md",
            file_type="markdown",
            extracted_text=payload.content_text.strip(),
            approval_status="Approved" if payload.publish_immediately else "Draft",
            is_published=payload.publish_immediately,
            uploaded_by_user_id=current_user.id,
            approved_by_user_id=current_user.id if payload.publish_immediately else None,
            published_at=now if payload.publish_immediately else None,
        )
        db.add(version)
        db.flush()

        chunk_count = index_policy_version(db, version)
        if payload.publish_immediately:
            policy.current_version_id = version.id

        record_audit_event(
            db,
            action="policy.version_created",
            entity_type="policy_version",
            entity_id=version.id,
            summary=f"Created {policy.title} v{version.version_number} ({chunk_count} chunks indexed)",
            actor=current_user,
            details={"published": payload.publish_immediately},
            ip_address=get_client_ip(request),
        )

    db.refresh(policy)
    return _serialize_policy(policy, include_unpublished=True)


@router.post("/upload", response_model=PolicyOut, status_code=status.HTTP_201_CREATED)
async def upload_policy_document(
    request: Request,
    code: str = Form(...),
    title: str = Form(...),
    category: str = Form(...),
    description: Optional[str] = Form(default=None),
    department_owner: str = Form(default="HR"),
    publish_immediately: bool = Form(default=False),
    file: UploadFile = File(...),
    current_user: User = Depends(require_permissions("policies:manage")),
    db: Session = Depends(get_db),
):
    """Upload a PDF, DOCX, Markdown, or TXT policy document, extract text, and index embeddings."""
    perms = get_user_permissions(current_user)
    if publish_immediately and "policies:publish" not in perms:
        raise ForbiddenError("Publishing requires policies:publish permission.")

    filename = Path(file.filename or "policy.txt").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_POLICY_EXTENSIONS:
        raise PeopleFlowError("Unsupported policy file format. Upload PDF, DOCX, MD, or TXT.")

    raw_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise PeopleFlowError(f"Policy file exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")

    extracted_text, file_type = extract_text_from_bytes(filename, raw_bytes)
    if len(extracted_text.strip()) < 10:
        raise PeopleFlowError("Could not extract readable text from the uploaded document.")

    code_upper = code.upper().strip()
    upload_dir = Path(settings.UPLOAD_DIR) / "policies" / code_upper
    upload_dir.mkdir(parents=True, exist_ok=True)
    storage_path = upload_dir / f"{uuid.uuid4().hex[:8]}_{filename}"
    storage_path.write_bytes(raw_bytes)
    now = datetime.now(timezone.utc)

    with transactional_session(db):
        policy = db.query(Policy).filter(Policy.code == code_upper).first()
        if not policy:
            policy = Policy(
                code=code_upper,
                title=title,
                category=category,
                description=description,
                department_owner=department_owner,
            )
            db.add(policy)
            db.flush()

        next_version = max([v.version_number for v in policy.versions], default=0) + 1
        version = PolicyVersion(
            policy_id=policy.id,
            version_number=next_version,
            file_name=filename,
            file_type=file_type,
            storage_path=str(storage_path),
            extracted_text=extracted_text,
            approval_status="Approved" if publish_immediately else "Draft",
            is_published=publish_immediately,
            uploaded_by_user_id=current_user.id,
            approved_by_user_id=current_user.id if publish_immediately else None,
            published_at=now if publish_immediately else None,
        )
        db.add(version)
        db.flush()
        chunk_count = index_policy_version(db, version)
        if publish_immediately:
            policy.current_version_id = version.id

        record_audit_event(
            db,
            action="policy.uploaded",
            entity_type="policy_version",
            entity_id=version.id,
            summary=f"Uploaded {filename} for {policy.title} v{next_version} ({chunk_count} chunks)",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(policy)
    return _serialize_policy(policy, include_unpublished=True)


@router.post("/versions/{version_id}/publish", response_model=PolicyVersionOut)
def publish_policy_version(
    request: Request,
    version_id: int,
    current_user: User = Depends(require_permissions("policies:publish")),
    db: Session = Depends(get_db),
):
    """Approve and publish a specific policy version for authoritative employee RAG answers."""
    version = db.query(PolicyVersion).filter(PolicyVersion.id == version_id).first()
    if not version:
        raise NotFoundError("Policy Version")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        # Archive previously published versions of the same policy
        for sibling in version.policy.versions:
            if sibling.id != version.id and sibling.is_published:
                sibling.is_published = False
                sibling.approval_status = "Archived"

        version.approval_status = "Approved"
        version.is_published = True
        version.approved_by_user_id = current_user.id
        version.published_at = now
        version.policy.current_version_id = version.id

        record_audit_event(
            db,
            action="policy.published",
            entity_type="policy_version",
            entity_id=version.id,
            summary=f"Published {version.policy.title} v{version.version_number}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(version)
    return PolicyVersionOut.model_validate(version)


@router.post("/ask", response_model=PolicyAskResponse)
def ask_policy(
    payload: PolicyAskRequest,
    _current_user: User = Depends(require_permissions("policies:read")),
    db: Session = Depends(get_db),
):
    """Answer an employee policy question using RAG strictly over approved, published policies."""
    result = answer_policy_question(db, payload.question)
    return PolicyAskResponse(**result)
