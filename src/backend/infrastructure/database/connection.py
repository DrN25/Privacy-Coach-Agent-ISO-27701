"""Conexión SQLite multi-esquema (WAL, foreign_keys, ATTACH DATABASE) e inicialización idempotente."""

import logging
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Dict

from ...core.paths import DEFAULT_DB_PATH, LEGACY_DB_PATH, get_active_db_path, get_schema_db_paths

logger = logging.getLogger("pims.db")

DB_PATH = str(get_active_db_path())
ATTACHED_SCHEMAS = ("normativa", "unsa_info", "plataforma")


def _configure_sqlite_connection(conn: sqlite3.Connection, read_only: bool = False) -> None:
    """Aplica pragmas esenciales por conexión según buenas prácticas SQLite."""
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 5000;")
    if read_only:
        conn.execute("PRAGMA query_only = ON;")
    else:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA synchronous = NORMAL;")


def attach_sqlite_schemas(
    conn: sqlite3.Connection,
    main_db_path: Path | None = None,
    read_only: bool = False,
) -> Dict[str, Path]:
    """Adjunta mediante ATTACH DATABASE los esquemas hermanos existentes (`normativa`, `unsa_info`, `plataforma`)."""
    schema_paths = get_schema_db_paths(main_db_path)
    already_attached = {row[1] for row in conn.execute("PRAGMA database_list;").fetchall()}
    for alias in ATTACHED_SCHEMAS:
        db_file = schema_paths[alias]
        if alias in already_attached or not db_file.exists():
            continue
        target_uri = f"file:{db_file.resolve()}?mode=ro" if read_only else str(db_file.resolve())
        conn.execute(f"ATTACH DATABASE ? AS [{alias}]", (target_uri,))
    return schema_paths


def _ensure_seeded_copy(db_path: str) -> None:
    """Copia la base local o migra empresa_conocimiento.db en el mismo volumen (/var/data/) si unsa_pims.db no existe."""
    target_main = Path(db_path).resolve()
    target_needs_init = not target_main.exists() or target_main.stat().st_size == 0
    if not target_needs_init:
        return

    sibling_legacy = target_main.parent / "empresa_conocimiento.db"
    if sibling_legacy.exists() and sibling_legacy.resolve() != target_main and sibling_legacy.stat().st_size > 0:
        shutil.copy2(sibling_legacy, target_main)
        return

    seed_main = Path(DEFAULT_DB_PATH).resolve()
    if not seed_main.exists():
        legacy_seed = Path(LEGACY_DB_PATH).resolve()
        if legacy_seed.exists():
            seed_main = legacy_seed

    if target_main != seed_main and seed_main.exists():
        target_main.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(seed_main, target_main)

        src_schemas = get_schema_db_paths(seed_main)
        dst_schemas = get_schema_db_paths(target_main)
        for alias in ATTACHED_SCHEMAS:
            if src_schemas[alias].exists() and not dst_schemas[alias].exists():
                shutil.copy2(src_schemas[alias], dst_schemas[alias])


_ensure_seeded_copy(DB_PATH)


def get_sqlite_connection(attach_schemas: bool = True) -> sqlite3.Connection:
    """Retorna conexión SQLite local con pragmas WAL/FK activos y esquemas ATTACH."""
    active_main = get_active_db_path()
    active_main.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(active_main), timeout=5.0)
    _configure_sqlite_connection(conn, read_only=False)
    if attach_schemas:
        attach_sqlite_schemas(conn, active_main, read_only=False)
    return conn


def get_db_connection(attach_schemas: bool = True) -> sqlite3.Connection:
    """Punto único de conexión SQLite multi-esquema."""
    return get_sqlite_connection(attach_schemas=attach_schemas)


def init_db() -> None:
    """Inicializa el esquema principal (`unsa_pims.db`) y sincroniza los esquemas `normativa`, `unsa_info` y `plataforma`."""
    from .normativa_schema import init_normativa_schema_db
    from .pg_migrator import migrate_postgres_bd_to_sqlite
    from .schema import init_core_and_dspm_tables

    active_main = get_active_db_path()
    _ensure_seeded_copy(str(active_main))
    schemas = get_schema_db_paths(active_main)

    init_normativa_schema_db(schemas["normativa"])
    migrate_postgres_bd_to_sqlite(schemas["unsa_info"], schemas["plataforma"])

    conn = get_sqlite_connection(attach_schemas=False)
    try:
        init_core_and_dspm_tables(conn)
        attach_sqlite_schemas(conn, active_main, read_only=False)
    finally:
        conn.close()
