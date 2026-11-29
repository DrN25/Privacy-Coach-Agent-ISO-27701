"""Routers HTTP de la API PIMS UNSA."""

from .audit import router as audit_router
from .coach import router as coach_router
from .corrective_actions import router as corrective_actions_router
from .files import router as files_router
from .incidents import router as incidents_router
from .normative import router as normative_router
from .organization import router as organization_router

ALL_ROUTERS = (
    audit_router,
    files_router,
    coach_router,
    normative_router,
    incidents_router,
    corrective_actions_router,
    organization_router,
)

__all__ = [
    "ALL_ROUTERS",
    "audit_router",
    "coach_router",
    "corrective_actions_router",
    "files_router",
    "incidents_router",
    "normative_router",
    "organization_router",
]
