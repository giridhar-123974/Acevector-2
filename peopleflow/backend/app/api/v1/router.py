"""API v1 router aggregating all PeopleFlow AI domain routers."""

from fastapi import APIRouter

from app.api.v1 import (
    ai,
    analytics,
    approvals,
    audit,
    auth,
    departments,
    dsar,
    employees,
    goals,
    integrations,
    leave,
    notifications,
    onboarding,
    payroll,
    policies,
    requests,
    tasks,
    tickets,
    workflows,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(employees.router)
api_router.include_router(departments.router)
api_router.include_router(tasks.router)
api_router.include_router(goals.router)
api_router.include_router(requests.router)
api_router.include_router(tickets.router)
api_router.include_router(ai.router)
api_router.include_router(policies.router)
api_router.include_router(workflows.router)
api_router.include_router(approvals.router)
api_router.include_router(onboarding.router)
api_router.include_router(leave.router)
api_router.include_router(payroll.router)
api_router.include_router(dsar.router)
api_router.include_router(notifications.router)
api_router.include_router(integrations.router)
api_router.include_router(analytics.router)
api_router.include_router(audit.router)
