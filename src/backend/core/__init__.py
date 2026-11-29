"""Configuración, rutas canónicas, seguridad HTTP y catálogo de reglas DSPM."""

from .config import DEFAULT_DB_PATH, Settings, settings
from .paths import (
    BACKEND_DIR,
    DATA_DIR,
    DOCUMENTS_DIR,
    FRONTEND_DIR,
    KB_DATASETS_DIR,
    MEDIA_DIR,
    PROJECT_ROOT,
    SRC_DIR,
    TEMPLATES_DIR,
)
from .rules_catalog import (
    CATALOGO_REGLAS,
    VALOR_UIT_PEN,
    ReglaAuditoria,
    listar_todas_las_reglas,
    obtener_regla,
    resolver_regla_con_fallback,
)

__all__ = [
    "BACKEND_DIR",
    "CATALOGO_REGLAS",
    "DATA_DIR",
    "DEFAULT_DB_PATH",
    "DOCUMENTS_DIR",
    "FRONTEND_DIR",
    "KB_DATASETS_DIR",
    "MEDIA_DIR",
    "PROJECT_ROOT",
    "ReglaAuditoria",
    "SRC_DIR",
    "Settings",
    "TEMPLATES_DIR",
    "VALOR_UIT_PEN",
    "listar_todas_las_reglas",
    "obtener_regla",
    "resolver_regla_con_fallback",
    "settings",
]
