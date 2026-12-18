"""Integration management, execution logs, and MCP-compatible tool endpoints."""

from typing import Any, Dict

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_any_permission, require_permissions
from app.core.database import get_db, transactional_session
from app.core.exceptions import NotFoundError, PeopleFlowError
from app.integrations.adapters import MCP_TOOL_CATALOG, execute_integration_action
from app.models.auth import User
from app.models.operations import Integration, IntegrationLog
from app.schemas.operations import IntegrationExecuteIn

router = APIRouter(prefix="/integrations", tags=["Integrations & MCP"])


class McpInvokeIn(BaseModel):
    tool_name: str
    arguments: Dict[str, Any] = {}
    idempotency_key: str | None = None


@router.get("")
def list_integrations(
    _current_user: User = Depends(require_any_permission("integrations:read", "integrations:manage", "workflows:read")),
    db: Session = Depends(get_db),
):
    items = db.query(Integration).order_by(Integration.id.asc()).all()
    return [
        {
            "id": i.id,
            "code": i.code,
            "name": i.name,
            "category": i.category,
            "adapter_type": i.adapter_type,
            "mode": i.mode,
            "is_enabled": i.is_enabled,
            "connection_status": i.connection_status,
            "last_checked_at": i.last_checked_at,
            "last_error": i.last_error,
        }
        for i in items
    ]


@router.get("/logs")
def list_integration_logs(
    _current_user: User = Depends(require_any_permission("integrations:read", "integrations:manage")),
    db: Session = Depends(get_db),
):
    logs = db.query(IntegrationLog).order_by(IntegrationLog.created_at.desc()).limit(100).all()
    return [
        {
            "id": lg.id,
            "integration_id": lg.integration_id,
            "action": lg.action,
            "idempotency_key": lg.idempotency_key,
            "status": lg.status,
            "attempt_count": lg.attempt_count,
            "response_payload": lg.response_payload,
            "error_message": lg.error_message,
            "created_at": lg.created_at,
        }
        for lg in logs
    ]


@router.post("/{code}/execute")
def execute_integration(
    code: str,
    payload: IntegrationExecuteIn,
    current_user: User = Depends(require_permissions("integrations:manage")),
    db: Session = Depends(get_db),
):
    integration = db.query(Integration).filter(Integration.code == code).first()
    if not integration:
        raise NotFoundError("Integration")
    if not integration.is_enabled:
        raise PeopleFlowError("Integration is disabled.")

    with transactional_session(db):
        log = execute_integration_action(
            db,
            integration=integration,
            action=payload.action,
            payload=payload.payload,
            actor=current_user,
            idempotency_key=payload.idempotency_key,
        )
    db.refresh(log)
    return {
        "id": log.id,
        "status": log.status,
        "attempt_count": log.attempt_count,
        "idempotency_key": log.idempotency_key,
        "response_payload": log.response_payload,
        "error_message": log.error_message,
    }


@router.get("/mcp/tools")
def list_mcp_tools(
    _current_user: User = Depends(require_any_permission("integrations:read", "integrations:manage")),
):
    return {"protocol": "mcp-compatible-v1", "tools": MCP_TOOL_CATALOG}


@router.post("/mcp/invoke")
def invoke_mcp_tool(
    payload: McpInvokeIn,
    current_user: User = Depends(require_permissions("integrations:manage")),
    db: Session = Depends(get_db),
):
    tool = next((t for t in MCP_TOOL_CATALOG if t["tool_name"] == payload.tool_name), None)
    if not tool:
        raise NotFoundError("MCP Tool")

    integration = db.query(Integration).filter(Integration.code == tool["integration_code"]).first()
    if not integration:
        raise NotFoundError("Backing Integration")

    with transactional_session(db):
        log = execute_integration_action(
            db,
            integration=integration,
            action=f"mcp:{tool['tool_name']}",
            payload=payload.arguments,
            actor=current_user,
            idempotency_key=payload.idempotency_key,
        )
    db.refresh(log)
    return {
        "tool_name": payload.tool_name,
        "execution_status": log.status,
        "idempotency_key": log.idempotency_key,
        "result": log.response_payload,
    }
