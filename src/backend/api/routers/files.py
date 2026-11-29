"""
Router de Gestión de Archivos y Carga Documental Institucional UNSA.
Endpoints: /api/mockups, /api/documents/raw, /api/documents/{archivo_id}/preview,
/api/documents/{archivo_id}/raw, /api/upload, DELETE /api/documents/{archivo_id}.
"""

import os
import shutil

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from ...core.paths import PROJECT_ROOT, get_writable_uploads_dir
from ...services.document_processor import document_processor
from ..dependencies import RepoDep

router = APIRouter(tags=["Files"])

_DESCRIPCIONES_UNSA = {
    "RR_0503_2026_Creacion_CSIRT_UNSA.pdf": "Resolución Rectoral conformación del CSIRT-UNSA (Equipo de Respuesta a Incidentes)",
    "RR_0987_2025_Designacion_Oficial_Proteccion_Datos_UNSA.pdf": "Resolución Rectoral designación oficial del Oficial de Datos Personales (DPO UNSA)",
    "RR_1234_2026_Designacion_Oficial_Gobierno_Datos_UNSA.pdf": "Resolución Rectoral designación de la Oficial de Gobierno de Datos (OGD UNSA)",
    "RR_1244_2025_Designacion_Oficial_Seguridad_Confianza_Digital_UNSA.pdf": "Resolución Rectoral designación del Oficial de Seguridad y Confianza Digital (CISO)",
    "RCU_0085_2026_Reglamento_Admision_Pregrado_UNSA_v5.pdf": "Reglamento Oficial Proceso de Admisión Pregrado versión 5 vigente (32 páginas)",
    "RR_1130_2026_TUPA_Procedimiento_Grados_Titulos_UNSA.pdf": "TUPA Oficial Procedimiento N° 73 Grados Académicos y Títulos (12 páginas)",
    "Convenios_Oficiales_Suscritos_UNSA_2009_2026.pdf": "Padrón Oficial de Convenios Suscritos por la UNSA 2009-2026 (82 páginas)",
    "Reglamento_Proteccion_Datos_Estudiantes_UNSA.pdf": "Reglamento Institucional de Protección y Transparencia de Datos Estudiantes",
    "Padron_Miembros_Mesa_Elecciones_Pregrado_UNSA.pdf": "Padrón Electoral Oficial con datos de estudiantes y mesas (27 páginas)",
    "Resultados_Ingresantes_Posgrado_IIFase_UNSA.pdf": "Resultados Oficiales del Concurso de Admisión Posgrado con postulantes (22 páginas)",
    "schema_unsa_servicios_centrales.sql": "Esquema DDL de Servicios Centrales UNSA (SISUNSA, Hospital, Admisión, Pagos)",
    "Reglamento_Admision_Pregrado_UNSA_2026.pdf": "Reglamento General de Admisión Pregrado (Biometría, Huella, RCU N° 0103-2026)",
    "TUPA_UNSA_Procedimientos_Administrativos_2026.pdf": "TUPA Institucional UNSA (Procedimientos de Derechos ARCO y Tasas - R.R. 0214-2026)",
    "Directiva_Seguridad_Informacion_RR_0503_2026_UNSA.pdf": "Directiva de Seguridad TI y Notificación de Brechas PII (R.R. 0503-2026)",
    "Reglamento_Comedor_Universitario_SISCOM_UNSA.pdf": "Reglamento de Bienestar Estudiantil y Comedores SISCOM (DUDE / RCU N° 0340-2025)",
    "Manual_Procedimientos_Hospital_Docente_Zamacola_UNSA.pdf": "Manual de Procedimientos y Custodia de Historias Clínicas (Hospital Docente Zamácola)",
    "Contrato_DPA_Google_Workspace_Education_UNSA_2026.pdf": "Acuerdo de Tratamiento de Datos (DPA) Google Workspace for Education (R.R. 0089-2026)",
    "Directiva_Correo_Institucional_Nube_OTI_UNSA.pdf": "Directiva de Correo Institucional, MFA y Servicios Nube (OTI / R.R. 0412-2024)",
    "Reglamento_Etica_Investigacion_Ensayos_Clinicos_VRI_UNSA.pdf": "Reglamento de Ética y Protección de Datos en Ensayos Clínicos (VRI / RCU N° 0285-2025)",
    "Convenio_Pasarela_Pagos_Tesoreria_BancoNacion_UNSA.pdf": "Convenio de Recaudación Electrónica Págalo.pe y No Almacenamiento de CVV (R.R. 0178-2025)",
    "Reglamento_Grados_Titulos_Archivo_SanAgustin_UNSA.pdf": "Reglamento de Grados y Custodia Histórica Documental en San Agustín 115 (RCU N° 0055-2024)",
}


def obtener_base_dir() -> str:
    """Retorna la raíz del proyecto (directorio de trabajo TIF)."""
    return str(PROJECT_ROOT)


def obtener_directorio_documentos() -> str:
    """Retorna la ruta al directorio de documentos institucionales de la UNSA."""
    base_dir = obtener_base_dir()
    media_docs = os.path.join(base_dir, "media", "documents")
    if os.path.exists(media_docs) and os.listdir(media_docs):
        return media_docs
    mockups_dir = os.path.join(base_dir, "src", "mockups")
    if os.path.exists(mockups_dir):
        return mockups_dir
    return media_docs


def buscar_ruta_archivo_fisico(nombre_archivo: str) -> str:
    """Localiza la ruta real en disco del archivo buscado evitando traversal."""
    safe_name = os.path.basename(nombre_archivo or "")
    if not safe_name or safe_name != nombre_archivo:
        return ""
    base_dir = obtener_base_dir()
    rutas_candidatas = [
        os.path.join(base_dir, "media", "uploads", safe_name),
        str(get_writable_uploads_dir() / safe_name),
        os.path.join(base_dir, "media", "documents", "originales_unsa", safe_name),
        os.path.join(base_dir, "media", "documents", safe_name),
        os.path.join(base_dir, "src", "mockups", safe_name),
    ]
    for r in rutas_candidatas:
        if os.path.exists(r) and os.path.isfile(r):
            return r
    return ""


def _resolver_media_type(nombre: str) -> str:
    low = nombre.lower()
    if low.endswith(".pdf"):
        return "application/pdf"
    if low.endswith(".docx"):
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return "text/plain; charset=utf-8"


def _inferir_descripcion(nombre: str, tipo: str) -> str:
    if nombre in _DESCRIPCIONES_UNSA:
        return _DESCRIPCIONES_UNSA[nombre]
    if tipo == "SQL":
        return "Esquema de base de datos relacional (DDL)"
    low = nombre.lower()
    if "politica" in low or "reglamento" in low:
        return "Reglamento / Política de protección de datos personales"
    if "contrato" in low or "dpa" in low:
        return "Contrato de encargo y tratamiento de datos personales"
    if "tupa" in low or "directiva" in low:
        return "Normativa y procedimientos administrativos institucionales"
    return f"Documento institucional ({tipo})"


@router.get("/api/mockups")
def get_mockups(repo: RepoDep):
    """Lista los documentos institucionales disponibles en el repositorio oficial UNSA."""
    base_dir = obtener_base_dir()
    docs_dir = os.path.join(base_dir, "media", "documents")
    real_dir = os.path.join(docs_dir, "originales_unsa")
    archivos = []
    vistos = set()

    mapa_db = repo.listar_mapa_archivos_cargados()
    for folder in (real_dir, docs_dir):
        if not os.path.exists(folder):
            continue
        for f in sorted(os.listdir(folder)):
            path = os.path.join(folder, f)
            if os.path.isfile(path) and f not in vistos:
                vistos.add(f)
                tipo = f.split(".")[-1].upper()
                aid = mapa_db.get(f)
                archivos.append(
                    {
                        "id": aid,
                        "nombre": f,
                        "nombre_archivo": f,
                        "tamano": os.path.getsize(path),
                        "tipo": tipo,
                        "descripcion": _inferir_descripcion(f, tipo),
                        "es_original_unsa": "originales_unsa" in folder,
                        "cargado_en_db": aid is not None,
                        "raw_url": f"/api/documents/raw?filename={f}",
                    }
                )
    return {"mockups": archivos}


@router.get("/api/documents/raw")
def get_raw_document_by_name(filename: str):
    """Sirve directamente cualquier archivo del repositorio institucional por nombre."""
    ruta = buscar_ruta_archivo_fisico(filename)
    if not ruta or not os.path.exists(ruta):
        raise HTTPException(status_code=404, detail=f"El archivo físico '{filename}' no está disponible.")
    return FileResponse(
        ruta,
        media_type=_resolver_media_type(filename),
        content_disposition_type="inline",
        filename=os.path.basename(filename),
        headers={"Content-Disposition": f'inline; filename="{os.path.basename(filename)}"'},
    )


@router.get("/api/documents/{archivo_id}/preview")
def preview_document(archivo_id: str, repo: RepoDep):
    """Retorna la vista previa estructurada del documento: cláusulas, columnas y metadatos."""
    archivo_dict = repo.obtener_archivo_por_id(int(archivo_id)) if str(archivo_id).isdigit() else None
    if not archivo_dict:
        archivo_dict = repo.obtener_archivo_por_nombre(str(archivo_id))

    if not archivo_dict:
        ruta_fisica = buscar_ruta_archivo_fisico(str(archivo_id))
        if ruta_fisica and os.path.exists(ruta_fisica):
            proc_res = document_processor.procesar_archivo(
                ruta_fisica, nombre_original=os.path.basename(ruta_fisica)
            )
            new_id = proc_res.get("archivo_id")
            if new_id:
                return preview_document(str(new_id), repo)
        raise HTTPException(status_code=404, detail="Documento no encontrado en base de datos ni en disco.")

    actual_id = archivo_dict["id"]
    clausulas = repo.obtener_clausulas_por_archivo(actual_id)
    columnas = repo.obtener_columnas_por_archivo(actual_id)

    ruta_fisica = buscar_ruta_archivo_fisico(archivo_dict["nombre_archivo"])
    tiene_archivo_fisico = bool(ruta_fisica and os.path.exists(ruta_fisica))

    return {
        "archivo": archivo_dict,
        "clausulas": clausulas,
        "total_clausulas": len(clausulas),
        "columnas_sensibles": columnas,
        "total_columnas": len(columnas),
        "tiene_archivo_fisico": tiene_archivo_fisico,
        "raw_url": f"/api/documents/raw?filename={archivo_dict['nombre_archivo']}" if tiene_archivo_fisico else None,
    }


@router.get("/api/documents/{archivo_id}/raw")
def get_raw_document(archivo_id: str, repo: RepoDep):
    """Sirve el archivo físico original para visualización nativa en el navegador."""
    nombre = None
    if str(archivo_id).isdigit():
        row = repo.obtener_archivo_por_id(int(archivo_id))
        if row:
            nombre = row["nombre_archivo"]

    if not nombre:
        nombre = str(archivo_id)

    ruta = buscar_ruta_archivo_fisico(nombre)
    if not ruta or not os.path.exists(ruta):
        raise HTTPException(status_code=404, detail=f"El archivo físico '{nombre}' no está disponible en disco.")

    return FileResponse(
        ruta,
        media_type=_resolver_media_type(nombre),
        content_disposition_type="inline",
        filename=os.path.basename(nombre),
        headers={"Content-Disposition": f'inline; filename="{os.path.basename(nombre)}"'},
    )


@router.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """Carga y procesa un nuevo documento (.pdf, .sql, .docx, .md, .txt) extrayendo texto, OCR y AST."""
    safe_filename = os.path.basename(file.filename or "")
    if not safe_filename or safe_filename != file.filename:
        raise HTTPException(status_code=400, detail="Nombre de archivo inválido.")

    if not safe_filename.lower().endswith((".sql", ".pdf", ".docx", ".md", ".txt")):
        raise HTTPException(status_code=400, detail="Formato no soportado. Suba archivos SQL, PDF, DOCX, MD o TXT.")

    temp_dir = os.path.join(obtener_base_dir(), "media", "uploads")
    try:
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, safe_filename)
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except OSError:
        temp_dir = str(get_writable_uploads_dir())
        os.makedirs(temp_dir, exist_ok=True)
        temp_path = os.path.join(temp_dir, safe_filename)
        file.file.seek(0)
        with open(temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

    try:
        resultado = document_processor.procesar_archivo(temp_path, safe_filename)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error al procesar archivo: {exc}") from exc

    return {
        "mensaje": f"Archivo '{safe_filename}' procesado e integrado al repositorio institucional.",
        "archivo_id": resultado.get("archivo_id"),
        "tipo": resultado.get("tipo"),
        "tamano": resultado.get("tamano"),
        "necesita_reanalisis": True,
    }


@router.delete("/api/documents/{archivo_id}")
def delete_document(archivo_id: int, repo: RepoDep):
    """Elimina un documento del repositorio institucional y su inventario asociado."""
    nombre = repo.eliminar_archivo_completo(archivo_id)
    if not nombre:
        raise HTTPException(status_code=404, detail="Archivo no encontrado.")

    return {
        "mensaje": f"Documento '{nombre}' eliminado del repositorio institucional.",
        "necesita_reanalisis": True,
    }
