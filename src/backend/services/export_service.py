"""
Servicio de Exportación de Dictámenes y Reportes Periciales.
Genera informes consolidados en Markdown conforme a ISO/IEC 27701 y Ley 29733.
"""

from datetime import datetime
from typing import Dict, Any, List

from ..infrastructure.repositories import repository


class ExportService:
    def __init__(self, repo=repository):
        self.repo = repo

    def generar_reporte_consolidado_markdown(self) -> str:
        data = self.repo.obtener_vista_completa_base_datos()
        hallazgos = data["hallazgos"]
        archivos = data["archivos"]

        total_uit = sum(h.get("multa_estimada_uit", 0.0) for h in hallazgos)
        total_pen = sum(h.get("multa_estimada_pen", 0.0) for h in hallazgos)

        lineas = [
            "# INFORME TÉCNICO PERICIAL DE AUDITORÍA DE PRIVACIDAD",
            "## Cumplimiento ISO/IEC 27701:2025, ISO 29100 y Ley Peruana N.° 29733",
            f"**Fecha de Emisión:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ",
            f"**Total de Hallazgos Críticos/Altos:** {len(hallazgos)}  ",
            f"**Riesgo Sancionador Consolidado:** {total_uit:.1f} UIT (S/ {total_pen:,.2f})  ",
            "\n---\n",
            "### 1. ALCANCE DE LOS ACTIVOS AUDITADOS",
            f"- Archivos analizados: {len(archivos)}",
            f"- Columnas en inventario: {len(data['inventario'])}",
            f"- Cláusulas contractuales: {len(data['clausulas'])}",
            "\n### 2. MATRIZ DE HALLAZGOS Y GRADUACIÓN DE SANCIONES\n",
            "| Código | Hallazgo | Elemento Afectado | Control ISO 27701 | Ley 29733 | Multa UIT | Multa Soles | Estado |",
            "|---|---|---|---|---|---|---|---|"
        ]

        for h in hallazgos:
            lineas.append(
                f"| **{h['codigo_regla']}** | {h['titulo']} | `{h['elemento_afectado']}` | {h['control_iso27701']} | {h['articulo_ley29733'][:25]} | {h['multa_estimada_uit']} UIT | S/ {h['multa_estimada_pen']:,.2f} | {h.get('estado', 'PENDIENTE')} |"
            )

        lineas.extend([
            "\n### 3. PRECEDENTES VINCULANTES DE LA ANPD CITADOS",
            "- Resoluciones Directorales analizadas desde la base de 588 expedientes del MINJUSDH.",
            "\n### 4. PLAN DE REMEDIACIÓN RECOMENDADO"
        ])

        if hallazgos:
            for idx, h in enumerate(hallazgos, 1):
                lineas.append(
                    f"{idx}. **[{h['codigo_regla']}] {h['titulo']}:** {h['descripcion']} (Control {h['control_iso27701']})"
                )
        else:
            lineas.append("- No se registraron no conformidades activas en el inventario auditado.")

        return "\n".join(lineas)

    def generar_dictamen_hallazgo_markdown(
        self, h_dict: Dict[str, Any], interacciones: List[Dict[str, Any]], engine: Any
    ) -> str:
        """Renderiza el dictamen pericial completo en Markdown de un hallazgo DSPM."""
        ctrl_id = h_dict.get("control_iso27701", "")
        ctrl = engine.get_control(ctrl_id) or {}
        sanciones = [
            s for s in engine.sanctions_dataset if ctrl_id in s.get("iso27701_controls", [])
        ]

        fecha_emision = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        monto_pen = h_dict.get("multa_estimada_pen", 0) or 0
        monto_formateado = f"{monto_pen:,.0f}" if isinstance(monto_pen, (int, float)) else str(monto_pen)

        md_lines = [
            "# DICTAMEN PERICIAL DE AUDITORÍA Y CUMPLIMIENTO DSPM",
            f"**Expediente de No Conformidad:** `{h_dict.get('codigo_regla', 'R-XXX')}`",
            f"**Título:** {h_dict.get('titulo', 'Sin título')}",
            f"**Fecha de Emisión:** `{fecha_emision}`",
            "**Estándares de Referencia:** ISO/IEC 27701:2025, ISO/IEC 29100:2024, Ley 29733 (ANPD Perú)",
            f"**Estado de Remediación:** `{h_dict.get('estado', 'PENDIENTE')}`",
            "",
            "---",
            "",
            "## 1. RESUMEN EJECUTIVO Y FICHA TÉCNICA DEL HALLAZGO",
            f"- **Activo / Elemento Afectado:** `{h_dict.get('elemento_afectado', 'N/A')}`",
            f"- **Nivel de Riesgo:** `{h_dict.get('nivel_riesgo', 'ALTO')}`",
            f"- **Origen Documental/Código:** `{h_dict.get('origen_archivo', 'N/A')}`",
            f"- **Control ISO/IEC 27701:2025:** `{ctrl_id}` - *{ctrl.get('title', 'Control de Privacidad')}*",
            f"- **Tipificación Ley 29733:** {h_dict.get('articulo_ley29733', 'N/A')}",
            f"- **Directiva de Seguridad:** {h_dict.get('directiva_seguridad', 'N/A')}",
            f"- **Exposición Sancionadora Estimada:** **{h_dict.get('multa_estimada_uit', 0)} UIT** (S/ {monto_formateado})",
            "",
            "### Descripción Pericial",
            f"> {h_dict.get('descripcion', 'Sin descripción')}",
            "",
            "---",
            "",
            "## 2. FUNDAMENTACIÓN NORMATIVA Y CONTROL ISO/IEC 27701:2025",
            f"- **Categoría:** {ctrl.get('category', 'Controles Operacionales de Privacidad')}",
            f"- **Rol Organizacional:** {ctrl.get('role', 'Shared (Controller & Processor)')}",
            f"- **Tabla Normativa:** {ctrl.get('table', 'A.1 / A.3')}",
            "",
            "### Principios ISO/IEC 29100 Vinculados:",
        ]

        for p in ctrl.get("iso29100_principles", []):
            md_lines.append(f"- **{p}**")

        peru_bridge = ctrl.get("peru_legal_bridge", {})
        if peru_bridge:
            md_lines.extend(
                [
                    "",
                    "### Puente Legal Perú (Ley 29733 & D.S. 003-2013-JUS):",
                    f"- **Ley 29733:** {peru_bridge.get('ley_29733', 'N/A')}",
                    f"- **Reglamento D.S. 003-2013-JUS:** {peru_bridge.get('ds_003_2013_jus', 'N/A')}",
                    f"- **Directiva de Seguridad:** {peru_bridge.get('directiva_seguridad', 'N/A')}",
                ]
            )

        md_lines.extend(["", "---", "", "## 3. PRECEDENTES SANCIONADORES ANPD Y ANÁLISIS DE CASOS HISTÓRICOS"])
        if sanciones:
            for idx, s in enumerate(sanciones[:3], 1):
                md_lines.extend(
                    [
                        f"### Caso {idx}: {s.get('entidad', 'Entidad')} ({s.get('resolucion', 'R.D.')})",
                        f"- **Sector:** {s.get('sector', 'General')}",
                        f"- **Sanción Impuesta:** **{s.get('multa_uit', 0)} UIT** ({s.get('monto_pen', 'S/ 0')})",
                        f"- **Infracción Tipificada:** {s.get('infraccion', 'N/A')}",
                        f"- **Criterio de Graduación:** {s.get('criterio_graduacion', 'N/A')}",
                        f"- **Medida Correctiva:** {s.get('medida_correctiva', 'N/A')}",
                        "",
                    ]
                )
        else:
            md_lines.append(f"- Precedente registrado: {h_dict.get('precedente_anpd', 'Resolución Directoral ANPD')}")
            md_lines.append("")

        md_lines.extend(["", "---", "", "## 4. HISTORIAL DE DELIBERACIÓN Y DICTÁMENES PERICIALES (AUDITOR IA)"])
        if interacciones:
            for it in interacciones:
                rol_label = "REQUERIMIENTO DEL AUDITOR" if it.get("rol") == "user" else "DICTAMEN PERICIAL"
                md_lines.append(f"### {rol_label} [{it.get('timestamp', '')}]")
                if it.get("pensamiento_reasoning"):
                    md_lines.append(f"> **Cadena de Razonamiento:**\n> {it.get('pensamiento_reasoning')}\n")
                md_lines.append(it.get("mensaje", ""))
                if it.get("parche_sql"):
                    md_lines.append(f"\n```sql\n{it.get('parche_sql')}\n```")
                md_lines.append("")
        else:
            md_lines.append("*Sin deliberaciones registradas en la consola pericial para este expediente.*")
            md_lines.append("")

        md_lines.extend(
            [
                "---",
                "",
                "## 5. RECOMENDACIONES DE REMEDIACIÓN DEFENSIVA",
                "1. **Implementación Técnica / Documental Inmediata:** Proceder según las pautas correctivas generadas por el auditor de cumplimiento.",
                "2. **Actualización del Registro de Actividades de Tratamiento (RAT):** Modificar el inventario de datos y flujos de información en cumplimiento de la Directiva de Seguridad.",
                "3. **Verificación de Eficacia:** Ejecutar re-análisis de DSPM para constatar el paso del estado a `REMEDIADO` y mitigar la exposición ante la ANPD.",
                "",
                "---",
                "*Dictamen pericial generado automáticamente por el Sistema Multi-Agente DSPM & Privacy Compliance (UNSA TIF).*",
                "",
            ]
        )
        return "\n".join(md_lines)


export_service = ExportService()
