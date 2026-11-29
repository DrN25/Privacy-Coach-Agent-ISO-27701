"""Esquemas DTO para Incidentes A.3.12, Acciones y Destinatarios."""

from typing import List, Optional

from pydantic import BaseModel, Field


class IncidentCreate(BaseModel):
    title: str
    description: str = ""
    incident_date: Optional[str] = None
    incident_time: Optional[str] = None
    detection_date: Optional[str] = None
    detection_time: Optional[str] = None
    involves_personal_data: bool = True
    incident_type: Optional[str] = None
    severity: str = "M"
    impact: Optional[str] = None
    iso27701_control_id: str = "A.3.12"
    regla_codigo: Optional[str] = None
    asset_id: Optional[int] = None
    compromised_system: Optional[str] = None
    affected_url: Optional[str] = None
    affected_data_types: List[str] = Field(default_factory=list)
    num_affected_subjects: int = 0
    assigned_to_id: Optional[int] = None
    assigned_to: Optional[str] = None
    reported_by: Optional[str] = None
    consequences_summary: Optional[str] = None
    data_recovered_status: Optional[str] = None
    data_recovered_detail: Optional[str] = None
    anpd_notified: bool = False
    anpd_notified_at: Optional[str] = None
    anpd_official_ref: Optional[str] = None
    anpd_delay_justification: Optional[str] = None
    subjects_notified: bool = False
    subjects_notified_at: Optional[str] = None
    subjects_notice_channel: Optional[str] = None
    initial_action_type: Optional[str] = "C"
    initial_action_description: Optional[str] = None
    initial_action_evidence: Optional[str] = None
    initial_mc_action: Optional[str] = None
    source_finding_id: Optional[int] = None
    multa_estimada_uit: Optional[float] = 0.0
    precedente_anpd: Optional[str] = None
    create_mc_draft: bool = True


class IncidentAssign(BaseModel):
    assigned_to_id: Optional[int] = None
    assigned_to: Optional[str] = None


class IncidentStatusChange(BaseModel):
    status: str
    reason: str = ""
    force: bool = False


class ActionCreate(BaseModel):
    action_type: str = "C"
    responsible: Optional[str] = None
    action_date: Optional[str] = None
    description: str
    evidence: str = ""


class RecipientCreate(BaseModel):
    email: str
    label: str = ""
    is_active: bool = True
