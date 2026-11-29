# Referencia de Módulos del Backend

<!-- HADS:Human+AI | Spec: canonical module inventory of src/backend/ -->

**[SPEC]** Todos los módulos Python del servidor residen bajo `src/backend/` sin shims residuales en raíz. El servidor MCP reside en `src/mcp_server.py`.

## Inventario de Paquetes y Módulos

| Módulo | Rol técnico | Símbolos principales |
|---|---|---|
| `src/backend/core/config.py` | Configuración tipada Pydantic Settings | `Settings`, `settings` |
| `src/backend/core/paths.py` | Autoridad única de rutas físicas en disco | `PROJECT_ROOT`, `FRONTEND_DIR`, `KB_DATASETS_DIR`, `TEMPLATES_DIR`, `get_active_db_path`, `resolve_physical_document`, `resolve_docx_template` |
| `src/backend/core/rules_catalog.py` | Catálogo normativo `R-001..R-007` y UIT | `CATALOGO_REGLAS`, `VALOR_UIT_PEN`, `obtener_regla`, `resolver_regla_con_fallback` |
| `src/backend/core/security.py` | Autenticación HTTP Basic en entorno `production` | `verify_production_basic_auth` |
| `src/backend/domain/enums.py` | Enumeraciones puras sin dependencias externas | `CategoriaDatoLPDP`, `NivelRiesgo`, `EstadoHallazgo`, `TipoHallazgo`, `TipoArchivo` |
| `src/backend/domain/models.py` | Entidades Pydantic de dominio | `ArchivoCargado`, `ActivoColumna`, `ClausulaDocumento`, `HallazgoAudit`, `InteraccionCoach`, `DictamenPericial` |
| `src/backend/domain/lpdp_profiler.py` | Perfilador regex determinista LPDP (Candado 1) | `PerfiladoColumna`, `PATRONES_CANONICOS`, `perfilar_columna` |
| `src/backend/infrastructure/database/connection.py` | Pool/factoría SQLite multi-esquema (`ATTACH`, WAL, FK, copia semilla) | `DB_PATH`, `ATTACHED_SCHEMAS`, `attach_sqlite_schemas`, `get_db_connection`, `get_sqlite_connection`, `init_db` |
| `src/backend/infrastructure/database/schema.py` | DDL idempotente de 20 tablas (`main`), reparación FK y índices (`user_version=2`) | `MAIN_SCHEMA_VERSION`, `init_dspm_tables`, `init_pims_tables`, `init_core_and_dspm_tables`, `ensure_pims_migrations` |
| `src/backend/infrastructure/database/normativa_schema.py` | Constructor del esquema `normativa` (tablas `STRICT` + FTS5) | `NORMATIVA_SCHEMA_VERSION`, `init_normativa_schema_db` |
| `src/backend/infrastructure/database/pg_migrator.py` | Migrador determinista PostgreSQL (`BD/*.sql`) -> `unsa_info` + `plataforma` | `PG_SCHEMA_MIGRATION_VERSION`, `migrate_postgres_bd_to_sqlite` |
| `src/backend/infrastructure/database/seed.py` | Semilla institucional UNSA 2023–2026 | `seed_pims_data` |
| `src/backend/infrastructure/knowledge/graph_engine.py` | Motor GraphRAG en memoria (78 ISO, 11 princ., 588 ANPD) | `PIMSGraphEngine`, `DSPM_RULE_ROUTER` |
| `src/backend/infrastructure/knowledge/bridge.py` | Puente de extracción de subgrafos por control | `KnowledgeBridge`, `knowledge_bridge` |
| `src/backend/infrastructure/clients/llm_client.py` | Cliente HTTP OpenRouter con reintentos exponenciales | `LunaLLMClient`, `LLMResponse`, `default_luna_client`, `DEFAULT_MODEL` |
| `src/backend/infrastructure/clients/unsa_a2a_client.py` | Cliente JSON-RPC 2.0 A2A para `unsa-mind` | `UNSAA2AClient`, `unsa_a2a_client` |
| `src/backend/infrastructure/repositories/base.py` | Utilidades compartidas y allowlists de columnas | `BaseRepositoryMixin`, `MAPA_SEVERIDAD_HALLAZGO` |
| `src/backend/infrastructure/repositories/incident_repo.py` | CRUD, transición de estado, acciones A.3.12, adjuntos y KPIs | `IncidentRepositoryMixin` |
| `src/backend/infrastructure/repositories/corrective_action_repo.py` | CRUD Medidas Correctivas 10.2 (D34) vinculadas o independientes | `CorrectiveActionRepositoryMixin` |
| `src/backend/infrastructure/repositories/organization_repo.py` | Usuarios, activos, configuración, trazas y checkpoints BD | `OrganizationRepositoryMixin` |
| `src/backend/infrastructure/repositories/inspection_repo.py` | Archivos, columnas perfiladas, cláusulas, hallazgos y chat log | `InspectionRepositoryMixin` |
| `src/backend/infrastructure/repositories/__init__.py` | Composición múltiple en repositorio único | `AuditRepository`, `repository` |
| `src/backend/services/audit_service.py` | Evaluación determinista `R-001..R-007` + `AUD-NC` | `AuditService`, `audit_service`, `ejecutar_auditoria_dspm` |
| `src/backend/services/document_processor.py` | Pipeline SQL (`sqlglot`), PDF (PyMuPDF + RapidOCR), DOCX y TXT/MD | `DocumentProcessor`, `document_processor` |
| `src/backend/services/ingestion_service.py` | Ingesta compatibilidad para DDL y cláusulas textuales | `IngestionService`, `ingestion_service` |
| `src/backend/services/incident_service.py` | Dossier enriquecido, borradores IA de hallazgos/MC y dictamen texto | `list_enriched_incidents`, `get_incident_full_dossier`, `build_draft_from_finding`, `generate_corrective_action_ai_draft` |
| `src/backend/services/docx_importer.py` | Parsers `.docx` (D34 12 filas, ficha incidente IA, Apéndice 2 NC) | `parse_d34_docx`, `parse_incident_report_docx`, `extract_audit_nonconformities_from_docx` |
| `src/backend/services/export_service.py` | Consolidado DSPM y dictámenes de hallazgos en Markdown | `ExportService`, `export_service` |
| `src/backend/services/docx_export/` | Paquete generador `.docx` (`xml_helpers`, `incident_reports`, `corrective_docs`) | `PIMS_TEMPLATES_CATALOG`, `export_incident_dossier_docx`, `export_corrective_action_docx`, `export_management_review_d35_docx`, `export_blank_template_docx` |
| `src/backend/agents/state.py` | TypedDict compartido entre los 8 nodos LangGraph | `AuditState` |
| `src/backend/agents/graph.py` | Compilación e invocación de `StateGraph` | `compilar_grafo_auditoria`, `grafo_multiagente_principal`, `ejecutar_flujo_multiagente` |
| `src/backend/agents/supervisor.py` | Clasificador de intención de consulta | `nodo_supervisor` |
| `src/backend/agents/sql_agent.py` | Text-to-SQL con validación AST `sqlglot` y URI `?mode=ro` | `nodo_sql_agent`, `validate_and_transpile_sql`, `execute_readonly_sql` |
| `src/backend/agents/context_agent.py` | Recuperador de inventario SQL/documental activo | `nodo_context_agent` |
| `src/backend/agents/profiler_agent.py` | Perfilador de columnas afectadas en consulta | `nodo_profiler_agent` |
| `src/backend/agents/dspm_agent.py` | Correlador con catálogo `R-001..R-007` o incidente activo | `nodo_dspm_agent` |
| `src/backend/agents/normative_agent.py` | Extractor GraphRAG + cliente A2A UNSA | `nodo_normative_agent` |
| `src/backend/agents/coach_agent.py` | Síntesis pericial OpenRouter + carga dinámica `SKILL.md` | `nodo_coach_agent`, `dialogar_coach`, `obtener_system_prompt` |
| `src/backend/agents/reflection.py` | Crítico iterativo (máx. 2 ciclos) | `nodo_reflection`, `ruta_condicional_reflexion` |
| `src/backend/agents/doc_inspector_agent.py` | Subagente auditor IA sobre los 78 controles ISO 27701 | `analizar_documentos_con_ia` |
| `src/backend/api/main.py` | App Factory FastAPI, lifespan, CORS, middlewares y SPA | `create_app`, `app` |
| `src/backend/api/dependencies.py` | Inyección `Depends` para repositorio, actor y coach | `RepoDep`, `ActorIdDep`, `CoachCallableDep` |
| `src/backend/api/schemas/` | Contratos Pydantic v2 (`coach.py`, `incidents.py`) | `ChatRequest`, `RemediacionRequest`, `IncidentCreate`, `IncidentAssign`, `IncidentStatusChange`, `ActionCreate`, `RecipientCreate` |
| `src/backend/api/routers/` | 7 routers HTTP (`audit`, `files`, `coach`, `normative`, `incidents`, `corrective_actions`, `organization`) | `ALL_ROUTERS` |
| `src/mcp_server.py` | Servidor MCP sobre stdio (10 herramientas, 3 recursos) | `MCPServer`, `app` |
