"""Repositorio institucional: usuarios, configuración, destinatarios, activos, trazas y checkpoints BD."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from typing import Any, Dict, List, Optional

from ...core.paths import get_active_db_path, get_schema_db_paths
from ..database import get_sqlite_connection
from ..database.schema import ensure_pims_migrations
from ..database.seed import seed_pims_data
from .base import safe_json_loads


class OrganizationRepositoryMixin:
    """Directorios, configuración del sistema, logs de seguridad y respaldos SQLite."""

    def listar_usuarios(self) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute(
                """
                SELECT u.id, u.username, u.first_name, u.last_name,
                       TRIM(u.first_name || ' ' || u.last_name) AS full_name,
                       u.email, u.is_active, u.is_superuser,
                       p.area, p.position, p.is_platform_admin
                FROM auth_user u
                LEFT JOIN core_userprofile p ON p.user_id = u.id
                WHERE u.is_active = 1
                ORDER BY u.id ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def obtener_configuracion(self) -> Dict[str, Any]:
        with closing(self._pims_conn()) as conn:
            return self._config_row(conn)

    def actualizar_configuracion(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        allowed = {"org_name", "org_ruc", "legal_rep_name", "dpo_user_id", "dpo_name", "dpo_email", "ciso_user_id", "uit_value_pen"}
        with closing(self._pims_conn()) as conn:
            sets, params = [], []
            for k in allowed:
                if k in payload:
                    sets.append(f"{k} = ?")
                    params.append(payload[k])
            if sets:
                sets.append("updated_at = ?")
                params.append(now)
                sql_cfg = f"UPDATE a6_system_config SET {', '.join(sets)} WHERE id = 1"  # nosec B608: columns strictly allowlisted
                conn.execute(sql_cfg, params)
                conn.commit()
            return self._config_row(conn)

    def _snapshot_path(self) -> str:
        return f"{get_active_db_path()}.checkpoint.bak"

    def obtener_info_bd(self) -> Dict[str, Any]:
        active_path = get_active_db_path()
        db_path = str(active_path)
        snap_path = self._snapshot_path()
        schema_paths = get_schema_db_paths(active_path)
        schemas_info: Dict[str, Any] = {}

        with closing(self._pims_conn()) as conn:
            inc_count = conn.execute("SELECT COUNT(*) FROM core_incident WHERE is_deleted = 0").fetchone()[0]
            mc_count = conn.execute("SELECT COUNT(*) FROM a6_corrective_action").fetchone()[0]
            act_count = conn.execute("SELECT COUNT(*) FROM core_incidentaction").fetchone()[0]
            user_ver = conn.execute("PRAGMA user_version;").fetchone()[0]

            for alias, s_path in schema_paths.items():
                if not s_path.exists():
                    continue
                master_tbl = "sqlite_master" if alias == "main" else f"[{alias}].sqlite_master"
                tbl_cnt = conn.execute(
                    f"SELECT COUNT(*) FROM {master_tbl} WHERE type='table' AND name NOT LIKE 'sqlite_%'"  # nosec B608
                ).fetchone()[0]
                schemas_info[alias] = {
                    "file": s_path.name,
                    "tables": tbl_cnt,
                    "size_kb": round(s_path.stat().st_size / 1024, 1),
                }

        has_snap = os.path.exists(snap_path)
        snap_mtime = (
            datetime.fromtimestamp(os.path.getmtime(snap_path)).strftime("%Y-%m-%d %H:%M:%S")
            if has_snap
            else None
        )
        return {
            "db_name": active_path.name,
            "db_path": db_path,
            "db_size_kb": round(os.path.getsize(db_path) / 1024, 1) if os.path.exists(db_path) else 0,
            "schema_version": user_ver,
            "schemas": schemas_info,
            "incidents_count": inc_count,
            "corrective_actions_count": mc_count,
            "actions_count": act_count,
            "has_checkpoint": has_snap,
            "checkpoint_updated_at": snap_mtime,
        }

    def crear_checkpoint_bd(self) -> Dict[str, Any]:
        snap_path = self._snapshot_path()
        snap_tmp = f"{snap_path}.tmp"
        with closing(self._pims_conn()) as init_conn:
            init_conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
        try:
            with (
                closing(get_sqlite_connection(attach_schemas=False)) as src_conn,
                closing(sqlite3.connect(snap_tmp, timeout=5.0)) as dst_conn,
            ):
                src_conn.backup(dst_conn)
                if dst_conn.execute("PRAGMA integrity_check;").fetchone()[0] != "ok":
                    raise RuntimeError("El archivo de respaldo generado falló integrity_check.")
            os.replace(snap_tmp, snap_path)
        finally:
            if os.path.exists(snap_tmp):
                os.remove(snap_tmp)
        return self.obtener_info_bd()

    def restaurar_checkpoint_bd(self) -> Dict[str, Any]:
        snap_path = self._snapshot_path()
        if not os.path.exists(snap_path):
            raise FileNotFoundError("No existe un punto de control guardado para restaurar.")
        try:
            with closing(sqlite3.connect(snap_path, timeout=5.0)) as src_conn:
                if src_conn.execute("PRAGMA integrity_check;").fetchone()[0] != "ok":
                    raise ValueError("El archivo de respaldo está dañado o incompleto.")
                with closing(get_sqlite_connection(attach_schemas=False)) as dst_conn:
                    src_conn.backup(dst_conn)
                    ensure_pims_migrations(dst_conn)
                    dst_conn.execute("PRAGMA wal_checkpoint(TRUNCATE);")
                    dst_conn.commit()
        except sqlite3.DatabaseError as exc:
            raise ValueError("El archivo de respaldo no es una base SQLite válida.") from exc
        return self.obtener_info_bd()

    def restaurar_semilla_demo(self) -> Dict[str, Any]:
        with closing(self._pims_conn()) as conn:
            conn.executescript("""
                DELETE FROM core_incidentaction;
                DELETE FROM core_incidenthistory;
                DELETE FROM core_incidentattachment;
                DELETE FROM a6_corrective_action;
                DELETE FROM a6_incident_ext;
                DELETE FROM core_incident;
                DELETE FROM core_auditfinding;
                DELETE FROM core_securitylog;
                DELETE FROM core_incidentrecipient;
                DELETE FROM core_asset;
                DELETE FROM core_process;
                DELETE FROM core_userprofile;
                DELETE FROM auth_user;
                DELETE FROM a6_system_config;
            """)
            conn.commit()
            seed_pims_data(conn)
            conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
        return self.obtener_info_bd()

    def listar_destinatarios_notificacion(self, include_inactive: bool = False) -> List[Dict[str, Any]]:
        query = (
            "SELECT * FROM core_incidentrecipient ORDER BY id ASC"
            if include_inactive
            else "SELECT * FROM core_incidentrecipient WHERE is_active = 1 ORDER BY id ASC"
        )
        with closing(self._pims_conn()) as conn:
            items = [dict(r) for r in conn.execute(query).fetchall()]
        for it in items:
            it["is_active"] = bool(it.get("is_active", 1))
        return items

    def crear_destinatario(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with closing(self._pims_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO core_incidentrecipient (email, label, is_active, created_at) VALUES (?, ?, ?, ?)",
                (payload["email"], payload.get("label", ""), 1 if payload.get("is_active", True) else 0, now),
            )
            rid = cur.lastrowid
            conn.commit()
            row = dict(conn.execute("SELECT * FROM core_incidentrecipient WHERE id = ?", (rid,)).fetchone())
        row["is_active"] = bool(row["is_active"])
        return row

    def actualizar_destinatario(self, rec_id: int, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            sets, params = [], []
            for k in ("email", "label", "is_active"):
                if k in payload:
                    val = (1 if payload[k] else 0) if k == "is_active" else payload[k]
                    sets.append(f"{k} = ?")
                    params.append(val)
            if sets:
                params.append(rec_id)
                sql_rec = f"UPDATE core_incidentrecipient SET {', '.join(sets)} WHERE id = ?"  # nosec B608: columns strictly allowlisted
                conn.execute(sql_rec, params)
                conn.commit()
            row = conn.execute("SELECT * FROM core_incidentrecipient WHERE id = ?", (rec_id,)).fetchone()
            if not row:
                return None
            res = dict(row)
        res["is_active"] = bool(res["is_active"])
        return res

    def listar_trazas_seguridad(self, incident_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            if incident_id is not None:
                ext = conn.execute("SELECT asset_id FROM a6_incident_ext WHERE incident_id = ?", (incident_id,)).fetchone()
                if not ext or ext["asset_id"] is None:
                    return []
                rows = conn.execute(
                    "SELECT * FROM core_securitylog WHERE object_id = ? ORDER BY created_at DESC, id DESC LIMIT 50",
                    (ext["asset_id"],),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM core_securitylog ORDER BY id DESC LIMIT 50").fetchall()
            res = []
            for r in rows:
                d = dict(r)
                d["detail"] = safe_json_loads(d.get("detail"), d.get("detail"))
                res.append(d)
            return res

    def listar_activos_unsa(self) -> List[Dict[str, Any]]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute("SELECT * FROM core_asset WHERE is_deleted = 0 ORDER BY id ASC").fetchall()
            res = []
            for r in rows:
                d = dict(r)
                d["pii_controls"] = safe_json_loads(d.get("pii_controls"), [])
                d["data_categories"] = safe_json_loads(d.get("data_categories"), [])
                res.append(d)
            return res

    def contar_incidentes_por_control(self) -> Dict[str, int]:
        with closing(self._pims_conn()) as conn:
            rows = conn.execute(
                """
                SELECT ext.iso27701_control_id, COUNT(*) AS cnt
                FROM a6_incident_ext ext
                JOIN core_incident ci ON ci.id = ext.incident_id
                WHERE ci.is_deleted = 0
                GROUP BY ext.iso27701_control_id
                """
            ).fetchall()
            return {r["iso27701_control_id"]: r["cnt"] for r in rows if r["iso27701_control_id"]}
