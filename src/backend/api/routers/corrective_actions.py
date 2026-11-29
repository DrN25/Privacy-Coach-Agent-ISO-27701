"""
Router de Medidas Correctivas (Cláusula 10.2 / Formulario D34).
"""

import os
from typing import Any, Dict, Optional

from fastapi import APIRouter, File, HTTPException, Response, UploadFile

from ...services.docx_export import export_corrective_action_docx
from ...services.docx_importer import parse_d34_docx
from ...services.incident_service import generate_corrective_action_ai_draft
from ..dependencies import ActorIdDep, RepoDep

router = APIRouter(tags=["CorrectiveActions"])


@router.get("/api/corrective-actions")
def list_corrective_actions(repo: RepoDep, status: Optional[str] = None):
    items = repo.listar_medidas_correctivas(status)
    return {"corrective_actions": items, "total": len(items)}


@router.post("/api/corrective-actions", status_code=201)
def create_corrective_action_standalone(payload: Dict[str, Any], repo: RepoDep, actor_id: ActorIdDep):
    """Crea una Medida Correctiva Cláusula 10.2 (independiente o asociada a un incidente)."""
    mc = repo.guardar_medida_correctiva_por_id(payload, mc_id=None, actor_id=actor_id)
    return {"corrective_action": mc, "mensaje": f"Medida correctiva {mc['mc_code']} registrada (Cláusula 10.2)."}


@router.post("/api/corrective-actions/import-docx")
async def import_corrective_action_docx_route(repo: RepoDep, file: UploadFile = File(...)):
    """Lee un Formulario D34 (.docx) de 12 filas y devuelve los campos parseados y el incidente coincidente si existe."""
    fname = os.path.basename(file.filename or "")
    if not fname.lower().endswith(".docx"):
        raise HTTPException(status_code=400, detail="Debe subir un archivo Word D34 (.docx).")
    raw = await file.read()
    try:
        parsed = parse_d34_docx(raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Error interpretando Formulario D34 .docx: {exc}") from exc

    matched_incident = None
    ref_code = parsed.get("incident_code_ref")
    if ref_code:
        for inc in repo.listar_incidentes_unsa():
            if (inc.get("incident_code") or "").upper() == ref_code:
                matched_incident = inc
                break
    return {
        "draft": parsed,
        "matched_incident": matched_incident,
        "filename": fname,
        "mensaje": f"Formulario D34 leído desde '{fname}'. Revise y guarde.",
    }


@router.put("/api/corrective-actions/{mc_id}")
def update_corrective_action_by_id(
    mc_id: int, payload: Dict[str, Any], repo: RepoDep, actor_id: ActorIdDep
):
    try:
        mc = repo.guardar_medida_correctiva_por_id(payload, mc_id=mc_id, actor_id=actor_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Medida correctiva no encontrada.") from exc
    return {"corrective_action": mc, "mensaje": f"Medida correctiva {mc['mc_code']} actualizada."}


@router.get("/api/corrective-actions/{mc_id}/export-docx")
def export_corrective_action_by_id_docx(mc_id: int, repo: RepoDep):
    mc = repo.obtener_medida_correctiva_por_id(mc_id)
    if not mc:
        raise HTTPException(status_code=404, detail="Medida correctiva no encontrada.")
    inc = repo.obtener_incidente_unsa(mc["incident_id"]) if mc.get("incident_id") else None
    cfg = repo.obtener_configuracion()
    content = export_corrective_action_docx(mc, inc, cfg)
    filename = f"D34_{mc['mc_code'].replace(' ', '_')}.docx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/api/incidents/{incident_id}/corrective-action")
def get_incident_corrective_action(incident_id: int, repo: RepoDep):
    inc = repo.obtener_incidente_unsa(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    mc = repo.obtener_medida_correctiva(incident_id)
    return {"corrective_action": mc, "incident": inc}


@router.put("/api/incidents/{incident_id}/corrective-action")
def save_incident_corrective_action(
    incident_id: int, payload: Dict[str, Any], repo: RepoDep, actor_id: ActorIdDep
):
    try:
        mc = repo.guardar_medida_correctiva(incident_id, payload, actor_id=actor_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.") from exc
    return {"corrective_action": mc, "mensaje": f"Medida correctiva {mc['mc_code']} guardada."}


@router.post("/api/incidents/{incident_id}/corrective-action/ai-draft")
def generate_ai_draft_corrective_action(incident_id: int, repo: RepoDep):
    """Genera borrador técnico-normativo asistido por IA para los campos de la MC 10.2 (D34)."""
    inc = repo.obtener_incidente_unsa(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    return {"draft": generate_corrective_action_ai_draft(inc)}


@router.get("/api/incidents/{incident_id}/corrective-action/export-docx")
def export_corrective_action_word(incident_id: int, repo: RepoDep):
    inc = repo.obtener_incidente_unsa(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail="Incidente no encontrado.")
    mc = repo.obtener_medida_correctiva(incident_id)
    if not mc:
        mc = repo.guardar_medida_correctiva(incident_id, {"nonconformity_desc": inc["title"]})
    cfg = repo.obtener_configuracion()
    content = export_corrective_action_docx(mc, inc, cfg)
    filename = f"D34_{mc['mc_code'].replace(' ', '_')}.docx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
