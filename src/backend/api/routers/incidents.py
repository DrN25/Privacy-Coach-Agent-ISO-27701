"""
Router de Incidentes, Brechas de Privacidad (B.3.12 / A.3.12) y Evidencias (A.3.14).
"""

import os
import shutil
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from ...core.paths import MEDIA_DIR, get_writable_evidences_dir
from ...infrastructure.knowledge import knowledge_bridge
from ...services.docx_export import export_incident_dossier_docx
from ...services.docx_importer import parse_incident_report_docx
from ...services.incident_service import (
    build_draft_from_finding,
    export_incident_dictamen_text,
    get_incident_full_dossier,
    list_enriched_incidents,
)
from ..dependencies import ActorIdDep, RepoDep
from ..schemas.incidents import ActionCreate, IncidentAssign, IncidentCreate, IncidentStatusChange

router = APIRouter(tags=["Incidents"])


@router.get("/api/incidents")
def list_incidents(
    year: Optional[str] = None,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    classification: Optional[str] = None,
    control_id: Optional[str] = None,
    assigned_to: Optional[str] = None,
    has_mc: Optional[str] = None,
    q: Optional[str] = None,
):
    """Retorna incidentes filtrados y KPIs operativos en tiempo real."""
    return list_enriched_incidents(
        {
            "year": year,
            "status": status,
            "severity": severity,
            "classification": classification,
            "control_id": control_id,
            "assigned_to": assigned_to,
            "has_mc": has_mc,
            "q": q,
        }
    )


@router.post("/api/incidents", status_code=201)
def create_incident(payload: IncidentCreate, repo: RepoDep, actor_id: ActorIdDep):
    """Crea un nuevo incidente o brecha PII (3 pasos) + borrador opcional de MC 10.2."""
    inc = repo.crear_incidente(payload.model_dump(), actor_id=actor_id)
    return {"incident": inc, "mensaje": f"Incidente {inc['incident_code']} registrado con éxito."}


@router.post("/api/incidents/draft-from-finding/{hallazgo_id}")
def draft_incident_from_finding(hallazgo_id: int, repo: RepoDep):
    """Genera un borrador autocompletado (DSPM + IA) para revisar en el modal de 3 pasos sin guardar aún."""
    existing = repo.obtener_incidente_por_hallazgo(hallazgo_id)
    if existing:
        return {
            "already_exists": True,
            "ai_enriched": False,
            "incident": existing,
            "draft": None,
            "mensaje": f"El hallazgo ya fue registrado como {existing['incident_code']}.",
        }

    hd = repo.obtener_hallazgo_por_id(hallazgo_id)
    if not hd:
        raise HTTPException(status_code=404, detail="Hallazgo DSPM no encontrado.")

    draft, ai_enriched = build_draft_from_finding(hd)
    return {
        "already_exists": False,
        "ai_enriched": ai_enriched,
        "incident": None,
        "draft": draft,
        "hallazgo": hd,
    }


@router.post("/api/incidents/import-docx")
async def import_incident_from_docx(file: UploadFile = File(...)):
    """Importa una ficha o reporte Word (.docx) hacia borrador de 3 pasos sin guardar todavía."""
    fname = os.path.basename(file.filename or "")
    if not fname.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Debe subir un archivo Word con extensión .docx.")
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="El archivo .docx está vacío.")
    try:
        draft, ai_enriched = parse_incident_report_docx(raw, fname)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"No se pudo interpretar el archivo .docx: {exc}") from exc
    return {
        "draft": draft,
        "ai_enriched": ai_enriched,
        "filename": fname,
        "mensaje": f"Archivo '{fname}' importado como borrador de 3 pasos. Revise y confirme.",
    }


@router.post("/api/incidents/from-finding/{hallazgo_id}")
def promote_finding_to_incident(hallazgo_id: int, repo: RepoDep, actor_id: ActorIdDep):
    """Promueve un hallazgo detectado por Inspector SQL/PDF a un incidente persistente en BD."""
    try:
        res = repo.promover_hallazgo_a_incidente(hallazgo_id, actor_id=actor_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Hallazgo DSPM no encontrado.") from exc
    msg = (
        f"El hallazgo ya estaba vinculado al incidente {res['incident']['incident_code']}."
        if res["already_exists"]
        else f"Hallazgo promovido a incidente {res['incident']['incident_code']}."
    )
    return {**res, "mensaje": msg}


@router.get("/api/incidents/{incident_id}")
def get_incident(incident_id: int):
    """Retorna expediente completo del incidente (evaluación B.3.12, acciones, MC 10.2, adjuntos y bitácora)."""
    dossier = get_incident_full_dossier(incident_id)
    if not dossier:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    return dossier


@router.patch("/api/incidents/{incident_id}")
def update_incident(incident_id: int, payload: Dict[str, Any], repo: RepoDep, actor_id: ActorIdDep):
    """Actualiza triaje B.3.12, recuperación de datos y registro documental de notificaciones."""
    updated = repo.actualizar_incidente(incident_id, payload, actor_id=actor_id)
    if not updated:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    return {"incident": updated, "mensaje": f"Expediente {updated['incident_code']} actualizado."}


@router.patch("/api/incidents/{incident_id}/assign")
def assign_incident(incident_id: int, payload: IncidentAssign, repo: RepoDep, actor_id: ActorIdDep):
    try:
        updated = repo.asignar_incidente(
            incident_id,
            assigned_to_id=payload.assigned_to_id,
            assigned_to_name=payload.assigned_to,
            actor_id=actor_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    return {"incident": updated, "mensaje": f"Responsable asignado: {updated['assigned_to']}"}


@router.patch("/api/incidents/{incident_id}/status")
def change_incident_status(
    incident_id: int, payload: IncidentStatusChange, repo: RepoDep, actor_id: ActorIdDep
):
    try:
        updated = repo.cambiar_estado_incidente(
            incident_id,
            new_status=payload.status,
            actor_id=actor_id,
            reason=payload.reason,
            force=payload.force,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"incident": updated, "status": updated["status"], "mensaje": f"Estado actualizado a {updated['status']}."}


@router.post("/api/incidents/{incident_id}/close")
def close_incident(incident_id: int, repo: RepoDep, actor_id: ActorIdDep):
    try:
        updated = repo.cambiar_estado_incidente(incident_id, "C", actor_id=actor_id)
        return {
            "success": True,
            "nuevo_estado": "C",
            "incident": updated,
            "mensaje": f"Incidente {incident_id} cerrado formalmente.",
        }
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/api/incidents/{incident_id}/actions")
def get_incident_actions(incident_id: int, repo: RepoDep):
    acciones = repo.listar_acciones_incidente(incident_id)
    return {"actions": acciones, "acciones": acciones}


@router.post("/api/incidents/{incident_id}/actions", status_code=201)
def add_incident_action(incident_id: int, payload: ActionCreate, repo: RepoDep, actor_id: ActorIdDep):
    try:
        action = repo.agregar_accion_incidente(incident_id, payload.model_dump(), actor_id=actor_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.") from exc
    return {"action": action, "mensaje": "Acción registrada en la bitácora A.3.12."}


@router.delete("/api/incidents/{incident_id}/actions/{action_id}")
def delete_incident_action(incident_id: int, action_id: int, repo: RepoDep, actor_id: ActorIdDep):
    ok = repo.eliminar_accion_incidente(incident_id, action_id, actor_id=actor_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Acción no encontrada.")
    return {"deleted": True}


@router.get("/api/incidents/{incident_id}/history")
def get_incident_history(incident_id: int, repo: RepoDep):
    historial = repo.listar_historial_incidente(incident_id)
    return {"history": historial, "historial": historial}


@router.get("/api/incidents/{incident_id}/attachments")
def list_incident_attachments(incident_id: int, repo: RepoDep):
    return {"attachments": repo.listar_adjuntos_incidente(incident_id)}


@router.post("/api/incidents/{incident_id}/attachments", status_code=201)
async def upload_incident_attachment(
    incident_id: int, repo: RepoDep, actor_id: ActorIdDep, file: UploadFile = File(...)
):
    if not repo.obtener_incidente_unsa(incident_id):
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    safe_name = os.path.basename(file.filename or "")
    if not safe_name:
        raise HTTPException(status_code=400, detail="Archivo inválido.")

    evid_dir = str(get_writable_evidences_dir())
    os.makedirs(evid_dir, exist_ok=True)
    disk_name = f"inc_{incident_id}_{int(datetime.now().timestamp())}_{safe_name}"
    dest_path = os.path.join(evid_dir, disk_name)
    with open(dest_path, "wb") as out:
        shutil.copyfileobj(file.file, out)

    att = repo.agregar_adjunto_incidente(incident_id, f"uploads_evidencias/{disk_name}", safe_name, actor_id=actor_id)
    return {"attachment": att, "mensaje": f"Evidencia '{safe_name}' adjuntada."}


@router.get("/api/attachments/{att_id}/download")
def download_attachment(att_id: int, repo: RepoDep):
    att = repo.obtener_adjunto(att_id)
    if not att:
        raise HTTPException(status_code=404, detail="Adjunto no encontrado.")
    rel = att["file"].lstrip("/\\").replace("\\", "/")
    if rel.startswith("uploads_evidencias/"):
        base_dir = os.path.abspath(str(get_writable_evidences_dir()))
        full_path = os.path.abspath(os.path.join(base_dir, rel[len("uploads_evidencias/") :]))
    else:
        base_dir = os.path.abspath(str(MEDIA_DIR))
        full_path = os.path.abspath(os.path.join(base_dir, rel))
    if not full_path.startswith(base_dir) or not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Archivo físico de evidencia no disponible en disco.")
    return FileResponse(full_path, filename=att["file_name"])


@router.get("/api/incidents/{incident_id}/export-docx")
def export_incident_dossier_word(incident_id: int, repo: RepoDep):
    """Exporta el Expediente completo de Incidente / Brecha PII (B.3.12 + A.3.14) en Word (.docx)."""
    inc = repo.obtener_incidente_unsa(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    ctrl = knowledge_bridge.engine.get_control(inc.get("iso27701_control_id") or "A.3.12") or {}
    raw = export_incident_dossier_docx(
        inc,
        ctrl,
        repo.listar_acciones_incidente(incident_id),
        repo.obtener_medida_correctiva(incident_id),
        repo.listar_adjuntos_incidente(incident_id),
        repo.listar_historial_incidente(incident_id),
        repo.obtener_configuracion(),
    )
    fname = f"Expediente_{inc['incident_code'].replace(' ', '_')}.docx"
    return Response(
        content=raw,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/api/incidents/{incident_id}/export-dictamen", response_class=PlainTextResponse)
def export_incident_dictamen(incident_id: int, repo: RepoDep):
    inc = repo.obtener_incidente_unsa(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    return export_incident_dictamen_text(inc)
