"""
Router del Coach de Privacidad y Remediación.
Endpoints: /api/chat, /api/remediate, /api/export-dictamen/{hallazgo_id}.
"""

from fastapi import APIRouter, HTTPException, Response

from ...infrastructure.knowledge import knowledge_bridge
from ...services.export_service import export_service
from ..dependencies import CoachCallableDep, RepoDep
from ..schemas.coach import ChatRequest, RemediacionRequest

router = APIRouter(tags=["Coach"])


@router.post("/api/chat")
def post_chat(req: ChatRequest, repo: RepoDep, dialogar_fn: CoachCallableDep):
    texto_usuario = req.texto_pregunta
    if not texto_usuario:
        raise HTTPException(status_code=400, detail="El mensaje no puede estar vacío.")

    selected_inc_id = req.incident_id or req.ui_context.get("selected_incident_id")
    brecha = repo.obtener_hallazgo_por_id(req.hallazgo_id) if req.hallazgo_id else None

    if not brecha and selected_inc_id:
        inc = repo.obtener_incidente_unsa(int(selected_inc_id))
        if inc:
            inc["actions"] = repo.listar_acciones_incidente(int(selected_inc_id))
            inc["corrective_action"] = repo.obtener_medida_correctiva(int(selected_inc_id)) or {}
            inc["codigo_regla"] = inc.get("regla_codigo") or ""
            inc["control_iso27701"] = inc.get("iso27701_control_id") or "A.3.12"
            inc["elemento_afectado"] = inc.get("compromised_system") or inc.get("title")
            brecha = inc

    if not brecha:
        brecha = {
            "id": req.hallazgo_id or 0,
            "codigo_regla": "CONSULTA_GENERAL",
            "titulo": "Consulta Institucional PIMS UNSA (ISO/IEC 27701:2025)",
            "control_iso27701": "A.3.12",
            "principio_iso29100": "Principle 10: Information security",
            "articulo_ley29733": "Ley N.° 29733 / D.S. 016-2024-JUS",
            "elemento_afectado": "Sistemas, Incidentes y Procesos UNSA",
            "origen_archivo": "Corpus Normativo Institucional UNSA",
            "directiva_seguridad": "Directiva R.D. 019-2013-JUS / PIMS ISO 27701:2025",
            "multa_estimada_uit": 0.0,
            "multa_estimada_pen": 0.0,
            "precedente_anpd": "Jurisprudencia ANPD (Auxiliar)",
        }

    brecha["ui_context"] = req.ui_context or {}
    brecha["contexto_normativo"] = knowledge_bridge.extraer_subgrafo_control(
        brecha.get("control_iso27701", "A.3.12")
    )
    brecha["clausulas_documento"] = repo.buscar_clausulas_relacionadas(
        brecha.get("codigo_regla", ""),
        brecha.get("origen_archivo", ""),
    )

    mensajes = list(req.historial or [])
    mensajes.append({"role": "user", "content": texto_usuario})

    respuesta = dialogar_fn(mensajes, brecha)

    repo.guardar_interaccion_coach(
        hallazgo_id=req.hallazgo_id,
        rol="assistant",
        mensaje=respuesta["content"],
        reasoning=respuesta.get("reasoning"),
        parche=respuesta.get("sql_patch"),
    )

    return {
        "mensaje": respuesta["content"],
        "reasoning": respuesta.get("reasoning", ""),
        "sql_patch": respuesta.get("sql_patch", ""),
        "sql_executed": respuesta.get("sql_executed", ""),
        "mode": respuesta.get("mode", "openrouter"),
        "trazabilidad": respuesta.get("trazabilidad", []),
        "contexto_unsa": respuesta.get("contexto_unsa", {}),
        "error": respuesta.get("error"),
    }


@router.post("/api/remediate")
def remediate_finding(req: RemediacionRequest, repo: RepoDep):
    ok = repo.actualizar_estado_hallazgo(req.hallazgo_id, "REMEDIADO")
    if not ok:
        raise HTTPException(status_code=404, detail="Hallazgo no encontrado.")
    return {"mensaje": f"Hallazgo #{req.hallazgo_id} marcado como REMEDIADO con éxito."}


@router.get("/api/export-dictamen/{hallazgo_id}")
def export_dictamen(hallazgo_id: str, repo: RepoDep):
    h_dict = (
        repo.obtener_hallazgo_por_id(int(hallazgo_id))
        if hallazgo_id.isdigit()
        else repo.obtener_hallazgo_por_codigo(hallazgo_id)
    )
    if not h_dict:
        raise HTTPException(status_code=404, detail=f"Hallazgo {hallazgo_id} no encontrado")

    interacciones = repo.obtener_interacciones_por_hallazgo(h_dict["id"])
    report_content = export_service.generar_dictamen_hallazgo_markdown(
        h_dict, interacciones, knowledge_bridge.engine
    )
    codigo = h_dict.get("codigo_regla", "EXP").replace(" ", "_")
    return Response(
        content=report_content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="Dictamen_Pericial_{codigo}.md"'},
    )
