"""Fachada pública del paquete multi-esquema SQLite, migraciones y semilla UNSA."""

from .connection import (
    ATTACHED_SCHEMAS,
    DB_PATH,
    DEFAULT_DB_PATH,
    attach_sqlite_schemas,
    get_db_connection,
    get_sqlite_connection,
    init_db,
)
from .normativa_schema import init_normativa_schema_db
from .pg_migrator import migrate_postgres_bd_to_sqlite
from .schema import (
    ensure_pims_migrations,
    init_core_and_dspm_tables,
    init_dspm_tables,
    init_pims_tables,
)
from .seed import seed_pims_data

__all__ = [
    "ATTACHED_SCHEMAS",
    "DB_PATH",
    "DEFAULT_DB_PATH",
    "attach_sqlite_schemas",
    "ensure_pims_migrations",
    "get_db_connection",
    "get_sqlite_connection",
    "init_core_and_dspm_tables",
    "init_db",
    "init_dspm_tables",
    "init_normativa_schema_db",
    "init_pims_tables",
    "migrate_postgres_bd_to_sqlite",
    "seed_pims_data",
]
