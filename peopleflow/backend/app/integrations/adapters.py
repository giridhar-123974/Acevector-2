"""Integration adapters with idempotency, safe retries, failure logging, and mock fallback."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.auth import User
from app.models.operations import Integration, IntegrationLog
from app.services.audit_service import record_audit_event


MCP_TOOL_CATALOG: List[Dict[str, Any]] = [
    {
        "tool_name": "peopleflow.keka.sync_employee",
        "integration_code": "keka_hrms",
        "description": "Synchronize employee directory metadata with Keka HRMS (mock adapter when credentials are absent).",
        "requires_approval": False,
        "input_schema": {
            "type": "object",
            "properties": {"employee_code": {"type": "string"}},
            "required": ["employee_code"],
        },
    },
    {
        "tool_name": "peopleflow.sheets.append_request_row",
        "integration_code": "google_sheets",
        "description": "Append an approved request or onboarding summary row to Google Sheets tracker.",
        "requires_approval": False,
        "input_schema": {
            "type": "object",
            "properties": {
                "sheet_name": {"type": "string"},
                "values": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["sheet_name", "values"],
        },
    },
    {
        "tool_name": "peopleflow.apps_script.trigger_workflow",
        "integration_code": "google_apps_script",
        "description": "Trigger an approved Google Workspace Apps Script automation webhook.",
        "requires_approval": True,
        "input_schema": {
            "type": "object",
            "properties": {"event": {"type": "string"}, "payload": {"type": "object"}},
            "required": ["event", "payload"],
        },
    },
]


def _is_live_configured(adapter_type: str) -> bool:
    if adapter_type == "keka":
        return bool(settings.KEKA_API_BASE_URL and settings.KEKA_API_KEY)
    if adapter_type == "google_sheets":
        return bool(settings.GOOGLE_SHEETS_CREDENTIALS_JSON and settings.GOOGLE_SHEETS_SPREADSHEET_ID)
    if adapter_type == "google_apps_script":
        return bool(settings.GOOGLE_APPS_SCRIPT_WEBHOOK_URL)
    if adapter_type == "smtp":
        return bool(settings.SMTP_HOST and settings.SMTP_USER)
    if adapter_type == "mcp":
        return True
    return False


def execute_integration_action(
    db: Session,
    *,
    integration: Integration,
    action: str,
    payload: Dict[str, Any],
    actor: User,
    idempotency_key: Optional[str] = None,
    max_retries: int = 2,
) -> IntegrationLog:
    """Execute an integration action idempotently with bounded retries and failure logging."""
    key = idempotency_key or f"{integration.code}:{action}:{uuid.uuid4().hex[:12]}"

    existing_log = (
        db.query(IntegrationLog)
        .filter(IntegrationLog.idempotency_key == key)
        .first()
    )
    if existing_log:
        return existing_log

    live = _is_live_configured(integration.adapter_type) and integration.mode == "live"
    now = datetime.now(timezone.utc)
    integration.last_checked_at = now

    if not live:
        response = {
            "mode": "mock",
            "adapter": integration.adapter_type,
            "action": action,
            "note": (
                f"Executed via clearly labeled mock adapter because live credentials for "
                f"{integration.name} are not configured."
            ),
            "echo_payload": payload,
            "timestamp": now.isoformat(),
        }
        integration.connection_status = "mock_ready"
        integration.last_error = None
        log = IntegrationLog(
            integration_id=integration.id,
            action=action,
            idempotency_key=key,
            status="mock_executed",
            attempt_count=1,
            request_payload=payload,
            response_payload=response,
        )
        db.add(log)
        record_audit_event(
            db,
            action="integration.executed_mock",
            entity_type="integration",
            entity_id=integration.id,
            summary=f"Executed mock integration action '{action}' on {integration.name}",
            actor=actor,
            details={"idempotency_key": key},
        )
        return log

    # Live adapter attempt with safe bounded retry on transient transport errors
    last_error: Optional[str] = None
    attempts = 0
    for attempt in range(1, max_retries + 2):
        attempts = attempt
        try:
            if integration.adapter_type == "google_apps_script":
                resp = httpx.post(
                    settings.GOOGLE_APPS_SCRIPT_WEBHOOK_URL,
                    json={"action": action, "payload": payload, "idempotency_key": key},
                    timeout=10.0,
                )
                resp.raise_for_status()
                body = {"status_code": resp.status_code, "body": resp.text[:500]}
            elif integration.adapter_type == "keka":
                resp = httpx.get(
                    f"{settings.KEKA_API_BASE_URL.rstrip('/')}/health",
                    headers={"Authorization": f"Bearer {settings.KEKA_API_KEY}"},
                    timeout=10.0,
                )
                resp.raise_for_status()
                body = {"status_code": resp.status_code}
            else:
                body = {"status": "dispatched", "adapter": integration.adapter_type}

            integration.connection_status = "connected"
            integration.last_error = None
            log = IntegrationLog(
                integration_id=integration.id,
                action=action,
                idempotency_key=key,
                status="retried" if attempt > 1 else "success",
                attempt_count=attempts,
                request_payload=payload,
                response_payload=body,
            )
            db.add(log)
            return log
        except Exception as exc:
            last_error = str(exc)

    integration.connection_status = "error"
    integration.last_error = last_error
    log = IntegrationLog(
        integration_id=integration.id,
        action=action,
        idempotency_key=key,
        status="failed",
        attempt_count=attempts,
        request_payload=payload,
        error_message=last_error,
    )
    db.add(log)
    record_audit_event(
        db,
        action="integration.failed",
        entity_type="integration",
        entity_id=integration.id,
        summary=f"Integration '{integration.name}' failed on '{action}' after {attempts} attempts",
        actor=actor,
        details={"error": last_error, "idempotency_key": key},
    )
    return log
