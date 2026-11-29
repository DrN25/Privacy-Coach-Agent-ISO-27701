"""Repositorio de incidentes, brechas PII, acciones A.3.12, historial y adjuntos."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime
from typing import Any, Dict, List, Optional

from ...core.rules_catalog import VALOR_UIT_PEN, resolver_regla_con_fallback
from .base import MAPA_SEVERIDAD_HALLAZGO, safe_json_loads

_INCIDENT_BASE_SELECT = """
SELECT ci.*,
       ext.involves_personal_data AS ext_involves_personal_data,
       ext.iso27701_control_id, ext.regla_codigo, ext.asset_id, ext.source_finding_id,
       ext.consequences_summary, ext.data_recovered_status, ext.data_recovered_detail,
       ext.anpd_notified, ext.anpd_notified_at, ext.anpd_official_ref, ext.anpd_delay_justification,
       ext.subjects_notified, ext.subjects_notified_at, ext.subjects_notice_channel,
       ext.multa_estimada_uit, ext.precedente_anpd,
       ca.code AS asset_code, ca.name AS asset_name,
       mc.id AS mc_id, mc.mc_code, mc.status AS mc_status, mc.due_date AS mc_due_date,
       (SELECT COUNT(*) FROM core_incidentaction a WHERE a.incident_id = ci.id) AS actions_count,
       (SELECT COUNT(*) FROM core_incidentattachment att WHERE att.incident_id = ci.id) AS attachments_count
FROM core_incident ci
LEFT JOIN a6_incident_ext ext ON ext.incident_id = ci.id
LEFT JOIN core_asset ca ON ca.id = ext.asset_id
LEFT JOIN a6_corrective_action mc ON mc.incident_id = ci.id
"""


def _hydrate_incident(row: sqlite3.Row, uit_value: float) -> Dict[str, Any]:
    d = dict(row)
    d["affected_data_types"] = safe_json_loads(d.get("affected_data_types"), [])
    d["security_measures_adopted"] = safe_json_loads(d.get("security_measures_adopted"), {})
    d["affected_cid"] = safe_json_loads(d.get("affected_cid"), {})

    det_date = d.get("detection_date") or d.get("incident_date") or ""
    d["year"] = int(det_date[:4]) if len(det_date) >= 4 and det_date[:4].isdigit() else 2026
    d["involves_personal_data"] = bool(
        d.get("ext_involves_personal_data")
        if d.get("ext_involves_personal_data") is not None
        else d.get("involves_personal_data", 1)
    )
    d["anpd_notified"] = bool(d.get("anpd_notified", 0))
    d["subjects_notified"] = bool(d.get("subjects_notified", 0))
    multa_uit = float(d.get("multa_estimada_uit") or 0.0)
    d["multa_estimada_uit"] = multa_uit
    d["multa_estimada_pen"] = round(multa_uit * float(uit_value or VALOR_UIT_PEN), 2)
    d["iso27701_control_id"] = d.get("iso27701_control_id") or "A.3.12"
    d["data_recovered_status"] = d.get("data_recovered_status") or "NO_APLICA"
    return d


def _filter_incidents(items: List[Dict[str, Any]], filters: Dict[str, Any]) -> List[Dict[str, Any]]:
    res = items
    year = str(filters.get("year") or "").strip()
    if year and year != "ALL":
        res = [i for i in res if str(i.get("year")) == year]

    status = str(filters.get("status") or "").strip().upper()
    if status == "OPEN":
        res = [i for i in res if i.get("status") in ("I", "E")]
    elif status in ("I", "E", "C"):
        res = [i for i in res if i.get("status") == status]

    severity = str(filters.get("severity") or "").strip().upper()
    if severity in ("C", "A", "M", "B"):
        res = [i for i in res if i.get("severity") == severity]

    cls = str(filters.get("classification") or "").strip().upper()
    if cls == "PII_BREACH":
        res = [i for i in res if i["involves_personal_data"] and i.get("incident_type") in ("BF", "BI", "BD")]
    elif cls == "PI":
        res = [i for i in res if i.get("incident_type") == "PI"]
    elif cls == "TECH":
        res = [i for i in res if not i["involves_personal_data"] or i.get("incident_type") == "IT"]

    ctrl = str(filters.get("control_id") or "").strip().upper()
    if ctrl:
        res = [i for i in res if (i.get("iso27701_control_id") or "").upper() == ctrl]

    resp = str(filters.get("assigned_to") or "").strip().lower()
    if resp:
        res = [i for i in res if resp in (i.get("assigned_to") or "").lower()]

    has_mc = str(filters.get("has_mc") or "").strip().upper()
    if has_mc == "WITH_MC":
        res = [i for i in res if i.get("mc_id")]
    elif has_mc == "WITHOUT_MC":
        res = [i for i in res if not i.get("mc_id")]

    q = str(filters.get("q") or "").strip().lower()
    if q:
        res = [
            i for i in res
            if q in (i.get("incident_code") or "").lower()
            or q in (i.get("title") or "").lower()
            or q in (i.get("description") or "").lower()
            or q in (i.get("compromised_system") or "").lower()
            or q in (i.get("assigned_to") or "").lower()
            or q in (i.get("iso27701_control_id") or "").lower()
        ]
    return res


class IncidentRepositoryMixin:
    """Operaciones CRUD, ciclo de vida A.3.12, adjuntos y promoción desde hallazgos."""

    def listar_incidentes_unsa(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            cfg = self._config_row(conn)
            rows = conn.execute(
                f"{_INCIDENT_BASE_SELECT} WHERE ci.is_deleted = 0 "
                "ORDER BY COALESCE(ci.detection_date, ci.incident_date) DESC, ci.id ASC"
            ).fetchall()
            items = [_hydrate_incident(r, cfg["uit_value_pen"]) for r in rows]
        return _filter_incidents(items, filters) if filters else items

    def obtener_kpis_incidentes(self) -> Dict[str, Any]:
        items = self.listar_incidentes_unsa()
        mc_list = self.listar_medidas_correctivas()
        today = datetime.now().strftime("%Y-%m-%d")
        mc_pend = [m for m in mc_list if m.get("status") in ("ABIERTA", "EN_PROGRESO")]
        mc_vencidas = [m for m in mc_pend if m.get("due_date") and m["due_date"] < today]
        open_items = [i for i in items if i.get("status") in ("I", "E")]
        return {
            "total": len(items),
            "abiertos": len(open_items),
            "en_investigacion": len([i for i in items if i.get("status") == "I"]),
            "en_mitigacion": len([i for i in items if i.get("status") == "E"]),
            "cerrados": len([i for i in items if i.get("status") == "C"]),
            "criticos_abiertos": len([i for i in open_items if i.get("severity") == "C"]),
            "brechas_pii": len([i for i in items if i.get("involves_personal_data")]),
            "incidentes_tecnicos": len([i for i in items if not i.get("involves_personal_data")]),
            "mc_pendientes": len(mc_pend),
            "mc_vencidas": len(mc_vencidas),
        }

    def obtener_incidente_unsa(self, incident_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            cfg = self._config_row(conn)
            row = conn.execute(
                f"{_INCIDENT_BASE_SELECT} WHERE ci.id = ? AND ci.is_deleted = 0",
                (incident_id,),
            ).fetchone()
            return _hydrate_incident(row, cfg["uit_value_pen"]) if row else None

    def crear_incidente(self, payload: Dict[str, Any], actor_id: Optional[int] = None) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            cfg = self._config_row(conn)
            det_date = payload.get("detection_date") or datetime.now().strftime("%Y-%m-%d")
            inc_date = payload.get("incident_date") or det_date
            year = int(det_date[:4]) if len(det_date) >= 4 and det_date[:4].isdigit() else datetime.now().year
            inc_code = payload.get("incident_code") or self._next_code(conn, "core_incident", "INC-UNSA", year)

            involves_pii = 1 if payload.get("involves_personal_data", True) else 0
            inc_type = (payload.get("incident_type") or ("BF" if involves_pii else "IT")).upper()
            status = (payload.get("status") or "I").upper()
            severity = (payload.get("severity") or "M").upper()
            impact = (payload.get("impact") or severity).upper()

            assigned_name = payload.get("assigned_to") or ""
            assigned_uid = payload.get("assigned_to_id")
            if assigned_uid and not assigned_name:
                u = conn.execute("SELECT first_name, last_name FROM auth_user WHERE id = ?", (int(assigned_uid),)).fetchone()
                if u:
                    assigned_name = f"{u['first_name']} {u['last_name']}".strip()

            asset_id = payload.get("asset_id")
            comp_sys = payload.get("compromised_system") or ""
            if asset_id and not comp_sys:
                a = conn.execute("SELECT code, name FROM core_asset WHERE id = ?", (int(asset_id),)).fetchone()
                if a:
                    comp_sys = f"{a['name']} ({a['code']}, id={asset_id})"

            actor_name = self._actor_label(conn, actor_id)
            reported_by = payload.get("reported_by") or actor_name
            ctrl_id = payload.get("iso27701_control_id") or "A.3.12"
            regla_cod = payload.get("regla_codigo")
            multa_uit = float(payload.get("multa_estimada_uit") or 0.0)
            precedente = payload.get("precedente_anpd") or ""
            if regla_cod and not str(regla_cod).startswith("IA-") and regla_cod != "AUD-NC":
                rinfo = resolver_regla_con_fallback(regla_cod)
                ctrl_id = payload.get("iso27701_control_id") or rinfo["control_iso27701"]
                if not multa_uit:
                    multa_uit = float(rinfo["multa_estimada_uit"])
                if not precedente:
                    precedente = rinfo["precedente_anpd"]

            rep_parts = (cfg.get("legal_rep_name") or "Hugo Rojas Flores").split()
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO core_incident (
                    created_at, updated_at, incident_code, rep_first_name, rep_last_name_p,
                    entity_ruc, entity_name, involves_personal_data,
                    incident_date, incident_time, detection_date, detection_time,
                    incident_type, status, severity, impact, title, description,
                    reported_by, assigned_to, affected_treatment,
                    dpo_contact_name, dpo_contact_email,
                    affected_data_types, num_affected_subjects, compromised_system, affected_url,
                    affected_cid, created_by_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now, now, inc_code, rep_parts[0], " ".join(rep_parts[1:]),
                    cfg["org_ruc"], cfg["org_name"], involves_pii,
                    inc_date, payload.get("incident_time") or "09:00:00",
                    det_date, payload.get("detection_time") or "09:30:00",
                    inc_type, status, severity, impact,
                    payload.get("title", "Incidente de Seguridad"),
                    payload.get("description", ""),
                    reported_by, assigned_name or cfg["dpo_name"],
                    payload.get("affected_treatment") or comp_sys,
                    cfg["dpo_name"], cfg["dpo_email"],
                    json.dumps(payload.get("affected_data_types") or [], ensure_ascii=False),
                    int(payload.get("num_affected_subjects") or 0),
                    comp_sys, payload.get("affected_url") or "",
                    json.dumps({"confidentiality": inc_type in ("BF", "PI"), "integrity": inc_type in ("BI", "PI"), "availability": inc_type in ("BD", "IT")}),
                    actor_id or 601,
                ),
            )
            inc_id = cur.lastrowid

            cur.execute(
                """
                INSERT INTO a6_incident_ext (
                    incident_id, involves_personal_data, iso27701_control_id, regla_codigo, asset_id, source_finding_id,
                    consequences_summary, data_recovered_status, data_recovered_detail,
                    anpd_notified, anpd_notified_at, anpd_official_ref, anpd_delay_justification,
                    subjects_notified, subjects_notified_at, subjects_notice_channel,
                    multa_estimada_uit, precedente_anpd, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inc_id, involves_pii, ctrl_id, regla_cod, asset_id, payload.get("source_finding_id"),
                    payload.get("consequences_summary") or "",
                    payload.get("data_recovered_status") or ("NO_RECUPERADO" if involves_pii else "NO_APLICA"),
                    payload.get("data_recovered_detail") or "",
                    1 if payload.get("anpd_notified") else 0,
                    payload.get("anpd_notified_at"),
                    payload.get("anpd_official_ref"),
                    payload.get("anpd_delay_justification"),
                    1 if payload.get("subjects_notified") else 0,
                    payload.get("subjects_notified_at"),
                    payload.get("subjects_notice_channel"),
                    multa_uit, precedente, now,
                ),
            )

            cur.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, recipients_snapshot, changed_by_id, incident_id)
                VALUES ('CREACION', ?, ?, ?, ?, ?, ?)
                """,
                (now, actor_name, f"Registro inicial de incidente {inc_code} (Control {ctrl_id}).", cfg["dpo_email"], actor_id or 601, inc_id),
            )

            if payload.get("initial_action_description"):
                cur.execute(
                    """
                    INSERT INTO core_incidentaction (action_type, responsible, action_date, description, evidence, position, incident_id)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        payload.get("initial_action_type") or "C",
                        assigned_name or actor_name,
                        det_date,
                        payload["initial_action_description"],
                        payload.get("initial_action_evidence") or "Registro inicial de contención",
                        inc_id,
                    ),
                )

            if payload.get("create_mc_draft", True):
                mc_code = self._next_code(conn, "a6_corrective_action", "MC-UNSA", year)
                cur.execute(
                    """
                    INSERT INTO a6_corrective_action (
                        incident_id, mc_code, nonconformity_desc, identified_on, identified_by_id,
                        identified_by_name, action_required, action_to_implement, notify_who,
                        approved_by_name, responsible_id, responsible_name, status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, 'ABIERTA', ?, ?)
                    """,
                    (
                        inc_id, mc_code,
                        f"[{ctrl_id}] {payload.get('title', '')}. {payload.get('description', '')}".strip(),
                        det_date, actor_id or 601, reported_by,
                        payload.get("initial_mc_action") or "Definir e implementar acción correctiva permanente conforme a Cláusula 10.2 ISO/IEC 27701:2025.",
                        f"DPO UNSA ({cfg['dpo_email']}), CISO OTI",
                        cfg["dpo_name"], assigned_uid, assigned_name or cfg["dpo_name"], now, now,
                    ),
                )

            conn.commit()
        return self.obtener_incidente_unsa(inc_id)

    def actualizar_incidente(self, incident_id: int, payload: Dict[str, Any], actor_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            if not conn.execute("SELECT id FROM core_incident WHERE id = ? AND is_deleted = 0", (incident_id,)).fetchone():
                return None

            core_cols = {
                "title", "description", "severity", "impact", "incident_type",
                "involves_personal_data", "num_affected_subjects", "compromised_system",
                "affected_url", "affected_treatment", "incident_date", "detection_date",
                "detection_time", "reported_by", "assigned_to",
            }
            sets_core, params_core = [], []
            for k in core_cols:
                if k in payload:
                    val = (1 if payload[k] else 0) if k == "involves_personal_data" else payload[k]
                    sets_core.append(f"{k} = ?")
                    params_core.append(val)
            if "affected_data_types" in payload:
                sets_core.append("affected_data_types = ?")
                params_core.append(json.dumps(payload["affected_data_types"] or [], ensure_ascii=False))
            if sets_core:
                sets_core.append("updated_at = ?")
                params_core.extend([now, incident_id])
                sql_core = f"UPDATE core_incident SET {', '.join(sets_core)} WHERE id = ?"  # nosec B608: columns strictly allowlisted
                conn.execute(sql_core, params_core)

            ext_cols = {
                "involves_personal_data", "iso27701_control_id", "regla_codigo", "asset_id",
                "consequences_summary", "data_recovered_status", "data_recovered_detail",
                "anpd_notified", "anpd_notified_at", "anpd_official_ref", "anpd_delay_justification",
                "subjects_notified", "subjects_notified_at", "subjects_notice_channel",
                "multa_estimada_uit", "precedente_anpd",
            }
            sets_ext, params_ext = [], []
            for k in ext_cols:
                if k in payload:
                    val = (1 if payload[k] else 0) if k in ("involves_personal_data", "anpd_notified", "subjects_notified") else payload[k]
                    sets_ext.append(f"{k} = ?")
                    params_ext.append(val)
            if sets_ext:
                sets_ext.append("updated_at = ?")
                params_ext.extend([now, incident_id])
                sql_ext = f"UPDATE a6_incident_ext SET {', '.join(sets_ext)} WHERE incident_id = ?"  # nosec B608: columns strictly allowlisted
                conn.execute(sql_ext, params_ext)

            actor_name = self._actor_label(conn, actor_id)
            conn.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, changed_by_id, incident_id)
                VALUES ('ACTUALIZACION', ?, ?, 'Actualización de ficha de triaje B.3.12 / recuperación / notificaciones.', ?, ?)
                """,
                (now, actor_name, actor_id or 601, incident_id),
            )
            conn.commit()
        return self.obtener_incidente_unsa(incident_id)

    def asignar_incidente(
        self, incident_id: int, assigned_to_id: Optional[int] = None, assigned_to_name: Optional[str] = None, actor_id: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            if not conn.execute("SELECT id FROM core_incident WHERE id = ? AND is_deleted = 0", (incident_id,)).fetchone():
                return None
            resolved_name = (assigned_to_name or "").strip()
            if assigned_to_id:
                u = conn.execute("SELECT first_name, last_name FROM auth_user WHERE id = ?", (assigned_to_id,)).fetchone()
                if u:
                    resolved_name = f"{u['first_name']} {u['last_name']}".strip()
            if not resolved_name:
                raise ValueError("Debe especificar un responsable válido.")

            conn.execute("UPDATE core_incident SET assigned_to = ?, updated_at = ? WHERE id = ?", (resolved_name, now, incident_id))
            actor_name = self._actor_label(conn, actor_id)
            conn.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, changed_by_id, incident_id)
                VALUES ('ASIGNACION', ?, ?, ?, ?, ?)
                """,
                (now, actor_name, f"Responsable asignado: {resolved_name}", actor_id or 601, incident_id),
            )
            conn.commit()
        return self.obtener_incidente_unsa(incident_id)

    def cambiar_estado_incidente(
        self, incident_id: int, new_status: str, actor_id: Optional[int] = None, reason: str = "", force: bool = False
    ) -> Dict[str, Any]:
        new_status = new_status.strip().upper()
        if new_status not in ("I", "E", "C"):
            raise ValueError("Estado inválido. Valores permitidos: I, E, C.")

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        today = datetime.now().strftime("%Y-%m-%d")
        with closing(self._pims_conn()) as conn:
            row = conn.execute("SELECT status FROM core_incident WHERE id = ? AND is_deleted = 0", (incident_id,)).fetchone()
            if not row:
                raise KeyError("Incidente no encontrado.")
            old_status = row["status"]

            if new_status == "C" and old_status != "C":
                cnt = conn.execute("SELECT COUNT(*) FROM core_incidentaction WHERE incident_id = ?", (incident_id,)).fetchone()[0]
                if cnt == 0 and not force:
                    raise ValueError("No se puede cerrar sin registrar al menos una acción de contención, remediación o mitigación (ISO/IEC 27701 A.3.12).")
                conn.execute(
                    "UPDATE core_incident SET status = 'C', resolved_date = ?, measure_considered_resolved = 'S', updated_at = ? WHERE id = ?",
                    (today, now, incident_id),
                )
                ev_type = "CIERRE"
                desc = reason.strip() or "Cierre formal tras verificación de acciones A.3.12."
            elif old_status == "C" and new_status in ("I", "E"):
                if not reason.strip() and not force:
                    raise ValueError("Para reabrir un incidente cerrado debe proporcionar un motivo obligatorio.")
                conn.execute(
                    "UPDATE core_incident SET status = ?, resolved_date = NULL, measure_considered_resolved = 'N', updated_at = ? WHERE id = ?",
                    (new_status, now, incident_id),
                )
                ev_type = "REAPERTURA"
                desc = f"Reapertura a estado {new_status}: {reason.strip() or 'Revisión solicitada'}"
            else:
                conn.execute("UPDATE core_incident SET status = ?, updated_at = ? WHERE id = ?", (new_status, now, incident_id))
                ev_type = "CAMBIO_ESTADO"
                desc = f"Transición de estado {old_status} -> {new_status}." + (f" Nota: {reason.strip()}" if reason.strip() else "")

            actor_name = self._actor_label(conn, actor_id)
            conn.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, changed_by_id, incident_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (ev_type, now, actor_name, desc, actor_id or 601, incident_id),
            )
            conn.commit()
        return self.obtener_incidente_unsa(incident_id)

    def actualizar_estado_incidente(self, incident_id: int, nuevo_estado: str) -> bool:
        try:
            self.cambiar_estado_incidente(incident_id, nuevo_estado, force=True)
            return True
        except Exception:
            return False

    def listar_acciones_incidente(self, incident_id: int) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute(
                "SELECT * FROM core_incidentaction WHERE incident_id = ? ORDER BY position ASC, id ASC",
                (incident_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def agregar_accion_incidente(self, incident_id: int, payload: Dict[str, Any], actor_id: Optional[int] = None) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            if not conn.execute("SELECT id FROM core_incident WHERE id = ?", (incident_id,)).fetchone():
                raise KeyError("Incidente no encontrado.")
            max_pos = conn.execute("SELECT COALESCE(MAX(position), 0) FROM core_incidentaction WHERE incident_id = ?", (incident_id,)).fetchone()[0]
            atype = (payload.get("action_type") or "C").upper()
            if atype not in ("C", "R", "M"):
                atype = "C"
            actor_name = self._actor_label(conn, actor_id)
            resp = payload.get("responsible") or actor_name
            adate = payload.get("action_date") or datetime.now().strftime("%Y-%m-%d")
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO core_incidentaction (action_type, responsible, action_date, description, evidence, position, incident_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (atype, resp, adate, payload.get("description", ""), payload.get("evidence", ""), max_pos + 1, incident_id),
            )
            aid = cur.lastrowid
            conn.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, changed_by_id, incident_id)
                VALUES ('ACCION_REGISTRADA', ?, ?, ?, ?, ?)
                """,
                (now, actor_name, f"Nueva acción [{atype}] asignada a {resp}: {payload.get('description', '')[:120]}", actor_id or 601, incident_id),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM core_incidentaction WHERE id = ?", (aid,)).fetchone())

    def eliminar_accion_incidente(self, incident_id: int, action_id: int, actor_id: Optional[int] = None) -> bool:
        with closing(self._pims_conn()) as conn:
            cur = conn.execute("DELETE FROM core_incidentaction WHERE id = ? AND incident_id = ?", (action_id, incident_id))
            conn.commit()
            return cur.rowcount > 0

    def listar_historial_incidente(self, incident_id: int) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute(
                "SELECT * FROM core_incidenthistory WHERE incident_id = ? ORDER BY changed_at ASC, id ASC",
                (incident_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def listar_adjuntos_incidente(self, incident_id: int) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute(
                "SELECT * FROM core_incidentattachment WHERE incident_id = ? ORDER BY uploaded_at DESC, id DESC",
                (incident_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def agregar_adjunto_incidente(
        self, incident_id: int, rel_path: str, file_name: str, actor_id: Optional[int] = None
    ) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO core_incidentattachment (file, file_name, uploaded_at, incident_id, uploaded_by_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (rel_path, file_name, now, incident_id, actor_id or 601),
            )
            att_id = cur.lastrowid
            actor_name = self._actor_label(conn, actor_id)
            conn.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, changed_by_id, incident_id)
                VALUES ('EVIDENCIA_ADJUNTA', ?, ?, ?, ?, ?)
                """,
                (now, actor_name, f"Evidencia adjuntada: {file_name}", actor_id or 601, incident_id),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM core_incidentattachment WHERE id = ?", (att_id,)).fetchone())

    def obtener_adjunto(self, att_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            row = conn.execute("SELECT * FROM core_incidentattachment WHERE id = ?", (att_id,)).fetchone()
            return dict(row) if row else None

    def obtener_incidente_por_hallazgo(self, hallazgo_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            row = conn.execute(
                """
                SELECT ci.id
                FROM a6_incident_ext ext
                JOIN core_incident ci ON ci.id = ext.incident_id
                WHERE ext.source_finding_id = ? AND ci.is_deleted = 0
                ORDER BY ci.id DESC
                LIMIT 1
                """,
                (hallazgo_id,),
            ).fetchone()
            inc_id = row["id"] if row else None
        return self.obtener_incidente_unsa(inc_id) if inc_id else None

    def promover_hallazgo_a_incidente(self, hallazgo_id: int, actor_id: Optional[int] = None) -> Dict[str, Any]:
        existing = self.obtener_incidente_por_hallazgo(hallazgo_id)
        if existing:
            return {"already_exists": True, "incident": existing}

        with closing(self._pims_conn()) as conn:
            h = conn.execute("SELECT * FROM hallazgos_dspm WHERE id = ?", (hallazgo_id,)).fetchone()
            if not h:
                raise KeyError("Hallazgo DSPM no encontrado.")
            hd = dict(h)

        regla = resolver_regla_con_fallback(hd.get("codigo_regla", "R-001"))
        sev = MAPA_SEVERIDAD_HALLAZGO.get(str(hd.get("nivel_riesgo", "MEDIO")).upper(), "M")
        inc_type = "PI" if regla.get("tipo_hallazgo") == "DOCUMENTAL" else "BF"
        inc = self.crear_incidente(
            {
                "title": f"{hd.get('titulo')} ({hd.get('elemento_afectado')})",
                "description": hd.get("descripcion"),
                "severity": sev,
                "impact": sev,
                "incident_type": inc_type,
                "involves_personal_data": True,
                "iso27701_control_id": regla["control_iso27701"] if regla else hd.get("control_iso27701", "A.3.12"),
                "regla_codigo": hd.get("codigo_regla"),
                "source_finding_id": hallazgo_id,
                "compromised_system": f"{hd.get('origen_archivo')} -> {hd.get('elemento_afectado')}",
                "multa_estimada_uit": hd.get("multa_estimada_uit", 5.0),
                "precedente_anpd": hd.get("precedente_anpd", ""),
                "reported_by": "Inspector SQL/PDF (DSPM UNSA)",
                "create_mc_draft": True,
                "initial_mc_action": regla.get("remediacion_sugerida", ""),
            },
            actor_id=actor_id,
        )
        return {"already_exists": False, "incident": inc}
