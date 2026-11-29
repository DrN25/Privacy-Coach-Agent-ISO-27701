"""Repositorio de Medidas Correctivas D34 (Cláusula 10.2) y Revisión por la Dirección D35 (Cláusula 9.3)."""

from contextlib import closing
from datetime import datetime
from typing import Any, Dict, List, Optional

_MC_UPDATABLE_FIELDS = (
    "incident_id", "nonconformity_desc", "identified_on", "identified_by_id", "identified_by_name",
    "identified_signature", "root_cause", "similar_mc_ref", "action_required",
    "action_to_implement", "notify_who", "approved_by_name", "due_date",
    "responsible_id", "responsible_name", "implemented_on", "implemented_signature",
    "effectiveness_reviewed_on", "effectiveness_signature", "doc_changes_required",
    "doc_changes_signature", "status", "source_type", "iso27701_control_id",
)

_MC_SELECT_BY_ID = """
SELECT mc.*, ci.incident_code, ci.title AS incident_title, ci.severity AS incident_severity,
       ci.status AS incident_status,
       COALESCE(ext.iso27701_control_id, mc.iso27701_control_id, 'A.3.12') AS iso27701_control_id
FROM a6_corrective_action mc
LEFT JOIN core_incident ci ON ci.id = mc.incident_id
LEFT JOIN a6_incident_ext ext ON ext.incident_id = ci.id
"""


class CorrectiveActionRepositoryMixin:
    """CRUD unificado para D34 (vinculadas o independientes) y métricas ejecutivas D35."""

    def obtener_medida_correctiva(self, incident_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            row = conn.execute("SELECT * FROM a6_corrective_action WHERE incident_id = ?", (incident_id,)).fetchone()
            return dict(row) if row else None

    def obtener_medida_correctiva_por_id(self, mc_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            row = conn.execute(
                f"{_MC_SELECT_BY_ID} WHERE mc.id = ? AND (ci.id IS NULL OR ci.is_deleted = 0)",
                (mc_id,),
            ).fetchone()
            return dict(row) if row else None

    def _resolve_responsible_name(self, conn, payload: Dict[str, Any]) -> Optional[str]:
        resp_name = payload.get("responsible_name")
        resp_id = payload.get("responsible_id")
        if resp_id and not resp_name:
            user = conn.execute("SELECT first_name, last_name FROM auth_user WHERE id = ?", (int(resp_id),)).fetchone()
            if user:
                resp_name = f"{user['first_name']} {user['last_name']}".strip()
        return resp_name

    def _apply_mc_update(self, conn, where_col: str, where_val: int, payload: Dict[str, Any], now: str) -> None:
        sets, params = [], []
        for field in _MC_UPDATABLE_FIELDS:
            if field in payload:
                val = (
                    (1 if payload[field] else 0)
                    if field == "action_required"
                    else (None if field == "incident_id" and str(payload[field] or "").strip() == "" else payload[field])
                )
                sets.append(f"{field} = ?")
                params.append(val)
        if sets:
            sets.append("updated_at = ?")
            params.extend([now, where_val])
            sql_mc = f"UPDATE a6_corrective_action SET {', '.join(sets)} WHERE {where_col} = ?"  # nosec B608: columns and key strictly allowlisted
            conn.execute(sql_mc, params)

    def guardar_medida_correctiva(self, incident_id: int, payload: Dict[str, Any], actor_id: Optional[int] = None) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            inc = conn.execute("SELECT * FROM core_incident WHERE id = ? AND is_deleted = 0", (incident_id,)).fetchone()
            if not inc:
                raise KeyError("Incidente no encontrado.")
            existing = conn.execute("SELECT id FROM a6_corrective_action WHERE incident_id = ?", (incident_id,)).fetchone()
            cfg = self._config_row(conn)
            resp_id = payload.get("responsible_id")
            resp_name = self._resolve_responsible_name(conn, payload)

            if existing:
                self._apply_mc_update(conn, "incident_id", incident_id, payload, now)
            else:
                year = int((inc["detection_date"] or "2026")[:4])
                mc_code = payload.get("mc_code") or self._next_code(conn, "a6_corrective_action", "MC-UNSA", year)
                conn.execute(
                    """
                    INSERT INTO a6_corrective_action (
                        incident_id, mc_code, nonconformity_desc, identified_on, identified_by_id,
                        identified_by_name, identified_signature, root_cause, similar_mc_ref, action_required,
                        action_to_implement, notify_who, approved_by_name, due_date, responsible_id,
                        responsible_name, implemented_on, implemented_signature, effectiveness_reviewed_on,
                        effectiveness_signature, doc_changes_required, doc_changes_signature, status,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        incident_id, mc_code,
                        payload.get("nonconformity_desc") or inc["title"],
                        payload.get("identified_on") or inc["detection_date"],
                        payload.get("identified_by_id") or actor_id or 601,
                        payload.get("identified_by_name") or inc["reported_by"],
                        payload.get("identified_signature") or "",
                        payload.get("root_cause") or "",
                        payload.get("similar_mc_ref") or "",
                        1 if payload.get("action_required", 1) else 0,
                        payload.get("action_to_implement") or "",
                        payload.get("notify_who") or cfg["dpo_name"],
                        payload.get("approved_by_name") or cfg["dpo_name"],
                        payload.get("due_date") or "",
                        resp_id, resp_name or inc["assigned_to"],
                        payload.get("implemented_on") or "",
                        payload.get("implemented_signature") or "",
                        payload.get("effectiveness_reviewed_on") or "",
                        payload.get("effectiveness_signature") or "",
                        payload.get("doc_changes_required") or "",
                        payload.get("doc_changes_signature") or "",
                        payload.get("status") or "ABIERTA",
                        now, now,
                    ),
                )

            actor_name = self._actor_label(conn, actor_id)
            conn.execute(
                """
                INSERT INTO core_incidenthistory (event_type, changed_at, actor, description, changed_by_id, incident_id)
                VALUES ('MC_ACTUALIZADA', ?, ?, ?, ?, ?)
                """,
                (now, actor_name, f"Formulario D34 actualizado (Estado: {payload.get('status', 'ABIERTA')}).", actor_id or 601, incident_id),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM a6_corrective_action WHERE incident_id = ?", (incident_id,)).fetchone())

    def guardar_medida_correctiva_por_id(
        self, payload: Dict[str, Any], mc_id: Optional[int] = None, actor_id: Optional[int] = None
    ) -> Dict[str, Any]:
        inc_id = payload.get("incident_id")
        if inc_id is not None and str(inc_id).strip() != "":
            inc_id_int: Optional[int] = int(inc_id)
            if mc_id is None:
                return self.guardar_medida_correctiva(inc_id_int, payload, actor_id=actor_id)
        else:
            inc_id_int = None

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            cfg = self._config_row(conn)
            resp_id = payload.get("responsible_id")
            resp_name = self._resolve_responsible_name(conn, payload)
            actor_name = self._actor_label(conn, actor_id)

            if mc_id is not None:
                if not conn.execute("SELECT id FROM a6_corrective_action WHERE id = ?", (mc_id,)).fetchone():
                    raise KeyError("Medida correctiva no encontrada.")
                self._apply_mc_update(conn, "id", mc_id, payload, now)
                new_id = mc_id
            else:
                ident_on = payload.get("identified_on") or datetime.now().strftime("%Y-%m-%d")
                year = int(ident_on[:4]) if len(ident_on) >= 4 and ident_on[:4].isdigit() else datetime.now().year
                mc_code = payload.get("mc_code") or self._next_code(conn, "a6_corrective_action", "MC-UNSA", year)
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO a6_corrective_action (
                        incident_id, mc_code, nonconformity_desc, identified_on, identified_by_id,
                        identified_by_name, identified_signature, root_cause, similar_mc_ref, action_required,
                        action_to_implement, notify_who, approved_by_name, due_date, responsible_id,
                        responsible_name, implemented_on, implemented_signature, effectiveness_reviewed_on,
                        effectiveness_signature, doc_changes_required, doc_changes_signature, status,
                        source_type, iso27701_control_id, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inc_id_int, mc_code,
                        payload.get("nonconformity_desc") or "No conformidad registrada conforme a Cláusula 10.2.",
                        ident_on,
                        payload.get("identified_by_id") or actor_id or 601,
                        payload.get("identified_by_name") or actor_name,
                        payload.get("identified_signature") or "",
                        payload.get("root_cause") or "",
                        payload.get("similar_mc_ref") or "",
                        1 if payload.get("action_required", 1) else 0,
                        payload.get("action_to_implement") or "",
                        payload.get("notify_who") or cfg["dpo_name"],
                        payload.get("approved_by_name") or cfg["dpo_name"],
                        payload.get("due_date") or "",
                        resp_id, resp_name or actor_name,
                        payload.get("implemented_on") or "",
                        payload.get("implemented_signature") or "",
                        payload.get("effectiveness_reviewed_on") or "",
                        payload.get("effectiveness_signature") or "",
                        payload.get("doc_changes_required") or "",
                        payload.get("doc_changes_signature") or "",
                        payload.get("status") or "ABIERTA",
                        payload.get("source_type") or ("INCIDENTE" if inc_id_int else "MANUAL"),
                        payload.get("iso27701_control_id") or "A.3.12",
                        now, now,
                    ),
                )
                new_id = cur.lastrowid

            conn.commit()
        return self.obtener_medida_correctiva_por_id(new_id)  # type: ignore[return-value]

    def listar_medidas_correctivas(self, status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute(
                f"{_MC_SELECT_BY_ID} WHERE (ci.id IS NULL OR ci.is_deleted = 0) ORDER BY mc.id DESC"
            ).fetchall()
            items = [dict(r) for r in rows]
            if status_filter and status_filter != "ALL":
                items = [m for m in items if m.get("status") == status_filter]
            return items

    def obtener_resumen_revision_direccion_d35(self) -> Dict[str, Any]:
        items = self.listar_incidentes_unsa()
        mc_list = self.listar_medidas_correctivas()
        cfg = self.obtener_configuracion()

        years_map: Dict[int, Dict[str, int]] = {}
        crit_by_resp: Dict[str, Dict[str, Any]] = {}
        ctrl_counts: Dict[str, int] = {}

        for item in items:
            y = item["year"]
            ym = years_map.setdefault(y, {"year": y, "total": 0, "open": 0, "closed": 0, "critical": 0, "pii": 0, "tech": 0})
            ym["total"] += 1
            ym["closed" if item["status"] == "C" else "open"] += 1
            if item["severity"] == "C":
                ym["critical"] += 1
            ym["pii" if item["involves_personal_data"] else "tech"] += 1

            ctrl = item.get("iso27701_control_id") or "A.3.12"
            ctrl_counts[ctrl] = ctrl_counts.get(ctrl, 0) + 1

            if item["status"] != "C" and item["severity"] == "C":
                resp = item.get("assigned_to") or "Sin asignar"
                entry = crit_by_resp.setdefault(resp, {"responsible": resp, "count": 0, "codes": []})
                entry["count"] += 1
                entry["codes"].append(item["incident_code"])

        open_list = [i for i in items if i["status"] != "C"]
        disruptive = [i for i in items if i.get("severity") in ("C", "A")][:6]
        users = self.listar_usuarios()
        sin_mc = [i for i in items if not i.get("mc_id")]
        mc_pend = [m for m in mc_list if m["status"] in ("ABIERTA", "EN_PROGRESO")]
        return {
            "config": cfg,
            "users": users,
            "total_incidents": len(items),
            "open_incidents": len(open_list),
            "closed_incidents": len(items) - len(open_list),
            "open_critical": len([i for i in open_list if i["severity"] == "C"]),
            "pii_incidents": len([i for i in items if i["involves_personal_data"]]),
            "tech_non_pii": len([i for i in items if not i["involves_personal_data"]]),
            "by_year": [years_map[y] for y in sorted(years_map.keys())],
            "open_critical_by_responsible": sorted(crit_by_resp.values(), key=lambda x: -x["count"]),
            "disruptive_incidents": disruptive,
            "mc_items": mc_list,
            "top_controls": [
                {"control_id": k, "count": v}
                for k, v in sorted(ctrl_counts.items(), key=lambda kv: -kv[1])[:8]
            ],
            "corrective_actions": {
                "total": len(mc_list),
                "abiertas": len([m for m in mc_list if m["status"] == "ABIERTA"]),
                "en_progreso": len([m for m in mc_list if m["status"] == "EN_PROGRESO"]),
                "implementadas": len([m for m in mc_list if m["status"] == "IMPLEMENTADA"]),
                "verificadas": len([m for m in mc_list if m["status"] == "VERIFICADA"]),
                "pendientes": len(mc_pend),
            },
            "procedure_kpis": {
                "mc_iniciadas": len(mc_list),
                "mc_incompletas": len(mc_pend),
                "incidentes_sin_formulario_d34": len(sin_mc),
            },
        }
