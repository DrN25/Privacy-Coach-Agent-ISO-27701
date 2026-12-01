# Documentación Técnica — Sistema PIMS & DSPM UNSA

Documentación estructurada siguiendo el estándar Diátaxis: explicación arquitectónica, decisiones de diseño, guías operativas y referencia técnica HADS.

## Mapa de Contenidos

| Categoría | Documento | Propósito |
|---|---|---|
| **Arquitectura y Motores** | [Visión de Arquitectura y Patrones](architecture/VISION_ARQUITECTURA.md) | Capas `src/backend/`, reglas de dependencia y patrones (`App Factory`, `Depends`, `Repository Mixins`) |
| **Arquitectura y Motores** | [GraphRAG, LangGraph y Text-to-SQL](architecture/MOTOR_RAG_LANGGRAPH_Y_SQL.md) | Grafo normativo local, grafo de 8 nodos `AuditState`, guardrail AST `sqlglot` e Inspector IA |
| **Diagramas Interactivos** | [Diagrama Modular del Backend](diagrams/arquitectura_backend_pims.html) | Diagrama interactivo `archify` de componentes, fronteras y dependencias con guía por nodo ([JSON fuente](diagrams/arquitectura_backend_pims.architecture.json)) |
| **Diagramas Interactivos** | [Diagrama Flujo Multi-Agente LangGraph](diagrams/flujo_multiagente_langgraph.html) | Workflow v2 `archify` de los 8 agentes, bucle de reflexión y descripción al hacer clic ([JSON fuente](diagrams/flujo_multiagente_langgraph.workflow.json)) |
| **Diagramas Interactivos** | [Base de Conocimientos y SQLite Multi-Esquema](diagrams/base_conocimientos_agentes.html) | Conexión de los agentes con GraphRAG (ISO 27701/29100, Ley 29733, ANPD) y los 4 esquemas SQLite RO ([JSON fuente](diagrams/base_conocimientos_agentes.architecture.json)) |
| **Diagramas Interactivos** | [Plantillas Word Exactas y Módulos](diagrams/documentacion_y_plantillas.html) | Mapa directo de los 5 `.docx` exactos (B.3.12, D34, D35, Procedimiento MC y Apéndice 2), su ubicación física y los módulos UI donde intervienen ([JSON fuente](diagrams/documentacion_y_plantillas.architecture.json)) |
| **Diagramas Interactivos** | [Arquitectura Multi-Esquema SQLite](diagrams/esquema_base_datos.html) | Explicación interactiva de los 4 esquemas (`main`, `normativa`, `unsa_info`, `plataforma`), migrador PG→SQLite, FTS5, respaldos y SQLGlot RO ([JSON fuente](diagrams/esquema_base_datos.architecture.json)) |
| **Decisiones (ADRs)** | [Índice de ADRs](architecture/adr/README.md) | Justificación de GraphRAG local (0001), SQLite multi-esquema (0002), capas FastAPI (0003) y SQLGlot RO (0004) |
| **Referencia (HADS)** | [Módulos del Backend](reference/MODULOS_BACKEND.md) | Inventario canónico archivo por archivo de `src/backend/` y `src/mcp_server.py` |
| **Referencia (HADS)** | [Endpoints API HTTP](reference/API_ENDPOINTS.md) | Especificación de los endpoints REST `/api/*` por router |
| **Referencia (HADS)** | [Esquema de Base de Datos](reference/ESQUEMA_BD.md) | Arquitectura multi-esquema SQLite (`unsa_pims.db`, `normativa`, `unsa_info`, `plataforma`) y migración PG |
| **Guía Operativa** | [Operación, Pruebas y Despliegue](guides/OPERACION_Y_DESPLIEGUE.md) | Variables `.env`, ejecución local, Docker/VPS, MCP y checks CI |
| **Interfaz y UI** | [Guía de Skills y Diseño UI](GUIA_SKILLS_Y_DISENO_UI.md) | Lineamientos visuales, tokens y prevención de AI slop aplicados al frontend |
| **Activos Visuales** | [Galería UI (`docs/img/`)](img/main_screen.png) | Capturas de pantalla históricas y recursos visuales del repositorio ([brechas](img/brechas_section.png), [chat](img/agent_chat_section.png), [arquitectura PNG](img/diagrama_arquitectura_sistema.png), [flujo PNG](img/diagrama_flujo_agentes_langgraph.png)) |
