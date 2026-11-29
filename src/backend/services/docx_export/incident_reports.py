"""Exportadores Word para Expedientes de Incidente (B.3.12 / A.3.14) e Informes de Auditoría (Cl. 9.2)."""

import io
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

import docx

from .xml_helpers import add_kv_table, replace_paragraph_text, resolve_template


def export_audit_nonconformities_docx(
    summary: Dict[str, Any],
    items_override: Optional[List[Dict[str, str]]] = None,
    blank: bool = False,
) -> bytes:
    """Genera Informe de Auditoría Interna y No Conformidades (Cl. 9.2 -> 10.2) en .docx."""
    tpl_path = resolve_template("Apendice_2_Informe_de_auditoria_interna_ES.docx")
    if not os.path.exists(tpl_path):
        raise FileNotFoundError(f"Plantilla de Informe de Auditoría no encontrada en {tpl_path}")

    doc = docx.Document(tpl_path)
    cfg = summary.get("config", {})
    org_name = cfg.get("org_name") or "Universidad Nacional de San Agustín de Arequipa"
    dpo_name = cfg.get("dpo_name") or "Abog. Carlos Mendoza Valdivia (DPO UNSA)"
    today = datetime.now().strftime("%Y-%m-%d")

    for p in doc.paragraphs:
        if "Apéndice 2" in p.text:
            replace_paragraph_text(p, f"Informe de Auditoría PIMS y No Conformidades — {org_name} (ISO/IEC 27701:2025 Cl. 9.2 / 10.2)")
        elif "[cargo]" in p.text:
            replace_paragraph_text(p, "Oficial de Protección de Datos Personales (DPO UNSA)")
        elif "[nombre]" in p.text:
            replace_paragraph_text(p, "" if blank else dpo_name)
        elif "[firma]" in p.text:
            replace_paragraph_text(p, "[Firma Digital / Institucional]")

    if doc.tables and not blank:
        t = doc.tables[0]
        if items_override is not None:
            nc_list = items_override
        else:
            mc_items = summary.get("mc_items", [])
            nc_list = [
                {
                    "nc": f"[{m.get('iso27701_control_id') or 'A.3.12'}] {(m.get('nonconformity_desc') or m.get('incident_title') or '')[:180]}",
                    "ref": f"{m.get('mc_code', 'N/A')} ({m.get('status', 'ABIERTA')})" + (f" / {m['incident_code']}" if m.get("incident_code") else ""),
                }
                for m in mc_items
            ]

        if len(t.rows) >= 8:
            t.rows[0].cells[1].text = today
            t.rows[1].cells[1].text = f"2023-01-01 al {today}"
            t.rows[2].cells[1].text = f"{dpo_name} / Equipo Auditoría PIMS UNSA"
            t.rows[3].cells[1].text = "ISO/IEC 27701:2025 (Cl. 8.1, Cl. 9.2, Cl. 10.2 y 78 Controles Anexo A)"
            t.rows[4].cells[1].text = "Activos de Información, Sistemas Académicos, Clínicos y Documentación PIMS UNSA"
            t.rows[5].cells[0].text = f"Seguimiento de la auditoría:\n{summary.get('open_incidents', 0)} incidentes abiertos; {summary.get('corrective_actions', {}).get('pendientes', 0)} medidas correctivas pendientes."
            t.rows[6].cells[0].text = "Recomendaciones de mejora:\nEjecutar verificación de eficacia D34 y mantener inspecciones periódicas con DSPM + SQLGlot."
            t.rows[7].cells[2].text = str(len(nc_list))

        start_row = 9
        while len(t.rows) < start_row + len(nc_list):
            nr = t.add_row()
            nr.cells[0].merge(nr.cells[1])
        for idx, item in enumerate(nc_list):
            r = t.rows[start_row + idx]
            r.cells[0].text = item["nc"]
            r.cells[2].text = item["ref"]

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def export_incident_dossier_docx(
    incident: Dict[str, Any],
    ctrl_info: Dict[str, Any],
    actions: List[Dict[str, Any]],
    mc: Optional[Dict[str, Any]],
    attachments: List[Dict[str, Any]],
    history: List[Dict[str, Any]],
    config: Dict[str, Any],
) -> bytes:
    """Genera Expediente Pericial completo de Incidente / Brecha PII bajo ISO/IEC 27701:2025."""
    doc = docx.Document()
    org_name = config.get("org_name") or "Universidad Nacional de San Agustín de Arequipa"
    code = incident.get("incident_code", "INC-UNSA")
    ctrl_id = incident.get("iso27701_control_id") or "A.3.12"

    doc.add_heading(f"EXPEDIENTE DE INCIDENTE / BRECHA PII — {code}", level=1)
    doc.add_paragraph(
        f"{org_name} • ISO/IEC 27701:2025 Cláusula 8.1, Controles A.3.11 / A.3.12 (B.3.12) y Bitácora A.3.14"
    )

    doc.add_heading("1. Identificación y Evaluación / Triaje B.3.12", level=2)
    pii_txt = "SÍ — Brecha de Datos Personales (PII)" if incident.get("involves_personal_data") else "NO — Incidente Técnico sin PII (IT)"
    add_kv_table(doc, [
        ("Código de Expediente", code),
        ("Título", incident.get("title")),
        ("Descripción de los Hechos", incident.get("description")),
        ("Estado Actual", incident.get("status")),
        ("Involucra PII (B.3.12 Note 1)", pii_txt),
        ("Clasificación", incident.get("incident_type")),
        ("Severidad / Impacto", f"{incident.get('severity')} / {incident.get('impact')}"),
        ("Titulares Afectados", str(incident.get("num_affected_subjects", 0))),
        ("Fecha del Incidente / Detección", f"{incident.get('incident_date', '')} / {incident.get('detection_date', '')}"),
        ("Fecha de Cierre", incident.get("resolved_date") or "Abierto / Pendiente"),
        ("Activo / Sistema Comprometido", incident.get("compromised_system") or "N/A"),
        ("URL / Endpoint", incident.get("affected_url") or "N/A"),
        ("Reportado por", incident.get("reported_by") or "N/A"),
        ("Responsable Asignado", incident.get("assigned_to") or "Sin asignar"),
        ("Control ISO/IEC 27701:2025", f"{ctrl_id} — {ctrl_info.get('title', '')}"),
        ("Consecuencias Observadas (B.3.12)", incident.get("consequences_summary") or "En evaluación"),
        ("Recuperación de Datos (B.3.24)", f"{incident.get('data_recovered_status', 'NO_APLICA')} — {incident.get('data_recovered_detail') or ''}"),
        ("Notificación Autoridad (ANPD)", f"{'Sí (' + (incident.get('anpd_official_ref') or '') + ' - ' + (incident.get('anpd_notified_at') or '') + ')' if incident.get('anpd_notified') else 'No registrada'}"),
        ("Notificación a Titulares", f"{'Sí (' + (incident.get('subjects_notice_channel') or '') + ' - ' + (incident.get('subjects_notified_at') or '') + ')' if incident.get('subjects_notified') else 'No registrada'}"),
    ])

    if ctrl_info.get("annex_b_guidance"):
        doc.add_heading(f"2. Guía Oficial ISO/IEC 27701:2025 ({ctrl_id})", level=2)
        doc.add_paragraph(ctrl_info["annex_b_guidance"])

    doc.add_heading(f"3. Acciones de Contención, Remediación y Mitigación A.3.12 ({len(actions)})", level=2)
    if actions:
        tbl_a = doc.add_table(rows=1 + len(actions), cols=4)
        tbl_a.style = "Table Grid"
        for i, h in enumerate(["Tipo", "Fecha", "Responsable", "Descripción y Evidencia"]):
            tbl_a.rows[0].cells[i].text = h
        for r_i, a in enumerate(actions, 1):
            tbl_a.rows[r_i].cells[0].text = str(a.get("action_type", ""))
            tbl_a.rows[r_i].cells[1].text = str(a.get("action_date", ""))
            tbl_a.rows[r_i].cells[2].text = str(a.get("responsible", ""))
            ev = f" [Evidencia: {a['evidence']}]" if a.get("evidence") else ""
            tbl_a.rows[r_i].cells[3].text = f"{a.get('description', '')}{ev}"
    else:
        doc.add_paragraph("Sin acciones registradas hasta la fecha.")

    doc.add_heading("4. Medida Correctiva Cláusula 10.2 (Formulario D34)", level=2)
    if mc:
        add_kv_table(doc, [
            ("Código MC", mc.get("mc_code")),
            ("Estado MC", mc.get("status")),
            ("Causa Raíz", mc.get("root_cause") or "Pendiente"),
            ("Medida a Implementar", mc.get("action_to_implement") or "Pendiente"),
            ("Fecha Límite / Responsable", f"{mc.get('due_date') or '—'} / {mc.get('responsible_name') or '—'}"),
        ])
    else:
        doc.add_paragraph("Sin Formulario D34 registrado para este incidente.")

    doc.add_heading(f"5. Evidencias ({len(attachments)}) y Bitácora Inmutable A.3.14 ({len(history)})", level=2)
    for att in attachments:
        doc.add_paragraph(f"• Archivo adjunto: {att.get('file_name')} (Subido: {att.get('uploaded_at')})")
    for h in history:
        doc.add_paragraph(f"• [{h.get('changed_at')}] {h.get('event_type')} — {h.get('actor')}: {h.get('description')}")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
