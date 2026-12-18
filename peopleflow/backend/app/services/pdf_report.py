"""PDF executive summary generator for PeopleFlow AI analytics reports."""

import io
from typing import Any, Dict

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def build_analytics_pdf(summary: Dict[str, Any]) -> bytes:
    """Render a clean PDF operations summary from live analytics data."""
    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    y = height - 24 * mm

    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(20 * mm, y, "PeopleFlow AI - Operations & Workforce Report")
    y -= 8 * mm

    pdf.setFont("Helvetica", 10)
    pdf.drawString(20 * mm, y, "Generated directly from live database records.")
    y -= 12 * mm

    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(20 * mm, y, "Executive Summary KPIs")
    y -= 7 * mm

    pdf.setFont("Helvetica", 10)
    kpis = [
        f"Workforce: {summary['total_employees']} total employees ({summary['active_employees']} active, {summary['new_joiners']} new joiners)",
        f"Work Tasks: {summary['total_tasks']} total | {summary['completed_tasks']} completed | {summary['blocked_tasks']} blocked | {summary['overdue_tasks']} overdue",
        f"Task Completion Rate: {summary['task_completion_rate_pct']}% | Avg Completion Time: {summary['avg_task_completion_hours']} hrs",
        f"Employee Requests: {summary['total_requests']} total | {summary['open_requests']} open | {summary['resolved_requests']} resolved",
        f"Pending Approvals: {summary['pending_approvals']} | Avg Approval Wait: {summary['avg_approval_wait_hours']} hrs",
        f"AI Classification Accuracy: {summary['ai_classification_accuracy_pct']}% | Onboarding Completion: {summary['onboarding_completion_rate_pct']}%",
    ]
    for line in kpis:
        pdf.drawString(22 * mm, y, f"- {line}")
        y -= 6 * mm

    y -= 6 * mm
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(20 * mm, y, "Department Task Distribution")
    y -= 7 * mm

    pdf.setFont("Helvetica", 10)
    for item in summary.get("task_department_distribution", []):
        if y < 25 * mm:
            pdf.showPage()
            y = height - 24 * mm
        pdf.drawString(22 * mm, y, f"- {item['department']}: {item['count']} task(s)")
        y -= 5.5 * mm

    y -= 6 * mm
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(20 * mm, y, "Request Category Distribution")
    y -= 7 * mm

    pdf.setFont("Helvetica", 10)
    for item in summary.get("category_distribution", []):
        if y < 25 * mm:
            pdf.showPage()
            y = height - 24 * mm
        pdf.drawString(22 * mm, y, f"- {item['category']}: {item['count']} request(s)")
        y -= 5.5 * mm

    pdf.save()
    buf.seek(0)
    return buf.getvalue()
