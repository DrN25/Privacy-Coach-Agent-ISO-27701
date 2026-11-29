"""Base compartida para los repositorios SQLite del sistema PIMS y DSPM."""

import json
import logging
import sqlite3
from typing import Any, Dict, Optional

from ...core.rules_catalog import VALOR_UIT_PEN
from ..database import get_db_connection, get_sqlite_connection
from ..database.schema import ensure_pims_migrations, init_pims_tables

logger = logging.getLogger("pims.repository")

MAPA_SEVERIDAD_HALLAZGO = {
    "CRÍTICO": "C",
    "CRITICO": "C",
    "MUY GRAVE": "C",
    "ALTO": "A",
    "GRAVE": "A",
    "MEDIO": "M",
    "LEVE": "B",
    "BAJO": "B",
}


def safe_json_loads(raw: Any, default: Any):
    """Deserializa JSON de columnas SQLite devolviendo `default` si falla."""
    if raw is None:
        return default
    if isinstance(raw, (list, dict)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


class BaseRepositoryMixin:
    """Gestión de conexiones seguras, etiquetas de auditoría y secuencias anuales."""

    def __init__(self, connection_factory=get_db_connection):
        self.get_conn = connection_factory

    def _pims_conn(self) -> sqlite3.Connection:
        """Retorna conexión SQLite garantizando inicialización de tablas y semilla PIMS."""
        conn = get_sqlite_connection()
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='core_incident'"
        ).fetchone()
        if not row:
            init_pims_tables(conn)
        else:
            ensure_pims_migrations(conn)
        return conn

    def _dspm_conn(self) -> sqlite3.Connection:
        """Retorna conexión SQLite garantizando tablas DSPM e PIMS inicializadas."""
        conn = get_sqlite_connection()
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='hallazgos_dspm'"
        ).fetchone()
        if not row:
            from ..database.schema import init_core_and_dspm_tables
            init_core_and_dspm_tables(conn)
        return conn

    def _actor_label(self, conn: sqlite3.Connection, actor_id: Optional[int]) -> str:
        if actor_id:
            row = conn.execute(
                """
                SELECT u.first_name, u.last_name, p.position
                FROM auth_user u
                LEFT JOIN core_userprofile p ON p.user_id = u.id
                WHERE u.id = ?
                """,
                (actor_id,),
            ).fetchone()
            if row:
                full_name = f"{row['first_name']} {row['last_name']}".strip()
                return f"{full_name} ({row['position']})" if row["position"] else full_name
        cfg = conn.execute("SELECT dpo_name FROM a6_system_config WHERE id = 1").fetchone()
        return cfg["dpo_name"] if cfg else "Abog. Carlos Mendoza Valdivia (DPO UNSA)"

    def _config_row(self, conn: sqlite3.Connection) -> Dict[str, Any]:
        row = conn.execute("SELECT * FROM a6_system_config WHERE id = 1").fetchone()
        if row:
            return dict(row)
        return {
            "id": 1,
            "org_name": "Universidad Nacional de San Agustín de Arequipa",
            "org_ruc": "20140798781",
            "legal_rep_name": "Dr. Hugo Rojas Flores",
            "dpo_user_id": 601,
            "dpo_name": "Abog. Carlos Mendoza Valdivia (DPO UNSA)",
            "dpo_email": "dpo@unsa.edu.pe",
            "ciso_user_id": 604,
            "uit_value_pen": VALOR_UIT_PEN,
        }

    def _next_code(self, conn: sqlite3.Connection, table: str, prefix: str, year: int) -> str:
        like_pat = f"{prefix}-{year}-%"
        if table == "core_incident":
            rows = conn.execute("SELECT incident_code FROM core_incident WHERE incident_code LIKE ?", (like_pat,)).fetchall()
        elif table == "a6_corrective_action":
            rows = conn.execute("SELECT mc_code FROM a6_corrective_action WHERE mc_code LIKE ?", (like_pat,)).fetchall()
        else:
            raise ValueError(f"Tabla no soportada en _next_code: {table}")

        max_seq = 0
        for row in rows:
            try:
                seq = int(str(row[0]).split("-")[-1])
                max_seq = max(max_seq, seq)
            except (ValueError, IndexError) as exc:
                logger.debug("Omitiendo código malformado al calcular secuencia (%s)", type(exc).__name__)
        return f"{prefix}-{year}-{max_seq + 1:03d}"
