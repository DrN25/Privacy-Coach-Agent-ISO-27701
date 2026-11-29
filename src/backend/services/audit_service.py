"""
Servicio de Auditoría DSPM y Cumplimiento Normativo (Application Service).
Orquesta la evaluación determinista de las reglas canónicas R-001 a R-007
y No Conformidades documentales sobre el inventario de datos y cláusulas.
"""

from datetime import datetime
import re
from typing import Any, Dict, Iterable, List

from ..core.rules_catalog import resolver_regla_con_fallback
from ..infrastructure.repositories import AuditRepository, repository

_CATEGORIAS_SENSIBLES_R001 = frozenset({"DATOS_SALUD", "DATOS_BIOMETRICOS", "DATOS_SENSIBLES"})
_TIPOS_TEXTO_ABIERTO = ("VARCHAR", "TEXT", "CHARACTER VARYING", "CHAR")

_KW_R004_TACITO = ("TÁCITA", "TACITA", "AUTOMÁTICA", "AUTOMATICA", "MERA NAVEGACIÓN", "MERA NAVEGACION", "SE PRESUME")
_KW_R005_INDEFINIDO = ("INDEFINID", "PERPETU", "TIEMPO ILIMITADO", "SIN PLAZO DE PURGA", "DE FORMA INDEFINIDA", "SIN CADUCIDAD")
_KW_R006_EXTERIOR = ("EXTRANJERO", "FUERA DEL PERÚ", "FUERA DEL PAIS", "FUERA DEL PAÍS", "TRANSFRONTERIZ", "EXTERIOR", "OTRO PAÍS", "INTERNACIONAL", "JURISDICCIÓN EXTERNA")
_KW_R006_EXENCION = ("NO SE REQUERIRÁ", "NO REQUERIRÁ", "SIN REGISTRO", "RENUNCIA", "EXIME", "EXENCIÓN", "NO SERÁ NECESARIA LA INSCRIPCIÓN", "DISPENSA", "PRESCINDE")
_KW_R007_CARGA = ("NOTARIAL", "PRESENCIAL", "TASA", "COSTO", "ARANCEL", "PAGO PREVIO", "COBRO", "TARIFA", "COMISIÓN", "PRECIO")
_KW_R007_ARCO = ("ARCO", "ACCESO", "RECTIFICACI", "CANCELACI", "OPOSICI", "REVOCATORIA", "DERECHO")


def _es_tipo_texto_abierto(tipo_sql: str | None) -> bool:
    upper_t = (tipo_sql or "").strip().upper()
    return upper_t == "STRING" or upper_t.startswith(_TIPOS_TEXTO_ABIERTO)


def _contiene_alguno(texto_upper: str, keywords: Iterable[str]) -> bool:
    return any(kw in texto_upper for kw in keywords)


class AuditService:
    """Evalúa reglas deterministas DSPM + LPDP sin acoplar SQL en capa de aplicación."""

    def __init__(self, repo: AuditRepository = repository):
        self.repo = repo

    def _emitir_hallazgo_regla(
        self,
        codigo_regla: str,
        descripcion: str,
        elemento_afectado: str,
        origen_archivo: str,
    ) -> None:
        info = resolver_regla_con_fallback(codigo_regla)
        self.repo.insertar_hallazgo(
            {
                "codigo_regla": info["codigo"],
                "titulo": info["titulo"],
                "descripcion": descripcion,
                "nivel_riesgo": info["nivel_riesgo"],
                "elemento_afectado": elemento_afectado,
                "origen_archivo": origen_archivo,
                "control_iso27701": info["control_iso27701"],
                "principio_iso29100": info["principio_iso29100"],
                "articulo_ley29733": info["articulo_ley29733"],
                "directiva_seguridad": info["directiva_seguridad"],
                "multa_estimada_uit": info["multa_estimada_uit"],
                "multa_estimada_pen": info["multa_estimada_pen"],
                "precedente_anpd": info["precedente_anpd"],
                "fecha_deteccion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    def _evaluar_reglas_sql(self, activos: List[Dict[str, Any]]) -> None:
        salud_brechas = [
            a
            for a in activos
            if a.get("categoria_sensible") in _CATEGORIAS_SENSIBLES_R001
            and _es_tipo_texto_abierto(a.get("tipo_sql"))
        ]
        if salud_brechas:
            cols = ", ".join(f"{r['nombre_tabla']}.{r['nombre_columna']}" for r in salud_brechas)
            self._emitir_hallazgo_regla(
                "R-001",
                f"Se detectaron campos sensibles de la organización almacenados en texto abierto sin funciones de cifrado de columna (pgcrypto/AES-256): {cols}.",
                cols,
                salud_brechas[0]["origen_archivo"],
            )

        pwd_brechas = [
            a
            for a in activos
            if a.get("categoria_sensible") == "CREDENCIALES_ACCESO"
            and (
                "32" in (a.get("tipo_sql") or "")
                or "md5" in (a.get("nombre_columna") or "").lower()
                or "sha1" in (a.get("nombre_columna") or "").lower()
            )
        ]
        if pwd_brechas:
            cols = ", ".join(f"{r['nombre_tabla']}.{r['nombre_columna']}" for r in pwd_brechas)
            self._emitir_hallazgo_regla(
                "R-002",
                f"La columna {cols} utiliza un esquema de longitud o algoritmo obsoleto (MD5/SHA1 sin sal) vulnerable a tablas arcoíris y ataques de fuerza bruta.",
                cols,
                pwd_brechas[0]["origen_archivo"],
            )

        cvv_brechas = [
            a
            for a in activos
            if any(tok in (a.get("nombre_columna") or "").lower() for tok in ("cvv", "cvc", "cod_seguridad"))
        ]
        if cvv_brechas:
            cols = ", ".join(f"{r['nombre_tabla']}.{r['nombre_columna']}" for r in cvv_brechas)
            self._emitir_hallazgo_regla(
                "R-003",
                f"Almacenamiento persistente de código de seguridad de pago CVV/CVC ({cols}) en violación del principio de proporcionalidad y estándares internacionales de pago.",
                cols,
                cvv_brechas[0]["origen_archivo"],
            )

    def _evaluar_reglas_contractuales(self, clausulas: List[Dict[str, Any]]) -> None:
        reglas_doc = (
            (
                "R-004",
                [c for c in clausulas if _contiene_alguno(c["texto_clausula"].upper(), _KW_R004_TACITO)],
                lambda titulo: f"La cláusula '{titulo}' estipula un consentimiento tácito o automático, vulnerando el requisito legal de manifestación libre, previa, expresa e inequívoca.",
            ),
            (
                "R-005",
                [c for c in clausulas if _contiene_alguno(c["texto_clausula"].upper(), _KW_R005_INDEFINIDO)],
                lambda titulo: f"La cláusula '{titulo}' declara retención por tiempo indefinido o ilimitado, vulnerando la obligación legal de fijar plazos objetivos de expiración y supresión.",
            ),
            (
                "R-006",
                [
                    c
                    for c in clausulas
                    if _contiene_alguno(c["texto_clausula"].upper(), _KW_R006_EXTERIOR)
                    and _contiene_alguno(c["texto_clausula"].upper(), _KW_R006_EXENCION)
                ],
                lambda titulo: f"La cláusula '{titulo}' contempla transferencias internacionales de datos hacia servidores fuera del país eximiendo o prescindiendo del registro formal ante el Registro Nacional de Protección de Datos Personales.",
            ),
            (
                "R-007",
                [
                    c
                    for c in clausulas
                    if _contiene_alguno(c["texto_clausula"].upper(), _KW_R007_CARGA)
                    and _contiene_alguno(c["texto_clausula"].upper(), _KW_R007_ARCO)
                ],
                lambda titulo: f"La cláusula '{titulo}' impone requisitos gravosos (tasas administrativas o comparecencia/carta notarial obligatoria) para ejercer derechos ARCO, vulnerando el principio de gratuidad.",
            ),
        )

        for codigo, matches, build_desc in reglas_doc:
            if matches:
                titulos = ", ".join(dict.fromkeys(m["titulo_clausula"] for m in matches))
                self._emitir_hallazgo_regla(
                    codigo,
                    build_desc(matches[0]["titulo_clausula"]),
                    titulos,
                    matches[0]["documento"],
                )

    def _evaluar_no_conformidades_auditoria(self, clausulas: List[Dict[str, Any]]) -> None:
        for nc in clausulas:
            if (nc.get("tipo_clausula") or "") != "AUDITORIA_NC":
                continue
            m_ctrl = re.search(
                r"\b([AB]\.[123](?:\.[0-9]+){1,2})\b",
                f"{nc.get('numero_clausula') or ''} {nc['texto_clausula']}",
                re.IGNORECASE,
            )
            ctrl_id = m_ctrl.group(1).upper() if m_ctrl else "A.3.15"
            self.repo.insertar_hallazgo(
                {
                    "codigo_regla": "AUD-NC",
                    "titulo": f"No Conformidad de Auditoría ({ctrl_id}): {nc['titulo_clausula']}",
                    "descripcion": nc["texto_clausula"],
                    "nivel_riesgo": "ALTO",
                    "elemento_afectado": nc["titulo_clausula"],
                    "origen_archivo": nc["documento"],
                    "control_iso27701": ctrl_id,
                    "principio_iso29100": "Cumplimiento PIMS (Cláusula 9.2 / 10.2)",
                    "articulo_ley29733": "Art. 17 y 39 (Medidas de Seguridad y Responsabilidad)",
                    "directiva_seguridad": "ISO/IEC 27701:2025 Cláusula 9.2 / 10.2",
                    "multa_estimada_uit": 5.0,
                    "multa_estimada_pen": 5.0 * 5150.0,
                    "precedente_anpd": "Informe de Auditoría Interna PIMS UNSA",
                    "fecha_deteccion": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                }
            )

    def ejecutar_auditoria_completa(self) -> List[Dict[str, Any]]:
        """Ejecuta la auditoría DSPM completa y persiste los hallazgos."""
        self.repo.limpiar_hallazgos()
        activos = self.repo.listar_activos_con_origen()
        clausulas = self.repo.listar_clausulas_documentales()

        self._evaluar_reglas_sql(activos)
        self._evaluar_reglas_contractuales(clausulas)
        self._evaluar_no_conformidades_auditoria(clausulas)
        return self.repo.obtener_todos_los_hallazgos()


audit_service = AuditService()


def ejecutar_auditoria_dspm() -> List[Dict[str, Any]]:
    return audit_service.ejecutar_auditoria_completa()
