"""Repositorio del Inspector DSPM: archivos cargados, columnas SQL, cláusulas, hallazgos e interacciones."""

from contextlib import closing
from datetime import datetime
from typing import Any, Dict, List, Optional


class InspectionRepositoryMixin:
    """Persistencia del módulo Inspector Documental / SQL y consultas del Coach."""

    def resetear_base_de_datos(self) -> None:
        with closing(self._dspm_conn()) as conn:
            for tbl in (
                "interacciones_coach",
                "hallazgos_dspm",
                "clausulas_documentales",
                "inventario_activos_datos",
                "archivos_cargados",
            ):
                conn.execute(f"DELETE FROM {tbl}")  # nosec B608: static allowlisted table list
            conn.commit()

    def obtener_estadisticas_globales(self) -> Dict[str, int]:
        with closing(self._dspm_conn()) as conn:
            return {
                "num_archivos": conn.execute("SELECT COUNT(*) as cnt FROM archivos_cargados").fetchone()["cnt"],
                "num_activos": conn.execute("SELECT COUNT(*) as cnt FROM inventario_activos_datos").fetchone()["cnt"],
                "num_hallazgos": conn.execute("SELECT COUNT(*) as cnt FROM hallazgos_dspm").fetchone()["cnt"],
            }

    def listar_mapa_archivos_cargados(self) -> Dict[str, int]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute("SELECT id, nombre_archivo FROM archivos_cargados").fetchall()
            return {r["nombre_archivo"]: r["id"] for r in rows}

    def listar_activos_con_origen(self) -> List[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute(
                """
                SELECT i.*, COALESCE(a.nombre_archivo, 'esquema_datos.sql') AS origen_archivo
                FROM inventario_activos_datos i
                LEFT JOIN archivos_cargados a ON i.archivo_id = a.id
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def listar_clausulas_documentales(self) -> List[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute(
                "SELECT id, documento, numero_clausula, titulo_clausula, texto_clausula, tipo_clausula FROM clausulas_documentales"
            ).fetchall()
            return [dict(r) for r in rows]

    def registrar_archivo(self, nombre: str, tipo: str, tamano: int, resumen: Optional[str] = None) -> int:
        with closing(self._dspm_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO archivos_cargados (nombre_archivo, tipo_archivo, fecha_carga, tamano_bytes, resumen_analisis)
                VALUES (?, ?, ?, ?, ?)
                """,
                (nombre, tipo, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), tamano, resumen or ""),
            )
            conn.commit()
            return cur.lastrowid

    def registrar_activo_columna(self, activo: Dict[str, Any]) -> int:
        with closing(self._dspm_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO inventario_activos_datos (
                    archivo_id, nombre_tabla, nombre_columna, tipo_sql,
                    es_clave_primaria, es_clave_foranea, categoria_sensible,
                    es_dato_sensible, nivel_confianza, candado_deteccion, recomendacion_seguridad
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    activo.get("archivo_id"), activo["nombre_tabla"], activo["nombre_columna"],
                    activo["tipo_sql"], 1 if activo.get("es_clave_primaria") else 0,
                    1 if activo.get("es_clave_foranea") else 0, activo.get("categoria_sensible", "NO_SENSIBLE"),
                    1 if activo.get("es_dato_sensible") else 0, activo.get("nivel_confianza", 1.0),
                    activo.get("candado_deteccion"), activo.get("recomendacion_seguridad"),
                ),
            )
            conn.commit()
            return cur.lastrowid

    def registrar_clausula(self, clausula: Dict[str, Any]) -> int:
        with closing(self._dspm_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO clausulas_documentales (
                    archivo_id, documento, numero_clausula, titulo_clausula,
                    texto_clausula, tipo_clausula, estado_cumplimiento, alerta_legal
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    clausula.get("archivo_id"), clausula["documento"], clausula.get("numero_clausula"),
                    clausula.get("titulo_clausula"), clausula["texto_clausula"], clausula.get("tipo_clausula"),
                    clausula.get("estado_cumplimiento", "OBSERVADO"), clausula.get("alerta_legal"),
                ),
            )
            conn.commit()
            return cur.lastrowid

    def limpiar_hallazgos(self) -> None:
        with closing(self._dspm_conn()) as conn:
            conn.execute("DELETE FROM hallazgos_dspm")
            conn.commit()

    def insertar_hallazgo(self, hallazgo: Dict[str, Any]) -> int:
        with closing(self._dspm_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO hallazgos_dspm (
                    codigo_regla, titulo, descripcion, nivel_riesgo, elemento_afectado, origen_archivo,
                    control_iso27701, principio_iso29100, articulo_ley29733, directiva_seguridad,
                    multa_estimada_uit, multa_estimada_pen, precedente_anpd, fecha_deteccion, estado
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hallazgo["codigo_regla"], hallazgo["titulo"], hallazgo["descripcion"],
                    hallazgo["nivel_riesgo"], hallazgo["elemento_afectado"], hallazgo["origen_archivo"],
                    hallazgo["control_iso27701"], hallazgo["principio_iso29100"], hallazgo["articulo_ley29733"],
                    hallazgo["directiva_seguridad"], hallazgo["multa_estimada_uit"], hallazgo["multa_estimada_pen"],
                    hallazgo["precedente_anpd"], hallazgo.get("fecha_deteccion", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                    hallazgo.get("estado", "PENDIENTE"),
                ),
            )
            conn.commit()
            return cur.lastrowid

    def obtener_todos_los_hallazgos(self) -> List[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute("SELECT * FROM hallazgos_dspm ORDER BY multa_estimada_uit DESC").fetchall()
            return [dict(r) for r in rows]

    def obtener_hallazgo_por_id(self, hallazgo_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            row = conn.execute("SELECT * FROM hallazgos_dspm WHERE id = ?", (hallazgo_id,)).fetchone()
            return dict(row) if row else None

    def obtener_vista_completa_base_datos(self) -> Dict[str, List[Dict[str, Any]]]:
        with closing(self._pims_conn()) as conn:
            archivos = [dict(r) for r in conn.execute("SELECT * FROM archivos_cargados ORDER BY id DESC").fetchall()]
            inventario = [dict(r) for r in conn.execute("SELECT * FROM inventario_activos_datos ORDER BY id ASC").fetchall()]
            clausulas = [dict(r) for r in conn.execute("SELECT * FROM clausulas_documentales ORDER BY id ASC").fetchall()]
            hallazgos = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT h.*,
                           (SELECT ci.id FROM a6_incident_ext ext
                            JOIN core_incident ci ON ci.id = ext.incident_id
                            WHERE ext.source_finding_id = h.id AND ci.is_deleted = 0
                            ORDER BY ci.id DESC LIMIT 1) AS promoted_incident_id,
                           (SELECT ci.incident_code FROM a6_incident_ext ext
                            JOIN core_incident ci ON ci.id = ext.incident_id
                            WHERE ext.source_finding_id = h.id AND ci.is_deleted = 0
                            ORDER BY ci.id DESC LIMIT 1) AS promoted_incident_code
                    FROM hallazgos_dspm h
                    ORDER BY h.multa_estimada_uit DESC
                    """
                ).fetchall()
            ]
            return {"archivos": archivos, "inventario": inventario, "clausulas": clausulas, "hallazgos": hallazgos}

    def guardar_interaccion_coach(
        self, hallazgo_id: int, rol: str, mensaje: str, reasoning: Optional[str] = None, parche: Optional[str] = None
    ) -> int:
        with closing(self._dspm_conn()) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO interacciones_coach (hallazgo_id, timestamp, rol, mensaje, pensamiento_reasoning, parche_sql)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (hallazgo_id, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), rol, mensaje, reasoning or "", parche or ""),
            )
            conn.commit()
            return cur.lastrowid

    def obtener_interacciones_por_hallazgo(self, hallazgo_id: int) -> List[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute("SELECT * FROM interacciones_coach WHERE hallazgo_id = ? ORDER BY id ASC", (hallazgo_id,)).fetchall()
            return [dict(r) for r in rows]

    def actualizar_estado_hallazgo(self, hallazgo_id: int, nuevo_estado: str) -> bool:
        with closing(self._dspm_conn()) as conn:
            cur = conn.execute("UPDATE hallazgos_dspm SET estado = ? WHERE id = ?", (nuevo_estado, hallazgo_id))
            conn.commit()
            return cur.rowcount > 0

    def obtener_hallazgo_por_codigo(self, codigo_regla: str) -> Optional[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            row = conn.execute("SELECT * FROM hallazgos_dspm WHERE codigo_regla = ?", (codigo_regla,)).fetchone()
            return dict(row) if row else None

    def buscar_clausulas_relacionadas(
        self, codigo_regla: str, archivo_origen: str, limit: int = 6
    ) -> List[Dict[str, Any]]:
        rule_pattern = f"%{codigo_regla}%"
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute(
                """
                SELECT documento, numero_clausula, titulo_clausula, texto_clausula, alerta_legal
                FROM clausulas_documentales
                WHERE titulo_clausula LIKE ? OR texto_clausula LIKE ? OR documento = ?
                ORDER BY CASE WHEN titulo_clausula LIKE ? OR texto_clausula LIKE ? THEN 0 ELSE 1 END
                LIMIT ?
                """,
                (rule_pattern, rule_pattern, archivo_origen, rule_pattern, rule_pattern, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def obtener_archivo_por_id(self, archivo_id: int) -> Optional[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            row = conn.execute("SELECT * FROM archivos_cargados WHERE id = ?", (archivo_id,)).fetchone()
            return dict(row) if row else None

    def obtener_archivo_por_nombre(self, nombre_archivo: str) -> Optional[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            row = conn.execute("SELECT * FROM archivos_cargados WHERE nombre_archivo = ?", (nombre_archivo,)).fetchone()
            return dict(row) if row else None

    def obtener_clausulas_por_archivo(self, archivo_id: int) -> List[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute(
                """
                SELECT numero_clausula, titulo_clausula, texto_clausula, tipo_clausula, estado_cumplimiento, alerta_legal
                FROM clausulas_documentales WHERE archivo_id = ? ORDER BY id ASC
                """,
                (archivo_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def obtener_columnas_por_archivo(self, archivo_id: int) -> List[Dict[str, Any]]:
        with closing(self._dspm_conn()) as conn:
            rows = conn.execute(
                """
                SELECT nombre_tabla, nombre_columna, tipo_sql, es_clave_primaria, categoria_sensible,
                       es_dato_sensible, candado_deteccion, recomendacion_seguridad
                FROM inventario_activos_datos WHERE archivo_id = ? ORDER BY id ASC
                """,
                (archivo_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def eliminar_archivo_completo(self, archivo_id: int) -> Optional[str]:
        with closing(self._dspm_conn()) as conn:
            row = conn.execute("SELECT nombre_archivo FROM archivos_cargados WHERE id = ?", (archivo_id,)).fetchone()
            if not row:
                return None
            nombre = row["nombre_archivo"]
            conn.execute("DELETE FROM inventario_activos_datos WHERE archivo_id = ?", (archivo_id,))
            conn.execute("DELETE FROM clausulas_documentales WHERE archivo_id = ?", (archivo_id,))
            conn.execute("DELETE FROM archivos_cargados WHERE id = ?", (archivo_id,))
            conn.commit()
            return nombre
