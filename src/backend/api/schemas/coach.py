"""Esquemas DTO para el Coach Pericial y remediación DSPM."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    hallazgo_id: int = 0
    incident_id: Optional[int] = None
    ui_context: Dict[str, Any] = Field(default_factory=dict)
    mensaje_usuario: Optional[str] = None
    mensaje: Optional[str] = None
    historial: List[dict] = Field(default_factory=list)

    @property
    def texto_pregunta(self) -> str:
        return (self.mensaje_usuario or self.mensaje or "").strip()


class RemediacionRequest(BaseModel):
    hallazgo_id: int
    parche_sql: str
