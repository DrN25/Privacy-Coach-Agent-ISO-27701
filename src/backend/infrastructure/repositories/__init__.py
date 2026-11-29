"""Fachada unificada de repositorios desacoplados por contexto de dominio."""

from .base import MAPA_SEVERIDAD_HALLAZGO, BaseRepositoryMixin
from .corrective_action_repo import CorrectiveActionRepositoryMixin
from .incident_repo import IncidentRepositoryMixin
from .inspection_repo import InspectionRepositoryMixin
from .organization_repo import OrganizationRepositoryMixin


class AuditRepository(
    BaseRepositoryMixin,
    IncidentRepositoryMixin,
    CorrectiveActionRepositoryMixin,
    OrganizationRepositoryMixin,
    InspectionRepositoryMixin,
):
    """Repositorio compuesto con métodos por contexto sin exponer SQL en capas superiores."""


repository = AuditRepository()

__all__ = ["AuditRepository", "MAPA_SEVERIDAD_HALLAZGO", "repository"]
