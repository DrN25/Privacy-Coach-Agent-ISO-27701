"""Servicio de aplicación para Incidentes A.3.12, borradores asistidos por IA y dictámenes."""

import json
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from ..core.rules_catalog import resolver_regla_con_fallback
from ..infrastructure.clients.llm_client import default_luna_client
from ..infrastructure.knowledge import knowledge_bridge
from ..infrastructure.repositories import MAPA_SEVERIDAD_HALLAZGO, repository

logger = logging.getLogger("pims.incident_service")

MAPA_EVIDENCIA_DOCUMENTAL: Dict[str, Dict[str, Any]] = {
    "R-001": {
        "documento_fuente_pdf": "Manual_Procedimientos_Hospital_Docente_Zamacola_UNSA.pdf",
        "descripcion_documento": "Manual de Procedimientos y Custodia de Historias Clínicas (Hospital Docente Zamácola)",
        "esquema_fuente_sql": "schema_unsa_servicios_centrales.sql",
        "tabla_afectada": "pacientes_hospital_zamacola",
        "columnas_afectadas": ["diagnostico_cie10", "tratamiento_medico", "historia_clinica_numero"],
        "evidencia_texto": "Tabla pacientes_hospital_zamacola: diagnósticos y tratamientos en texto plano sin cifrado AES-256 en reposo (A.3.26).",
        "url_pdf_raw": "/api/documents/raw?filename=Manual_Procedimientos_Hospital_Docente_Zamacola_UNSA.pdf",
        "url_sql_raw": "/api/documents/raw?filename=schema_unsa_servicios_centrales.sql",
    },
    "R-002": {
        "documento_fuente_pdf": "RCU_0085_2026_Reglamento_Admision_Pregrado_UNSA_v5.pdf",
        "descripcion_documento": "Reglamento Oficial Proceso de Admisión Pregrado v5 vigente",
        "esquema_fuente_sql": "schema_unsa_servicios_centrales.sql",
        "tabla_afectada": "usuarios_admision_sisunsa",
        "columnas_afectadas": ["password_hash", "dni_postulante"],
        "evidencia_texto": "Tabla usuarios_admision_sisunsa: contraseñas almacenadas con MD5 sin salt (A.3.23).",
        "url_pdf_raw": "/api/documents/raw?filename=RCU_0085_2026_Reglamento_Admision_Pregrado_UNSA_v5.pdf",
        "url_sql_raw": "/api/documents/raw?filename=schema_unsa_servicios_centrales.sql",
    },
    "R-003": {
        "documento_fuente_pdf": "Convenio_Pasarela_Pagos_Tesoreria_BancoNacion_UNSA.pdf",
        "descripcion_documento": "Convenio de Recaudación Electrónica Págalo.pe (R.R. 0178-2025)",
        "esquema_fuente_sql": "schema_unsa_servicios_centrales.sql",
        "tabla_afectada": "transacciones_pagos_tesoreria",
        "columnas_afectadas": ["numero_tarjeta_pan", "codigo_seguridad_cvv", "titular_tarjeta"],
        "evidencia_texto": "Tabla transacciones_pagos_tesoreria: retención indebida de CVV y PAN tras autorización de pago (A.1.4.5).",
        "url_pdf_raw": "/api/documents/raw?filename=Convenio_Pasarela_Pagos_Tesoreria_BancoNacion_UNSA.pdf",
        "url_sql_raw": "/api/documents/raw?filename=schema_unsa_servicios_centrales.sql",
    },
    "R-004": {
        "documento_fuente_pdf": "Reglamento_Comedor_Universitario_SISCOM_UNSA.pdf",
        "descripcion_documento": "Reglamento de Bienestar Estudiantil y Comedores SISCOM",
        "esquema_fuente_sql": None,
        "tabla_afectada": "fichas_socioeconomicas_comedor",
        "columnas_afectadas": ["autorizacion_cesion_publicitaria"],
        "evidencia_texto": "Ficha SISCOM: casilla pre-marcada obligatoria para cesión comercial (A.1.2.4).",
        "url_pdf_raw": "/api/documents/raw?filename=Reglamento_Comedor_Universitario_SISCOM_UNSA.pdf",
        "url_sql_raw": None,
    },
    "R-005": {
        "documento_fuente_pdf": "Reglamento_Admision_Pregrado_UNSA_2026.pdf",
        "descripcion_documento": "Reglamento General de Admisión Pregrado (Biometría, Huella)",
        "esquema_fuente_sql": "schema_unsa_servicios_centrales.sql",
        "tabla_afectada": "postulantes_biometria_historico",
        "columnas_afectadas": ["minucia_huella_dactilar", "patron_facial_biometrico"],
        "evidencia_texto": "Conservación indefinida de huellas y biometría facial sin política de supresión (A.1.4.8).",
        "url_pdf_raw": "/api/documents/raw?filename=Reglamento_Admision_Pregrado_UNSA_2026.pdf",
        "url_sql_raw": "/api/documents/raw?filename=schema_unsa_servicios_centrales.sql",
    },
    "R-006": {
        "documento_fuente_pdf": "Contrato_DPA_Google_Workspace_Education_UNSA_2026.pdf",
        "descripcion_documento": "Acuerdo de Tratamiento de Datos (DPA) Google Workspace for Education",
        "esquema_fuente_sql": None,
        "tabla_afectada": "backups_s3_cloud_eu_west",
        "columnas_afectadas": ["expedientes_academicos_tar"],
        "evidencia_texto": "Transferencia transfronteriza de respaldos a región eu-west-1 sin DPA/SCC ni registro (A.1.5.2).",
        "url_pdf_raw": "/api/documents/raw?filename=Contrato_DPA_Google_Workspace_Education_UNSA_2026.pdf",
        "url_sql_raw": None,
    },
    "R-007": {
        "documento_fuente_pdf": "TUPA_UNSA_Procedimientos_Administrativos_2026.pdf",
        "descripcion_documento": "TUPA Institucional UNSA (Procedimientos ARCO)",
        "esquema_fuente_sql": None,
        "tabla_afectada": "solicitudes_arco_tramited",
        "columnas_afectadas": ["comprobante_pago_tupa"],
        "evidencia_texto": "Procedimiento N° 14 TUPA: cobro de tasa y exigencia notarial para derechos ARCO (A.1.3.7).",
        "url_pdf_raw": "/api/documents/raw?filename=TUPA_UNSA_Procedimientos_Administrativos_2026.pdf",
        "url_sql_raw": None,
    },
}

_FINDING_ASSET_USER_MAP = {
    "R-001": (102, 605),
    "R-002": (103, 602),
    "R-003": (108, 608),
    "R-004": (110, 601),
    "R-005": (103, 602),
    "R-006": (101, 609),
    "R-007": (107, 607),
}


def list_enriched_incidents(filters: Dict[str, Any]) -> Dict[str, Any]:
    """Lista incidentes enriquecidos con fuentes documentales y KPIs en tiempo real."""
    incidentes = repository.listar_incidentes_unsa(filters)
    enriquecidos: List[Dict[str, Any]] = []
    for inc in incidentes:
        item = dict(inc)
        regla_cod = inc.get("regla_codigo")
        evidencia = MAPA_EVIDENCIA_DOCUMENTAL.get(regla_cod, {}) if regla_cod else {}
        item.update({
            "documento_fuente_pdf": evidencia.get("documento_fuente_pdf"),
            "esquema_fuente_sql": evidencia.get("esquema_fuente_sql"),
            "tabla_afectada": evidencia.get("tabla_afectada"),
            "url_pdf_raw": evidencia.get("url_pdf_raw"),
            "url_sql_raw": evidencia.get("url_sql_raw"),
        })
        enriquecidos.append(item)

    return {
        "incidents": enriquecidos,
        "incidentes": enriquecidos,
        "total": len(enriquecidos),
        "kpis": repository.obtener_kpis_incidentes(),
    }


def get_incident_full_dossier(incident_id: int) -> Optional[Dict[str, Any]]:
    """Arma el expediente completo B.3.12 + A.3.12 + Cl. 10.2 + A.3.14 de un incidente."""
    inc = repository.obtener_incidente_unsa(incident_id)
    if not inc:
        return None

    regla_codigo = inc.get("regla_codigo")
    regla_info = resolver_regla_con_fallback(regla_codigo) if regla_codigo else None
    evidencia = MAPA_EVIDENCIA_DOCUMENTAL.get(regla_codigo, {}) if regla_codigo else {}
    ctrl_info = knowledge_bridge.engine.get_control(inc.get("iso27701_control_id", "A.3.12")) or {}

    acciones = repository.listar_acciones_incidente(incident_id)
    historial = repository.listar_historial_incidente(incident_id)
    adjuntos = repository.listar_adjuntos_incidente(incident_id)
    mc = repository.obtener_medida_correctiva(incident_id)
    sec_logs = repository.listar_trazas_seguridad(incident_id)

    res = dict(inc)
    res.update({
        "control_iso": ctrl_info,
        "regla": regla_info,
        "documento_fuente_pdf": evidencia.get("documento_fuente_pdf"),
        "descripcion_documento": evidencia.get("descripcion_documento"),
        "esquema_fuente_sql": evidencia.get("esquema_fuente_sql"),
        "tabla_afectada": evidencia.get("tabla_afectada"),
        "columnas_afectadas": evidencia.get("columnas_afectadas", []),
        "evidencia_texto": evidencia.get("evidencia_texto"),
        "url_pdf_raw": evidencia.get("url_pdf_raw"),
        "url_sql_raw": evidencia.get("url_sql_raw"),
        "actions": acciones,
        "acciones": acciones,
        "historial": historial,
        "attachments": adjuntos,
        "corrective_action": mc,
        "security_logs": sec_logs,
        "incidente": inc,
    })
    return res


def build_draft_from_finding(hd: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """Construye borrador de 3 pasos desde un hallazgo DSPM/IA/Auditoría y lo enriquece con IA."""
    rule_code = str(hd.get("codigo_regla") or "R-001").upper()
    is_custom_rule = rule_code.startswith("IA-") or rule_code == "AUD-NC"
    regla = None if is_custom_rule else resolver_regla_con_fallback(rule_code)
    ctrl_id = ((regla.get("control_iso27701") if regla else None) or hd.get("control_iso27701") or "A.3.12").upper()
    ctrl = knowledge_bridge.engine.get_control(ctrl_id) or {}

    sev = MAPA_SEVERIDAD_HALLAZGO.get(str(hd.get("nivel_riesgo", "MEDIO")).upper(), "M")
    if regla:
        inc_type = "PI" if regla.get("tipo_hallazgo") == "DOCUMENTAL" else "BF"
    else:
        inc_type = "PI" if (ctrl_id.startswith("A.1") or ctrl_id.startswith("A.2") or rule_code == "AUD-NC") else "BF"
    asset_id, user_id = _FINDING_ASSET_USER_MAP.get(rule_code, (101, 601))
    today = datetime.now().strftime("%Y-%m-%d")

    elemento = hd.get("elemento_afectado") or ""
    origen = hd.get("origen_archivo") or "Inspector DSPM"
    remed = (regla.get("remediacion_sugerida") if regla else None) or ctrl.get("annex_b_guidance") or ""

    draft: Dict[str, Any] = {
        "title": f"{hd.get('titulo')} ({elemento})".strip(),
        "description": (hd.get("descripcion") or "").strip(),
        "incident_date": today,
        "detection_date": today,
        "asset_id": asset_id,
        "compromised_system": f"{origen} -> {elemento}".strip(),
        "affected_url": "",
        "involves_personal_data": True,
        "incident_type": inc_type,
        "severity": sev,
        "impact": sev,
        "iso27701_control_id": ctrl_id,
        "num_affected_subjects": 0,
        "consequences_summary": (
            f"Exposición normativa/técnica detectada en {origen} ({elemento}). "
            f"Referencia sancionadora estimada: {hd.get('multa_estimada_uit', 5.0)} UIT."
        ),
        "assigned_to_id": user_id,
        "initial_action_type": "C" if inc_type != "PI" else "M",
        "initial_action_description": remed,
        "initial_mc_action": remed,
        "source_finding_id": hd["id"],
        "regla_codigo": rule_code,
        "multa_estimada_uit": float(hd.get("multa_estimada_uit") or 0.0),
        "precedente_anpd": hd.get("precedente_anpd") or "",
        "reported_by": "Inspector SQL/PDF (DSPM UNSA)",
        "create_mc_draft": True,
    }

    ai_enriched = False
    prompt = (
        "Completa un borrador JSON estricto (claves exactas: title, description, consequences_summary, initial_action_description) "
        "en español técnico-jurídico conciso para registrar un incidente/brecha PII en ISO/IEC 27701:2025.\n"
        f"Regla DSPM: {rule_code} - {hd.get('titulo')}\n"
        f"Archivo fuente: {origen} | Elemento afectado: {elemento}\n"
        f"Descripción técnica base: {hd.get('descripcion')}\n"
        f"Control ISO/IEC 27701:2025: {ctrl_id} ({ctrl.get('title', '')})\n"
        f"Guía Anexo B: {ctrl.get('annex_b_guidance', '')}\n"
        f"Precedente ANPD: {hd.get('precedente_anpd', '')}\n"
        "Responde ÚNICAMENTE con un objeto JSON válido sin markdown."
    )
    try:
        resp = default_luna_client.generate(
            messages=[
                {"role": "system", "content": "Eres auditor PIMS ISO/IEC 27701:2025. Responde SOLO JSON válido."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=500,
        )
        m = re.search(r"\{.*\}", resp.content or "", re.DOTALL)
        if resp.mode != "error" and m:
            parsed = json.loads(m.group(0))
            updated_any = False
            for k in ("title", "description", "consequences_summary", "initial_action_description"):
                val = parsed.get(k)
                if isinstance(val, str) and val.strip():
                    draft[k] = val.strip()
                    updated_any = True
            if updated_any:
                draft["initial_mc_action"] = draft["initial_action_description"]
                ai_enriched = True
    except Exception as exc:
        logger.warning("Enriquecimiento IA para borrador DSPM omitido: %s", type(exc).__name__)

    return draft, ai_enriched


def generate_corrective_action_ai_draft(inc: Dict[str, Any]) -> Dict[str, str]:
    """Genera borrador técnico-normativo (IA con respaldo determinista) para Formulario D34."""
    ctrl_id = inc.get("iso27701_control_id") or "A.3.12"
    ctrl = knowledge_bridge.engine.get_control(ctrl_id) or {}
    cfg = repository.obtener_configuracion()

    draft = {
        "nonconformity_desc": f"Incidente {inc['incident_code']} ({ctrl_id} - {ctrl.get('title', 'PIMS')}): {inc.get('title')}. {inc.get('description', '')}".strip(),
        "root_cause": (
            f"Falla de control preventivo u organizativo vinculado a {ctrl_id} "
            f"en el activo '{inc.get('compromised_system') or 'sistema institucional'}', "
            f"que permitió: {inc.get('consequences_summary') or inc.get('title')}."
        ),
        "action_to_implement": (
            ctrl.get("annex_b_guidance")
            or f"Implementar remediación técnica definitiva sobre {inc.get('compromised_system') or 'el activo'}, actualizar procedimientos y verificar eficacia conforme a ISO/IEC 27701:2025 Cláusula 10.2."
        ),
        "notify_who": f"{cfg['dpo_name']}, CISO OTI, Responsable de Activo ({inc.get('assigned_to') or 'OTI'})",
        "doc_changes_required": f"Actualizar directiva operativa del activo y matriz de riesgos vinculada al control {ctrl_id}.",
    }

    prompt = (
        "Redacta un borrador JSON estricto (claves: nonconformity_desc, root_cause, action_to_implement, "
        "notify_who, doc_changes_required) en español formal para un Formulario de Medida Correctiva ISO/IEC 27701:2025 Cláusula 10.2.\n"
        f"Incidente: {inc['incident_code']} - {inc['title']}\n"
        f"Descripción: {inc.get('description')}\n"
        f"Control ISO/IEC 27701:2025: {ctrl_id} ({ctrl.get('title', '')})\n"
        f"Guía Anexo B: {ctrl.get('annex_b_guidance', '')}\n"
        f"Activo: {inc.get('compromised_system')}\n"
        "Responde SOLO con JSON válido."
    )
    try:
        resp = default_luna_client.generate(
            messages=[
                {"role": "system", "content": "Eres auditor ISO/IEC 27701:2025. Responde únicamente un objeto JSON válido."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.2,
            max_tokens=700,
        )
        m = re.search(r"\{.*\}", resp.content or "", re.DOTALL)
        if resp.mode != "error" and m:
            parsed = json.loads(m.group(0))
            for k in draft:
                if isinstance(parsed.get(k), str) and parsed[k].strip():
                    draft[k] = parsed[k].strip()
    except Exception as exc:
        logger.debug("Omitiendo borrador LLM de MC 10.2 (%s); usando borrador determinista.", type(exc).__name__)

    return draft


def export_incident_dictamen_text(inc: Dict[str, Any]) -> str:
    """Construye dictamen en texto plano del expediente de incidente."""
    ctrl_id = inc.get("iso27701_control_id") or "A.3.12"
    ctrl = knowledge_bridge.engine.get_control(ctrl_id) or {}
    acciones = repository.listar_acciones_incidente(inc["id"])
    mc = repository.obtener_medida_correctiva(inc["id"])

    lineas = [
        "================================================================================",
        "EXPEDIENTE TÉCNICO DE INCIDENTE / BRECHA PII — ISO/IEC 27701:2025",
        "Universidad Nacional de San Agustín de Arequipa (UNSA) - PIMS / CSIRT",
        "Referencias: Cláusula 8.1, Controles A.3.11 / A.3.12 (B.3.12) y Cláusula 10.2",
        "================================================================================\n",
        f"1. Código: {inc['incident_code']} (ID: {inc['id']}) | Año: {inc['year']}",
        f"2. Título: {inc['title']}",
        f"3. Estado: {inc['status']} | Severidad: {inc.get('severity')} | Impacto: {inc.get('impact')}",
        f"4. Control ISO/IEC 27701:2025: {ctrl_id} — {ctrl.get('title', '')}",
        f"5. Clasificación B.3.12: {'Afecta PII (' + inc.get('incident_type', '') + ')' if inc.get('involves_personal_data') else 'Incidente técnico sin afectación PII (IT)'}",
        f"6. Responsable Asignado: {inc.get('assigned_to', 'Sin asignar')}",
        f"7. Sistema / Activo: {inc.get('compromised_system', 'N/A')}",
        f"8. Fecha Detección: {inc.get('detection_date', '')} {inc.get('detection_time', '')} | Cierre: {inc.get('resolved_date') or 'Pendiente'}",
        f"9. Consecuencias (B.3.12): {inc.get('consequences_summary') or 'En evaluación'}",
        f"10. Recuperación de Datos (B.3.12): {inc.get('data_recovered_status')} — {inc.get('data_recovered_detail') or ''}",
        f"11. Registro Documental Autoridad: {'Sí (' + (inc.get('anpd_official_ref') or 'Ref. pendiente') + ' - ' + (inc.get('anpd_notified_at') or '') + ')' if inc.get('anpd_notified') else 'No registrada'}",
        "\nACCIONES REGISTRADAS (A.3.12):",
    ]
    for idx, a in enumerate(acciones, 1):
        lineas.append(f"  {idx}. [{a['action_type']}] {a['action_date']} ({a['responsible']}): {a['description']}")
    if mc:
        lineas.extend([
            "\nMEDIDA CORRECTIVA CLÁUSULA 10.2 (D34):",
            f"  - Código: {mc['mc_code']} | Estado: {mc['status']} | Límite: {mc.get('due_date') or 'N/A'}",
            f"  - Causa raíz: {mc.get('root_cause') or 'Pendiente'}",
            f"  - Medida a implementar: {mc.get('action_to_implement') or 'Pendiente'}",
        ])
    return "\n".join(lineas)
