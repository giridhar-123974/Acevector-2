"""AI ProblemRadar operational intelligence analyzer over live database records."""

from collections import defaultdict
from datetime import date, datetime, timezone
import re
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.requests import EmployeeRequest, Ticket
from app.models.tasks import Task
from app.models.workflows import Approval


_ISSUE_STOPWORDS = {
    "i", "my", "the", "a", "an", "to", "for", "of", "in", "on", "is", "are",
    "cannot", "cant", "can't", "need", "want", "please", "help", "with", "since",
    "today", "this", "morning", "work", "company", "request", "issue", "problem",
    "access", "get", "have", "from", "not", "working",
}


def _extract_topic_key(text: str, category: str) -> str:
    tokens = [
        t for t in re.findall(r"[a-z0-9]+", text.lower())
        if t not in _ISSUE_STOPWORDS and len(t) > 2
    ]
    # Look for salient tool/topic terms first
    salient_terms = [
        "figma", "email", "outlook", "vpn", "sso", "mfa", "2fa", "laptop", "macbook",
        "jira", "github", "slack", "wifi", "printer", "payslip", "salary", "tax",
        "reimbursement", "air conditioning", "chair", "badge", "onboarding", "leave",
    ]
    joined = f" {text.lower()} "
    for term in salient_terms:
        if f" {term} " in joined or term in tokens:
            return f"{category}: {term.title()}"
    if tokens:
        return f"{category}: {tokens[0].title()}"
    return category


def analyze_operational_problems(db: Session) -> Dict[str, Any]:
    """Scan persisted requests, tickets, tasks, and approvals for recurring issues and bottlenecks."""
    now = datetime.now(timezone.utc)
    today = date.today()

    open_tickets = (
        db.query(Ticket)
        .filter(Ticket.status.notin_(["Closed", "Rejected"]))
        .order_by(Ticket.created_at.desc())
        .all()
    )
    all_requests = db.query(EmployeeRequest).order_by(EmployeeRequest.created_at.desc()).all()
    active_tasks = db.query(Task).filter(Task.deleted_at.is_(None)).all()
    pending_approvals = db.query(Approval).filter(Approval.status == "Pending").all()

    clusters: List[Dict[str, Any]] = []

    # 1. Repeated complaints / technical issues across tickets & requests
    topic_groups: Dict[str, List[Ticket]] = defaultdict(list)
    for t in open_tickets:
        topic = _extract_topic_key(f"{t.title} {t.description}", t.category)
        topic_groups[topic].append(t)

    for topic, group in topic_groups.items():
        if len(group) >= 2:
            dept_name = group[0].department.name if group[0].department else "Operations"
            unique_employees = len({t.employee_id for t in group})
            clusters.append({
                "id": f"cluster-{topic.lower().replace(' ', '-').replace(':', '')}",
                "signal_type": "Repeated Issue Cluster",
                "severity": "High" if len(group) >= 3 else "Medium",
                "title": f"Recurring reports around '{topic}' ({len(group)} reports)",
                "department": dept_name,
                "report_count": len(group),
                "affected_employees": unique_employees,
                "summary": (
                    f"{len(group)} requests from {unique_employees} employee(s) share a common pattern "
                    f"under {dept_name} ({topic})."
                ),
                "recommended_action": (
                    f"Assign {dept_name} lead to investigate root cause for {topic}, publish a proactive "
                    f"status bulletin or SOP update, and batch-resolve linked tickets."
                ),
                "requires_human_review": True,
                "evidence_refs": [t.ticket_number for t in group[:6]],
            })

    # 2. Frequently blocked or overdue tasks
    blocked_tasks = [t for t in active_tasks if t.status == "Blocked"]
    if blocked_tasks:
        dept_blockers: Dict[str, List[Task]] = defaultdict(list)
        for t in blocked_tasks:
            dname = t.department.name if t.department else "General"
            dept_blockers[dname].append(t)
        for dname, b_list in dept_blockers.items():
            clusters.append({
                "id": f"blocked-{dname.lower().replace(' ', '-')}",
                "signal_type": "Blocked Work Pattern",
                "severity": "High" if len(b_list) >= 2 else "Medium",
                "title": f"{len(b_list)} blocked task(s) in {dname}",
                "department": dname,
                "report_count": len(b_list),
                "affected_employees": len({t.assigned_to_employee_id for t in b_list}),
                "summary": "Tasks flagged as Blocked: " + "; ".join(
                    f"{t.task_number} ({t.blocker_reason or 'Dependency blocker'})" for t in b_list[:3]
                ),
                "recommended_action": (
                    f"Department Manager in {dname} should review reported blockers and reassign dependencies or escalate."
                ),
                "requires_human_review": True,
                "evidence_refs": [t.task_number for t in b_list[:6]],
            })

    overdue_tasks = [
        t for t in active_tasks
        if t.due_date and t.due_date < today and t.status not in {"Completed", "Cancelled"}
    ]
    if overdue_tasks:
        clusters.append({
            "id": "overdue-tasks",
            "signal_type": "Deadline Slippage",
            "severity": "High" if len(overdue_tasks) >= 3 else "Medium",
            "title": f"{len(overdue_tasks)} overdue task(s) requiring attention",
            "department": "Cross-Department",
            "report_count": len(overdue_tasks),
            "affected_employees": len({t.assigned_to_employee_id for t in overdue_tasks}),
            "summary": "Active tasks past their due date across teams.",
            "recommended_action": "Review workload priorities with assigning managers and adjust deadlines or rebalance assignments.",
            "requires_human_review": True,
            "evidence_refs": [t.task_number for t in overdue_tasks[:6]],
        })

    # 3. Approval bottlenecks
    delayed_approvals = []
    for app in pending_approvals:
        created = app.created_at if app.created_at.tzinfo else app.created_at.replace(tzinfo=timezone.utc)
        age_hours = (now - created).total_seconds() / 3600.0
        if age_hours >= 24 or app.escalated_at is not None:
            delayed_approvals.append(app)
    if delayed_approvals or len(pending_approvals) >= 4:
        target_list = delayed_approvals if delayed_approvals else pending_approvals
        clusters.append({
            "id": "approval-bottleneck",
            "signal_type": "Approval Bottleneck",
            "severity": "Medium",
            "title": f"{len(target_list)} pending approval(s) slowing workflow throughput",
            "department": "Management / Approvals",
            "report_count": len(target_list),
            "affected_employees": len({a.requester_employee_id for a in target_list}),
            "summary": "Pending approvals waiting for manager or finance review.",
            "recommended_action": "Trigger SLA reminder sweep or delegate backup approvers for overdue approvals.",
            "requires_human_review": True,
            "evidence_refs": [f"APR-{a.id}" for a in target_list[:6]],
        })

    # 4. Department workload imbalance
    dept_open_counts: Dict[str, int] = defaultdict(int)
    for t in open_tickets:
        if t.status not in {"Resolved", "Closed"}:
            dname = t.department.name if t.department else "Unassigned"
            dept_open_counts[dname] += 1
    if len(dept_open_counts) >= 2:
        avg_load = sum(dept_open_counts.values()) / len(dept_open_counts)
        for dname, cnt in dept_open_counts.items():
            if cnt >= max(3, avg_load * 1.6):
                clusters.append({
                    "id": f"workload-{dname.lower().replace(' ', '-')}",
                    "signal_type": "Workload Imbalance",
                    "severity": "Medium",
                    "title": f"High open ticket concentration in {dname} ({cnt} open)",
                    "department": dname,
                    "report_count": cnt,
                    "affected_employees": cnt,
                    "summary": f"{dname} holds {cnt} open requests compared to an org average of {avg_load:.1f}.",
                    "recommended_action": f"Consider temporary triage support or self-service automation for top {dname} FAQ topics.",
                    "requires_human_review": True,
                    "evidence_refs": [t.ticket_number for t in open_tickets if t.department and t.department.name == dname][:5],
                })

    # 5. Frequent FAQ / automation candidates from policy-related requests
    faq_reqs = [r for r in all_requests if "Policy" in r.category or "Payslip" in r.category]
    if len(faq_reqs) >= 2:
        clusters.append({
            "id": "automation-faq",
            "signal_type": "Automation Opportunity",
            "severity": "Low",
            "title": f"{len(faq_reqs)} repetitive policy/payroll queries eligible for AI self-service",
            "department": "HR / Payroll",
            "report_count": len(faq_reqs),
            "affected_employees": len({r.employee_id for r in faq_reqs}),
            "summary": "Employees are submitting manual tickets for questions covered by approved Knowledge Base SOPs.",
            "recommended_action": "Highlight Policy RAG quick-answer links before ticket creation for leave and payslip topics.",
            "requires_human_review": True,
            "evidence_refs": [r.request_number for r in faq_reqs[:5]],
        })

    severity_rank = {"High": 0, "Medium": 1, "Low": 2}
    clusters.sort(key=lambda c: (severity_rank.get(c["severity"], 3), -c["report_count"]))

    return {
        "generated_at": now.isoformat(),
        "total_signals": len(clusters),
        "high_severity_count": sum(1 for c in clusters if c["severity"] == "High"),
        "signals": clusters,
    }
