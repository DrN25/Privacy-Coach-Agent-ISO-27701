"""
Router de Gobierno Organizacional, Configuración, Reportes D35 y Plantillas PIMS.
"""

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query, Response

from ...services.docx_export import (
    PIMS_TEMPLATES_CATALOG,
    export_audit_nonconformities_docx,
    export_blank_template_docx,
    export_corrective_procedure_docx,
    export_management_review_d35_docx,
    export_management_review_d35_markdown,
)
from ..dependencies import RepoDep
from ..schemas.incidents import RecipientCreate

router = APIRouter(tags=["Organization"])


@router.get("/api/users")
def list_users(repo: RepoDep):
    users = repo.listar_usuarios()
    return {"users": users, "total": len(users)}


@router.get("/api/config")
def get_config(repo: RepoDep):
    return {"config": repo.obtener_configuracion()}


@router.put("/api/config")
def update_config(payload: Dict[str, Any], repo: RepoDep):
    return {"config": repo.actualizar_configuracion(payload)}


@router.get("/api/db/info")
def get_db_info(repo: RepoDep):
    """Retorna estado de la base de datos única y del punto de control (checkpoint) de demostración."""
    return repo.obtener_info_bd()


@router.post("/api/db/checkpoint")
def create_db_checkpoint(repo: RepoDep):
    """Guarda un snapshot instantáneo de la base de datos SQLite actual."""
    info = repo.crear_checkpoint_bd()
    return {"info": info, "mensaje": f"Punto de control guardado ({info['checkpoint_updated_at']})."}


@router.post("/api/db/restore-checkpoint")
def restore_db_checkpoint(repo: RepoDep):
    """Restaura la base de datos al último punto de control guardado por el usuario."""
    try:
        info = repo.restaurar_checkpoint_bd()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"info": info, "mensaje": "Base de datos restaurada al punto de control guardado."}


@router.post("/api/db/reset-demo-seed")
def reset_db_demo_seed(repo: RepoDep):
    """Restaura los expedientes canónicos UNSA (2023–2026), medidas correctivas D34, usuarios y activos."""
    info = repo.restaurar_semilla_demo()
    return {
        "info": info,
        "mensaje": (
            f"Base de datos restablecida al estado inicial "
            f"({info['incidents_count']} incidentes 2023–2026, {info['corrective_actions_count']} medidas correctivas)."
        ),
    }


@router.get("/api/security-logs")
def list_security_logs(repo: RepoDep, incident_id: Optional[int] = None):
    logs = repo.listar_trazas_seguridad(incident_id=incident_id)
    return {"logs": logs, "total": len(logs)}


@router.get("/api/recipients")
def list_recipients(repo: RepoDep, include_inactive: bool = False):
    dest = repo.listar_destinatarios_notificacion(include_inactive=include_inactive)
    return {"recipients": dest, "destinatarios": dest}


@router.post("/api/recipients", status_code=201)
def create_recipient(payload: RecipientCreate, repo: RepoDep):
    rec = repo.crear_destinatario(payload.model_dump())
    return {"recipient": rec}


@router.patch("/api/recipients/{rec_id}")
def update_recipient(rec_id: int, payload: Dict[str, Any], repo: RepoDep):
    rec = repo.actualizar_destinatario(rec_id, payload)
    if not rec:
        raise HTTPException(status_code=404, detail="Destinatario no encontrado.")
    return {"recipient": rec}


@router.get("/api/unsa-assets")
def list_unsa_assets(repo: RepoDep):
    activos = repo.listar_activos_unsa()
    return {"assets": activos, "activos": activos, "total": len(activos)}


@router.get("/api/reports/management-review-d35")
def get_management_review_d35(repo: RepoDep, format: str = Query(default="json")):
    summary = repo.obtener_resumen_revision_direccion_d35()
    fmt = format.lower()
    if fmt == "markdown":
        return Response(
            content=export_management_review_d35_markdown(summary),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="D35_Revision_Direccion_PIMS.md"'},
        )
    if fmt == "docx":
        return Response(
            content=export_management_review_d35_docx(summary),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": 'attachment; filename="D35_Revision_Direccion_PIMS.docx"'},
        )
    return {"summary": summary, "markdown": export_management_review_d35_markdown(summary)}


@router.get("/api/reports/corrective-procedure-docx")
def get_corrective_procedure_docx(repo: RepoDep):
    """Exporta Procedimiento de Medidas Correctivas adaptado a UNSA ISO/IEC 27701:2025 con KPIs vivos."""
    summary = repo.obtener_resumen_revision_direccion_d35()
    raw = export_corrective_procedure_docx(summary, include_live_kpis=True)
    return Response(
        content=raw,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="Procedimiento_Medidas_Correctivas_PIMS_UNSA.docx"'},
    )


@router.get("/api/reports/audit-nonconformities-docx")
def get_audit_nonconformities_docx(repo: RepoDep):
    """Exporta Apéndice 2 de Auditoría y No Conformidades con referencias cruzadas MC-UNSA."""
    summary = repo.obtener_resumen_revision_direccion_d35()
    raw = export_audit_nonconformities_docx(summary)
    return Response(
        content=raw,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": 'attachment; filename="Informe_Auditoria_NoConformidades_PIMS_UNSA.docx"'},
    )


@router.get("/api/templates/pims")
def list_pims_templates():
    """Retorna catálogo oficial de plantillas .docx PIMS ISO/IEC 27701:2025."""
    return {"templates": PIMS_TEMPLATES_CATALOG, "total": len(PIMS_TEMPLATES_CATALOG)}


@router.get("/api/templates/pims/{template_id}/blank")
def download_blank_pims_template(template_id: str, repo: RepoDep):
    """Descarga una plantilla oficial .docx en blanco lista para completar fuera del sistema."""
    entry = next((t for t in PIMS_TEMPLATES_CATALOG if t["id"] == template_id), None)
    if not entry:
        raise HTTPException(status_code=404, detail="Plantilla PIMS no encontrada.")
    cfg = repo.obtener_configuracion()
    raw = export_blank_template_docx(template_id, cfg)
    return Response(
        content=raw,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{entry["blank_filename"]}"'},
    )
