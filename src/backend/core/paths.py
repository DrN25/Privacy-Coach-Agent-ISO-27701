"""Resolución única y tipada de rutas físicas del proyecto."""

import os
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = CORE_DIR.parent
SRC_DIR = BACKEND_DIR.parent
PROJECT_ROOT = SRC_DIR.parent

DATA_DIR = SRC_DIR / "data"
FRONTEND_DIR = SRC_DIR / "frontend"
TEMPLATES_DIR = BACKEND_DIR / "templates"
KB_DATASETS_DIR = PROJECT_ROOT / "knowledge_base" / "datasets"
MEDIA_DIR = PROJECT_ROOT / "media"
DOCUMENTS_DIR = MEDIA_DIR / "documents"
ORIGINALES_UNSA_DIR = DOCUMENTS_DIR / "originales_unsa"
BD_SQL_DIR = PROJECT_ROOT / "BD"
LEGACY_MOCKUPS_DIR = SRC_DIR / "mockups"
LEGACY_TEMP_DIR = PROJECT_ROOT / "temp"

DEFAULT_DB_PATH = str(DATA_DIR / "unsa_pims.db")
LEGACY_DB_PATH = str(DATA_DIR / "empresa_conocimiento.db")


def get_active_db_path() -> Path:
    """Retorna la ruta resuelta a la base de datos SQLite principal según DATABASE_PATH."""
    return Path(os.getenv("DATABASE_PATH", DEFAULT_DB_PATH)).resolve()


def get_schema_db_paths(main_db_path: Path | None = None) -> dict[str, Path]:
    """Retorna las rutas de la base principal y los esquemas ATTACH (normativa, unsa_info, plataforma)."""
    base = Path(main_db_path).resolve() if main_db_path else get_active_db_path()
    stem = base.stem
    parent = base.parent
    return {
        "main": base,
        "normativa": parent / f"{stem}_normativa.db",
        "unsa_info": parent / f"{stem}_unsa_info.db",
        "plataforma": parent / f"{stem}_plataforma.db",
    }


def get_writable_uploads_dir() -> Path:
    """Directorio escribible para documentos subidos junto a la BD activa."""
    return get_active_db_path().parent / "uploads"


def get_writable_evidences_dir() -> Path:
    """Directorio escribible para evidencias adjuntas junto a la BD activa."""
    return get_active_db_path().parent / "evidencias_uploads"


def get_documents_directory() -> Path:
    """Retorna el directorio principal de corpus documental institucional."""
    if DOCUMENTS_DIR.exists() and any(DOCUMENTS_DIR.iterdir()):
        return DOCUMENTS_DIR
    if LEGACY_MOCKUPS_DIR.exists():
        return LEGACY_MOCKUPS_DIR
    return DOCUMENTS_DIR


def resolve_physical_document(filename: str) -> str:
    """Localiza en orden de prioridad la ruta física de un documento del corpus o carga."""
    safe_name = os.path.basename(filename or "")
    if not safe_name or safe_name != filename:
        return ""
    candidates = [
        get_writable_uploads_dir() / safe_name,
        ORIGINALES_UNSA_DIR / safe_name,
        DOCUMENTS_DIR / safe_name,
        MEDIA_DIR / "uploads" / safe_name,
        LEGACY_MOCKUPS_DIR / safe_name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return ""


def resolve_docx_template(filename: str) -> str:
    """Localiza plantillas .docx empaquetadas en src/backend/templates/ o temp/."""
    bundled = TEMPLATES_DIR / filename
    if bundled.exists():
        return str(bundled)
    return str(LEGACY_TEMP_DIR / filename)
