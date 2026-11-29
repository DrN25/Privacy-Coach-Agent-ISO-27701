# Referencia de Endpoints HTTP (FastAPI)

<!-- HADS:Human+AI | Spec: FastAPI router contracts -->

**[SPEC]** Prefijo común `/api`. Cuando `ENVIRONMENT=production`, todos los endpoints excepto `GET /api/status` exigen autenticación HTTP Basic (`APP_USERNAME` / `APP_PASSWORD`). Las acciones mutantes aceptan cabecera opcional `X-Actor-Id`.

## 1. Auditoría e Inspector DSPM (`routers/audit.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/status` | Estado del servicio, modelo LLM, tamaño GraphRAG y métricas de BD |
| `GET` | `/api/database-view` | Vista consolidada (archivos, inventario, cláusulas, hallazgos y resumen UIT/PEN) |
| `POST` | `/api/reset` | Limpia tablas del Inspector (`archivos_cargados`, `inventario`, `clausulas`, `hallazgos`, `interacciones`) |
| `POST` | `/api/reanalyze` | Ejecuta `AuditService.ejecutar_auditoria_completa()` sobre corpus indexado |
| `POST` | `/api/inspector/ai-analyze` | Ejecuta subagente IA `doc_inspector_agent` (opcional `archivo_id` query) |
| `POST` | `/api/load-mockups` | Ingesta en lote de documentos/SQL en directorio de corpus y reanálisis |
| `POST` | `/api/load-single-mockup/{filename}` | Ingesta individual de documento institucional por nombre de archivo |

## 2. Gestión Documental y Visor (`routers/files.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/mockups` | Catálogo de documentos UNSA disponibles en disco con estado `cargado_en_db` |
| `GET` | `/api/documents/raw` | Sirve archivo físico inline mediante query `?filename=...` (con control anti-traversal) |
| `GET` | `/api/documents/{archivo_id}/preview` | Vista estructurada (metadatos, cláusulas, columnas); ingesta bajo demanda si solo existe en disco |
| `GET` | `/api/documents/{archivo_id}/raw` | Sirve archivo original por ID numérico o nombre para visor PDF/texto |
| `POST` | `/api/upload` | Sube y procesa `.sql`, `.pdf`, `.docx`, `.md` o `.txt` vía `DocumentProcessor` |
| `DELETE` | `/api/documents/{archivo_id}` | Elimina archivo y sus columnas/cláusulas asociadas |

## 3. Coach Multi-Agente y Dictámenes (`routers/coach.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/chat` | Ejecuta el grafo LangGraph (`ChatRequest`: `hallazgo_id`, `incident_id`, `ui_context`, `historial`, `mensaje_usuario`) |
| `POST` | `/api/remediate` | Marca `hallazgos_dspm.estado = 'REMEDIADO'` (`RemediacionRequest`) |
| `GET` | `/api/export-dictamen/{hallazgo_id}` | Descarga dictamen Markdown (`Dictamen_Pericial_*.md`) por ID o código `R-xxx` |

## 4. Normativa ISO y Precedentes ANPD (`routers/normative.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/controls/iso27701` | Lista los 78 controles ISO/IEC 27701:2025 filtrables (`table`, `q`) con conteo de incidentes |
| `GET` | `/api/subgraph/{control_id}` | Subgrafo GraphRAG (control, principios ISO 29100 y precedentes ANPD) |
| `GET` | `/api/legal-reference/{tipo}/{ref_id}` | Ficha normativa oficial para `control`, `articulo` (Ley 29733) o `sancion` (ANPD) |

## 5. Incidentes, Brechas y Evidencias (`routers/incidents.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/incidents` | Lista incidentes enriquecidos (filtros: `year`, `status`, `severity`, `classification`, `control_id`, `assigned_to`, `has_mc`, `q`) y KPIs |
| `POST` | `/api/incidents` | Registra nuevo incidente 3 pasos + borrador opcional MC 10.2 (`IncidentCreate`, HTTP 201) |
| `POST` | `/api/incidents/draft-from-finding/{hallazgo_id}` | Genera borrador autocompletado (DSPM + IA) previo al guardado |
| `POST` | `/api/incidents/import-docx` | Extrae borrador de incidente desde ficha `.docx` |
| `POST` | `/api/incidents/from-finding/{hallazgo_id}` | Promueve directamente un hallazgo DSPM a incidente persistente |
| `GET` | `/api/incidents/{incident_id}` | Expediente completo B.3.12 + A.3.12 + MC 10.2 + adjuntos + bitácora |
| `PATCH` | `/api/incidents/{incident_id}` | Actualiza evaluación de impacto, recuperación y notificaciones ANPD/titulares |
| `PATCH` | `/api/incidents/{incident_id}/assign` | Reasigna responsable (`IncidentAssign`) |
| `PATCH` | `/api/incidents/{incident_id}/status` | Transiciona estado (`I`, `E`, `C`) aplicando compuertas de cierre |
| `POST` | `/api/incidents/{incident_id}/close` | Atajo de transición formal a cerrado (`status='C'`) |
| `GET` | `/api/incidents/{incident_id}/actions` | Lista acciones operativas A.3.12 |
| `POST` | `/api/incidents/{incident_id}/actions` | Registra acción de contención/remediación/mitigación (`ActionCreate`, HTTP 201) |
| `DELETE` | `/api/incidents/{incident_id}/actions/{action_id}` | Elimina acción A.3.12 de la bitácora |
| `GET` | `/api/incidents/{incident_id}/history` | Historial cronológico de cambios del expediente |
| `GET` | `/api/incidents/{incident_id}/attachments` | Lista evidencias adjuntas A.3.14 |
| `POST` | `/api/incidents/{incident_id}/attachments` | Sube archivo de evidencia vinculado al incidente (HTTP 201) |
| `GET` | `/api/attachments/{att_id}/download` | Descarga segura de archivo de evidencia adjunto |
| `GET` | `/api/incidents/{incident_id}/export-docx` | Genera expediente oficial `.docx` (`Expediente_*.docx`) |
| `GET` | `/api/incidents/{incident_id}/export-dictamen` | Genera resumen de dictamen en texto plano |

## 6. Medidas Correctivas Cláusula 10.2 (`routers/corrective_actions.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/corrective-actions` | Lista medidas correctivas filtrables por `status` |
| `POST` | `/api/corrective-actions` | Crea medida correctiva independiente o vinculada (HTTP 201) |
| `POST` | `/api/corrective-actions/import-docx` | Parsea formulario Word D34 de 12 filas y cruza código de incidente |
| `PUT` | `/api/corrective-actions/{mc_id}` | Actualiza medida correctiva por ID |
| `GET` | `/api/corrective-actions/{mc_id}/export-docx` | Exporta Formulario D34 `.docx` por ID de MC |
| `GET` | `/api/incidents/{incident_id}/corrective-action` | Obtiene MC asociada a un incidente |
| `PUT` | `/api/incidents/{incident_id}/corrective-action` | Crea o actualiza MC desde expediente de incidente |
| `POST` | `/api/incidents/{incident_id}/corrective-action/ai-draft` | Sugiere borrador técnico de causa raíz y plan mediante LLM |
| `GET` | `/api/incidents/{incident_id}/corrective-action/export-docx` | Exporta Formulario D34 `.docx` del incidente |

## 7. Organización, Gobierno y Reportes (`routers/organization.py`)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/users` | Lista directorio institucional activo (18 usuarios semilla) |
| `GET` | `/api/config` | Obtiene configuración institucional (`a6_system_config`: DPO, CISO, UIT) |
| `PUT` | `/api/config` | Actualiza parámetros institucionales |
| `GET` | `/api/db/info` | Metadatos de BD activa y estado de checkpoint |
| `POST` | `/api/db/checkpoint` | Guarda snapshot instantáneo de la base SQLite |
| `POST` | `/api/db/restore-checkpoint` | Restaura el último checkpoint guardado |
| `POST` | `/api/db/reset-demo-seed` | Restaura semilla inicial (36 incidentes 2023–2026, 24 MC D34, 18 usuarios, 15 activos) |
| `GET` | `/api/security-logs` | Lista trazas de auditoría (`core_securitylog`) filtrables por `incident_id` |
| `GET` | `/api/recipients` | Lista lista de distribución de notificaciones |
| `POST` | `/api/recipients` | Añade destinatario de alertas (`RecipientCreate`, HTTP 201) |
| `PATCH` | `/api/recipients/{rec_id}` | Activa/edita destinatario existente |
| `GET` | `/api/unsa-assets` | Lista activos de información registrados (`core_asset`) |
| `GET` | `/api/reports/management-review-d35` | Resumen D35 Cláusula 9.3 en `json`, `markdown` o `docx` |
| `GET` | `/api/reports/corrective-procedure-docx` | Exporta Procedimiento de Medidas Correctivas PIMS con KPIs vivos |
| `GET` | `/api/reports/audit-nonconformities-docx` | Exporta Informe de Auditoría y No Conformidades (Apéndice 2) `.docx` |
| `GET` | `/api/templates/pims` | Lista catálogo de 5 plantillas `.docx` PIMS (`PIMS_TEMPLATES_CATALOG`) |
| `GET` | `/api/templates/pims/{template_id}/blank` | Descarga plantilla `.docx` institucional en blanco |
