"""Esquemas Pydantic v2 para los endpoints de la API PIMS."""

from .coach import ChatRequest, RemediacionRequest
from .incidents import (
    ActionCreate,
    IncidentAssign,
    IncidentCreate,
    IncidentStatusChange,
    RecipientCreate,
)

__all__ = [
    "ActionCreate",
    "ChatRequest",
    "IncidentAssign",
    "IncidentCreate",
    "IncidentStatusChange",
    "RecipientCreate",
    "RemediacionRequest",
]
