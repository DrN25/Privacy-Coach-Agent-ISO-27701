"""Dependencias inyectables (FastAPI Depends) para la capa API."""

from typing import Annotated, Callable, Optional

from fastapi import Depends, Header

from ..infrastructure.repositories import AuditRepository, repository


def get_repository() -> AuditRepository:
    """Provee la instancia activa del repositorio unificado PIMS."""
    return repository


def get_actor_id(x_actor_id: Annotated[Optional[int], Header()] = None) -> Optional[int]:
    """Extrae el identificador del usuario en sesión desde la cabecera HTTP."""
    return x_actor_id


def get_coach_callable() -> Callable[[list, dict], dict]:
    """Resuelve el punto de entrada conversacional del Coach Multi-Agente."""
    from ..agents.coach_agent import dialogar_coach

    return dialogar_coach


RepoDep = Annotated[AuditRepository, Depends(get_repository)]
ActorIdDep = Annotated[Optional[int], Depends(get_actor_id)]
CoachCallableDep = Annotated[Callable[[list, dict], dict], Depends(get_coach_callable)]
