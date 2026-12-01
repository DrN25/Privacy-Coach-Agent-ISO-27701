# Visión de Arquitectura y Patrones de Diseño

Sistema PIMS (Privacy Information Management System) para gestión de incidentes, brechas de privacidad e inspección DSPM conforme a ISO/IEC 27701:2025, ISO/IEC 29100:2024 y Ley N.° 29733 (ANPD Perú).

## Diagramas Interactivos (`archify`)

- **Arquitectura modular del backend:** [arquitectura_backend_pims.html](../diagrams/arquitectura_backend_pims.html) (fuente: [arquitectura_backend_pims.architecture.json](../diagrams/arquitectura_backend_pims.architecture.json))
- **Flujo multi-agente LangGraph (`AuditState`):** [flujo_multiagente_langgraph.html](../diagrams/flujo_multiagente_langgraph.html) (fuente: [flujo_multiagente_langgraph.workflow.json](../diagrams/flujo_multiagente_langgraph.workflow.json))
- **Conexión GraphRAG, SQLite 4 esquemas y agentes:** [base_conocimientos_agentes.html](../diagrams/base_conocimientos_agentes.html) (fuente: [base_conocimientos_agentes.architecture.json](../diagrams/base_conocimientos_agentes.architecture.json))
- **Plantillas `.docx` exactas, ubicación y módulos UI:** [documentacion_y_plantillas.html](../diagrams/documentacion_y_plantillas.html) (fuente: [documentacion_y_plantillas.architecture.json](../diagrams/documentacion_y_plantillas.architecture.json))
- **Arquitectura multi-esquema SQLite (`unsa_pims.db` + 3 ATTACH):** [esquema_base_datos.html](../diagrams/esquema_base_datos.html) (fuente: [esquema_base_datos.architecture.json](../diagrams/esquema_base_datos.architecture.json))

> [!NOTE]
> El contenido diagramado está redactado en español e incluye guías interactivas en el modal *Semantic Passport* al hacer clic sobre cualquier nodo; los controles fijos del visor HTML standalone (p. ej. tema claro/oscuro, *Present*, *Export* y `<html lang>`) permanecen en inglés por contrato del motor `archify`.

## Arquitectura por Capas (`src/backend/`)

El backend sigue una separación estricta por capas donde las dependencias fluyen hacia adentro sin ciclos ni consultas SQL en controladores HTTP:

| Capa | Paquete | Responsabilidad | Restricción arquitectónica |
|---|---|---|---|
| **Presentación HTTP** | `backend/api/` | App Factory (`main.py`), middlewares, schemas Pydantic v2 y 7 routers delgados | Sin SQL directo ni reglas de negocio; recibe dependencias via `Depends` |
| **Orquestación Multi-Agente** | `backend/agents/` | Grafo `StateGraph` (LangGraph) y subagente documental IA | Opera sobre `AuditState`; SQL aislado tras guardrail `sqlglot` RO |
| **Aplicación / Casos de Uso** | `backend/services/` | Auditoría determinista DSPM, ingesta OCR/DDL, borradores IA y exportación DOCX/MD | Consume repositorios e infraestructura por inyección/fachada |
| **Dominio Puro** | `backend/domain/` | Taxonomía cerrada LPDP (`CategoriaDatoLPDP`), modelos Pydantic y perfilador regex | Cero dependencias de I/O, red, SQLite o frameworks HTTP |
| **Núcleo Transversal** | `backend/core/` | Configuración (`Settings`), rutas físicas (`paths.py`), catálogo R-001..R-007 y seguridad HTTP | Sin estado mutable de negocio |
| **Infraestructura** | `backend/infrastructure/` | Persistencia SQLite multi-esquema (`ATTACH`), migrador PG->SQLite, DDL/semilla, 4 mixins, GraphRAG y clientes LLM/A2A | Única capa autorizada para abrir conexiones BD o llamar APIs externas |

## Patrones de Diseño Aplicados

- **App Factory + Lifespan (`create_app`):** [main.py](../../src/backend/api/main.py) construye e inicializa la app FastAPI validando credenciales obligatorias en `production` e invocando `init_db()` de forma idempotente.
- **Inyección de Dependencias (`Depends` / `Annotated`):** [dependencies.py](../../src/backend/api/dependencies.py) provee `RepoDep`, `ActorIdDep` (`X-Actor-Id`) y `CoachCallableDep` sin importaciones circulares hacia la app.
- **Repository Mixins por Contexto Limitado:** [repositories/](../../src/backend/infrastructure/repositories/__init__.py) divide la persistencia en 4 mixins (`IncidentRepositoryMixin`, `CorrectiveActionRepositoryMixin`, `OrganizationRepositoryMixin`, `InspectionRepositoryMixin`) compuestos en `AuditRepository` usando listas blancas de columnas en escrituras dinámicas y `contextlib.closing`.
- **Single Path Authority:** [paths.py](../../src/backend/core/paths.py) centraliza rutas del frontend SPA, datasets normativos, uploads, evidencias, plantillas `.docx` y BD activa (`DATABASE_PATH`).
- **DTO Separation:** [schemas/](../../src/backend/api/schemas/__init__.py) separa contratos Pydantic de entrada (`ChatRequest`, `IncidentCreate`, etc.) de los routers.
- **Bounded Reflection Loop:** [reflection.py](../../src/backend/agents/reflection.py) valida calidad pericial del dictamen LLM con límite duro de 2 iteraciones.

## Decisiones de Arquitectura (ADRs)

- [Índice ADR](adr/README.md)
- [ADR-0001: GraphRAG determinista local sobre JSON](adr/0001-graphrag-determinista-local.md)
- [ADR-0002: Persistencia SQLite multi-esquema local-first (`unsa_pims.db`)](adr/0002-sqlite-hibrido-local-first.md)
- [ADR-0003: Arquitectura modular en capas y App Factory FastAPI](adr/0003-arquitectura-modular-capas-fastapi.md)
- [ADR-0004: Text-to-SQL con validación AST en SQLGlot y conexión read-only](adr/0004-text-to-sql-ast-guardrail-sqlglot.md)
