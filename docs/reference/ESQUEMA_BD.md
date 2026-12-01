# Referencia de Esquema de Base de Datos y Semilla

<!-- HADS:Human+AI | Spec: SQLite multi-schema architecture (unsa_pims.db + 3 ATTACH schemas) -->

**[SPEC]** Persistencia SQLite multi-esquema (`ATTACH DATABASE`) inicializada de forma idempotente en [connection.py](../../src/backend/infrastructure/database/connection.py) con `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON` y `PRAGMA busy_timeout=5000`. Ruta principal resuelta mediante `get_active_db_path()` (`DATABASE_PATH` o `src/data/unsa_pims.db`) y archivos hermanos vía `get_schema_db_paths()`.

> [!TIP]
> Explora este esquema de forma visual e interactiva (con explicación al hacer clic en cada bloque) en [esquema_base_datos.html](../diagrams/esquema_base_datos.html) ([JSON fuente](../diagrams/esquema_base_datos.architecture.json)).

## 1. Arquitectura Multi-Esquema SQLite

| Alias `ATTACH` | Archivo físico por defecto | Origen / Propósito | Tablas | Versión |
|---|---|---|---|---|
| `main` | `src/data/unsa_pims.db` | Núcleo operativo PIMS + DSPM + `schema_migrations` (`schema.py`) | **20** | `v2` |
| `normativa` | `src/data/unsa_pims_normativa.db` | Datasets JSON normalizados (`STRICT` + índices **FTS5**) (`normativa_schema.py`) | **9** | `v1` |
| `unsa_info` | `src/data/unsa_pims_unsa_info.db` | Migración íntegra de `demo.*` desde `BD/gestitel_base_de_datos.sql` + `BD/equipos/*.sql` (`pg_migrator.py`) | **59** | `v1` |
| `plataforma` | `src/data/unsa_pims_plataforma.db` | Migración íntegra de `public.*` (clientes, dominios, licencias) (`pg_migrator.py`) | **16** | `v1` |

## 2. Tablas del Esquema Principal `main` (`unsa_pims.db`)

### 2.1 Inspector Documental / SQL (`init_dspm_tables`)

| Tabla | Propósito | Campos clave |
|---|---|---|
| `schema_migrations` | Control estricto (`STRICT`) de versiones aplicadas (`v1`, `v2`) | `version`, `name`, `applied_at` |
| `archivos_cargados` | Registro de documentos DDL, PDF, DOCX, MD y TXT procesados | `id`, `nombre_archivo`, `tipo_archivo`, `fecha_carga`, `tamano_bytes` |
| `inventario_activos_datos` | Columnas SQL perfiladas por `sqlglot` + Candado LPDP | `id`, `archivo_id`, `nombre_tabla`, `nombre_columna`, `categoria_sensible`, `es_dato_sensible` |
| `clausulas_documentales` | Cláusulas segmentadas y No Conformidades extraídas de PDF/DOCX | `id`, `archivo_id`, `documento`, `tipo_clausula`, `estado_cumplimiento`, `alerta_legal` |
| `hallazgos_dspm` | Brechas detectadas por reglas `R-001..R-007`, `AUD-NC` o `IA-*` | `id`, `codigo_regla`, `nivel_riesgo`, `control_iso27701`, `multa_estimada_uit`, `estado` |
| `interacciones_coach` | Historial de consultas y parches SQL por hallazgo (`FK -> hallazgos_dspm` reparada en `v2`) | `id`, `hallazgo_id`, `timestamp`, `rol`, `mensaje`, `parche_sql` |

### 2.2 Núcleo PIMS UNSA (`init_pims_tables`)

| Tabla | Propósito | Referencias / Índices |
|---|---|---|
| `auth_user` | Directorio institucional de usuarios y autoridades (sin credenciales activas) | PK `id`, `username` |
| `core_userprofile` | Área, cargo y bandera administrativa por usuario | `user_id -> auth_user(id)` |
| `core_process` | Procesos institucionales UNSA vinculados a activos | PK `id`, `owner` |
| `core_asset` | Registro de activos de información crítica (`SYS-*`, `CLOUD-*`, `ARCH-*`) | PK `id`, `code`, `classification` |
| `core_incident` | Expedientes de incidentes y brechas de seguridad (`status` `I`/`E`/`C`, `severity`) | Índices `status`, `detection_date`, `(status, severity)` |
| `core_incidentaction` | Acciones de contención (`C`), remediación (`R`) y mitigación (`M`) | `incident_id -> core_incident(id)` |
| `core_incidenthistory` | Bitácora cronológica inmutable de eventos sobre expedientes | `incident_id -> core_incident(id)` |
| `core_incidentattachment` | Metadatos y rutas relativas de evidencias adjuntas A.3.14 | `incident_id -> core_incident(id)` |
| `core_incidentrecipient` | Lista de distribución para alertas de incidentes | PK `id`, `email`, `is_active` |
| `core_securitylog` | Traza de auditoría operativa (`username`, `action`, `module`, `object_id`) | PK `id` |
| `core_auditfinding` | Hallazgos vinculados a procesos/controles PIMS | PK `id`, `process_id` |
| `a6_system_config` | Fila única (`id = 1`) con RUC, rector, DPO, CISO y valor UIT (`5150.0`) | `CHECK (id = 1)` |
| `a6_incident_ext` | Extensión de privacidad 1:1 (PII, control ISO, ANPD, UIT, `source_finding_id`) | PK `incident_id -> core_incident(id)`, índice `iso27701_control_id` |
| `a6_corrective_action` | Registro de Medidas Correctivas Cláusula 10.2 / Formulario D34 | `incident_id UNIQUE`, `mc_code UNIQUE`, índice `status` |

### 2.3 Semilla Institucional UNSA ([seed.py](../../src/backend/infrastructure/database/seed.py))

Puebla idempotente cuando `core_incident` está vacía: **18 usuarios** institucionales, **15 activos** UNSA (`SYS-SISUNSA`, `SYS-HOSPITAL`, `SYS-SISADMIS`, `SYS-VRI-CLINICOS`, `SYS-POSGRADO`, `SYS-RRHH-BIO`, `SYS-CCTV-CAMPUS`, `APP-OCRI-CONVENIOS`, etc.), **36 expedientes (2023–2026)** con **40 acciones** A.3.12 y **24 Medidas Correctivas D34**.

## 3. Esquemas Adjuntos (`normativa`, `unsa_info`, `plataforma`)

- **`normativa` ([normativa_schema.py](../../src/backend/infrastructure/database/normativa_schema.py)):** almacena en tablas `STRICT` los datasets `iso27701_controls` (**78**), `iso29100_principles` (**11**), `control_principle_edges`, `ley29733_articles` (**133**), `anpd_sanctions` (**588**), `dspm_rules_catalog` (**7**), `schema_metadata` y las tablas virtuales **FTS5** `iso27701_controls_fts` y `anpd_sanctions_fts` (`unicode61 remove_diacritics 2`).
- **`unsa_info` ([pg_migrator.py](../../src/backend/infrastructure/database/pg_migrator.py)):** contiene las **58 tablas** del esquema PostgreSQL `demo.*` migradas desde `BD/gestitel_base_de_datos.sql` (`1,340` filas `COPY` entre `demo` y `public`), enriquecidas con `55` sentencias de los scripts institucionales (`BD/00_cimientos_unsa.sql` y `BD/equipos/01..08_*.sql` para RAT, DPIA, Riesgos, Gap Anexo A, ARCO/DSAR, Auditorías, Documentos y Capacitación), más `migration_metadata`.
- **`plataforma`:** contiene las **15 tablas** de `public.*` (`customer_client`, `customer_domain`, `customer_license`, `customer_platformaisettings`, `auth_*`, `django_*`) más `migration_metadata`.

## 4. Superficie de Solo Lectura del SQL Agent

`SCHEMA_ALLOWLISTS` en [sql_agent.py](../../src/backend/agents/sql_agent.py) autoriza consultas `SELECT`/`UNION` sobre:
- `main` (`ALLOWED_TABLES`, 19 tablas operativas),
- `normativa` (`NORMATIVA_TABLES`, 9 tablas incluyendo FTS5),
- `unsa_info` (`UNSA_INFO_TABLES`, 59 tablas),
- `plataforma` (`PLATAFORMA_TABLES`, 16 tablas).

Las referencias heredadas `demo.*` / `public.*` se traducen automáticamente al esquema SQLite correspondiente, se bloquea cualquier acceso a `auth_user.password` o `SELECT *` sobre `auth_user` en todos los esquemas, y `execute_readonly_sql()` adjunta las bases en modo URI `?mode=ro` con `PRAGMA query_only = ON;`.
