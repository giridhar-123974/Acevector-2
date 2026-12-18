"""Structured employee request classification with LLM + deterministic rule engine."""

import re
from dataclasses import asdict, dataclass
from typing import Dict, List, Optional, Tuple

from app.ai.provider import ai_client

ALLOWED_DEPARTMENTS = {
    "HR",
    "IT",
    "Admin",
    "Finance",
    "Payroll",
    "Learning and Development",
}

ALLOWED_PRIORITIES = {"Low", "Normal", "High", "Urgent"}

# Backend business rules: categories that ALWAYS require human approval regardless of AI output
APPROVAL_REQUIRED_CATEGORIES = {
    "Hardware Request",
    "Software Access",
    "Leave Request",
    "Work From Home Request",
    "Reimbursement Request",
    "Employee Document Request",
    "DSAR Request",
}

SLASH_DEPARTMENT_HINTS: Dict[str, str] = {
    "/hr": "HR",
    "/it": "IT",
    "/admin": "Admin",
    "/finance": "Finance",
    "/payroll": "Payroll",
    "/onboarding": "HR",
    "/policies": "HR",
    "/ld": "Learning and Development",
}


@dataclass
class ClassificationResult:
    department: str
    category: str
    priority: str
    requires_approval: bool
    reason: str
    confidence: float
    provider_used: str

    def to_dict(self) -> Dict:
        return asdict(self)


# Rule-based patterns: (department, category, default_requires_approval, keywords, reason_template)
_CLASSIFICATION_RULES: List[Tuple[str, str, bool, List[str], str]] = [
    (
        "IT",
        "Hardware Request",
        True,
        [
            "laptop", "macbook", "monitor", "keyboard", "mouse", "headset", "charger",
            "docking station", "hardware", "desktop", "webcam", "replace my laptop",
        ],
        "Employee is requesting company IT hardware or peripherals",
    ),
    (
        "IT",
        "Software Access",
        True,
        [
            "software", "license", "figma", "jira", "github", "slack", "notion", "aws",
            "vpn", "access to", "provision", "saas", "adobe", "postman", "ide",
        ],
        "Employee needs access or licensing for a software application or system",
    ),
    (
        "IT",
        "Access & Account Issue",
        False,
        [
            "email", "password", "locked out", "cannot access", "can't access", "login",
            "mfa", "2fa", "sso", "wifi", "network", "outlook", "gmail", "crash", "bug",
            "broken screen", "printer", "it problem",
        ],
        "Employee is reporting an IT account, email, connectivity, or technical issue",
    ),
    (
        "Payroll",
        "Payslip & Salary Support",
        False,
        [
            "payslip", "pay slip", "salary", "deduction", "tds", "tax", "form 16",
            "pf", "provident fund", "bank details", "bank account", "credit date",
            "payroll", "bonus", "ctc",
        ],
        "Employee has a payroll, payslip, tax, deduction, or salary bank detail query",
    ),
    (
        "Finance",
        "Reimbursement Request",
        True,
        [
            "reimburse", "reimbursement", "expense", "claim", "travel bill",
            "hotel bill", "flight", "invoice", "receipt", "client dinner", "internet bill",
        ],
        "Employee is submitting or inquiring about an expense reimbursement claim",
    ),
    (
        "HR",
        "Leave Request",
        True,
        [
            "leave", "vacation", "pto", "sick day", "time off", "casual leave",
            "annual leave", "parental leave", "maternity", "paternity", "day off",
        ],
        "Employee wants to apply for or modify time off / leave",
    ),
    (
        "HR",
        "Work From Home Request",
        True,
        [
            "work from home", "wfh", "remote work", "telecommute", "hybrid",
        ],
        "Employee is requesting a work-from-home or remote work arrangement",
    ),
    (
        "HR",
        "Employee Document Request",
        True,
        [
            "experience letter", "relieving letter", "bonafide", "employment verification",
            "address proof", "noc", "visa letter", "salary certificate", "document request",
        ],
        "Employee is requesting an official HR employment document",
    ),
    (
        "HR",
        "DSAR Request",
        True,
        [
            "personal data", "dsar", "gdpr", "data access", "data export", "privacy request",
            "delete my data", "rectify my data", "subject access",
        ],
        "Employee or data subject is submitting a personal data access or privacy request",
    ),
    (
        "HR",
        "Onboarding Support",
        False,
        [
            "onboarding", "new joiner", "induction", "pre-onboarding", "joining date",
            "offer letter", "welcome kit",
        ],
        "Request relates to employee onboarding tasks or joining coordination",
    ),
    (
        "HR",
        "HR Policy & General Inquiry",
        False,
        [
            "policy", "handbook", "benefit", "insurance", "appraisal", "grievance",
            "probation", "holiday calendar", "transfer", "resignation", "hr",
        ],
        "Employee has an HR policy, benefits, or general people operations inquiry",
    ),
    (
        "Admin",
        "Workplace & Maintenance",
        False,
        [
            "maintenance", "air conditioning", "ac ", "chair", "desk", "parking",
            "id card", "badge", "cafeteria", "pantry", "cleaning", "meeting room",
            "locker", "office", "facility", "leak", "light", "restroom", "security gate",
        ],
        "Employee is reporting an office facility, workspace, or maintenance issue",
    ),
    (
        "Learning and Development",
        "Training & Certification",
        True,
        [
            "training", "course", "certification", "workshop", "udemy", "coursera",
            "upskilling", "conference", "lms", "learning", "assessment",
        ],
        "Employee is requesting training, LMS access, or learning sponsorship",
    ),
]


def _detect_priority(text_lower: str) -> str:
    if any(k in text_lower for k in ["urgent", "immediately", "asap", "critical", "outage", "locked out", "cannot log in", "emergency", "security breach"]):
        return "Urgent"
    if any(k in text_lower for k in ["soon", "blocked", "today", "deadline", "broken", "cannot access", "can't access", "not working"]):
        return "High"
    if any(k in text_lower for k in ["whenever", "low priority", "general question", "curious"]):
        return "Low"
    return "Normal"


def _deterministic_classify(message: str, slash_dept: Optional[str] = None) -> ClassificationResult:
    text_lower = f" {message.lower()} "
    best_match: Optional[Tuple[int, str, str, bool, str]] = None

    for dept, category, req_approval, keywords, reason in _CLASSIFICATION_RULES:
        score = 0
        for kw in keywords:
            if kw in text_lower:
                # Longer phrases weigh higher
                score += 2 if " " in kw else 1
        if slash_dept and dept == slash_dept:
            score += 2
        if score > 0 and (best_match is None or score > best_match[0]):
            best_match = (score, dept, category, req_approval, reason)

    priority = _detect_priority(text_lower)

    if best_match:
        score, dept, category, req_approval, reason = best_match
        confidence = min(0.97, round(0.76 + (score * 0.05), 2))
        return ClassificationResult(
            department=dept,
            category=category,
            priority=priority,
            requires_approval=req_approval,
            reason=reason,
            confidence=confidence,
            provider_used="deterministic",
        )

    fallback_dept = slash_dept or "HR"
    return ClassificationResult(
        department=fallback_dept,
        category="General Inquiry",
        priority=priority,
        requires_approval=False,
        reason="Routed via fallback rule because no specific category keyword matched",
        confidence=0.55,
        provider_used="deterministic_fallback",
    )


def enforce_business_rules(result: ClassificationResult) -> ClassificationResult:
    """Validate and enforce backend invariants over AI classification suggestions."""
    dept = result.department if result.department in ALLOWED_DEPARTMENTS else "HR"
    priority = result.priority if result.priority in ALLOWED_PRIORITIES else "Normal"
    requires_approval = bool(result.requires_approval)

    # Sensitive/costly categories always require human approval
    if result.category in APPROVAL_REQUIRED_CATEGORIES:
        requires_approval = True

    confidence = max(0.0, min(1.0, float(result.confidence)))
    return ClassificationResult(
        department=dept,
        category=result.category[:100],
        priority=priority,
        requires_approval=requires_approval,
        reason=result.reason[:400],
        confidence=round(confidence, 2),
        provider_used=result.provider_used,
    )


def classify_employee_request(message: str) -> ClassificationResult:
    """Classify a natural-language employee request into department, category, priority, and approval need."""
    cleaned = message.strip()
    slash_dept: Optional[str] = None
    for prefix, dept in SLASH_DEPARTMENT_HINTS.items():
        if re.match(rf"^{re.escape(prefix)}\b", cleaned, flags=re.IGNORECASE):
            slash_dept = dept
            cleaned = re.sub(rf"^{re.escape(prefix)}\b[:\s]*", "", cleaned, count=1, flags=re.IGNORECASE).strip()
            break

    if ai_client.is_live_llm_configured:
        system_prompt = (
            "You are PeopleFlow's enterprise request classifier. Classify the employee request into JSON with exact keys: "
            "department (one of: HR, IT, Admin, Finance, Payroll, Learning and Development), "
            "category (concise category name like Hardware Request, Software Access, Access & Account Issue, "
            "Payslip & Salary Support, Reimbursement Request, Leave Request, Work From Home Request, "
            "Employee Document Request, DSAR Request, Workplace & Maintenance, Training & Certification, HR Policy & General Inquiry), "
            "priority (one of: Low, Normal, High, Urgent), "
            "requires_approval (boolean), reason (short explanation), confidence (number 0 to 1)."
        )
        user_prompt = f"Employee request: {cleaned}"
        if slash_dept:
            user_prompt += f"\nDepartment hint from employee: {slash_dept}"
        llm_json = ai_client.complete_json(system_prompt, user_prompt)
        if llm_json and isinstance(llm_json, dict) and "department" in llm_json:
            candidate = ClassificationResult(
                department=str(llm_json.get("department", "HR")),
                category=str(llm_json.get("category", "General Inquiry")),
                priority=str(llm_json.get("priority", "Normal")),
                requires_approval=bool(llm_json.get("requires_approval", False)),
                reason=str(llm_json.get("reason", "Classified by configured AI provider")),
                confidence=float(llm_json.get("confidence", 0.85)),
                provider_used=ai_client.provider,
            )
            return enforce_business_rules(candidate)

    det_result = _deterministic_classify(cleaned or message, slash_dept=slash_dept)
    return enforce_business_rules(det_result)
