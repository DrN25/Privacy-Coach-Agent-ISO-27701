# Sistema PIMS & Auditoría de Privacidad Multi-Agente (UNSA)

Plataforma de gestión de incidentes y brechas de seguridad de datos personales (ISO/IEC 27701:2025, ISO/IEC 29100:2024 y Ley N.° 29733 — ANPD Perú), equipada con inspección determinista de esquemas SQL/documentos, orquestación multi-agente con **LangGraph**, **GraphRAG** normativo local y **Text-to-SQL** con validación AST.

## Inicio Rápido

```bash
pip install -r requirements.txt
cp .env.example .env   # Configura OPENROUTER_API_KEY
python run.py          # Inicia FastAPI + SPA React 18 en http://127.0.0.1:8000
```

Para verificación completa de calidad y pruebas:

```bash
python -m compileall -q src knowledge_base tests
python -m ruff check src knowledge_base tests
python -m bandit -q -r src -x tests
python -m pytest
```

## Estructura Principal del Repositorio

```text
├── src/
│   ├── backend/
│   │   ├── api/            # App Factory FastAPI, Depends DI, schemas Pydantic y 7 routers
│   │   ├── agents/         # StateGraph LangGraph (8 nodos), SQLGlot Agent y Doc Inspector IA
│   │   ├── services/       # Servicios DSPM, ingesta OCR/AST, borradores IA y export Word (.docx)
│   │   ├── domain/         # Enums cerrados LPDP, modelos de dominio y perfilador Candado 1
│   │   ├── infrastructure/ # BD SQLite multi-esquema (unsa_pims.db + 3 ATTACH), repositorios, GraphRAG y clientes LLM/A2A
│   │   ├── core/           # Configuración, rutas físicas, catálogo R-001..R-007 y seguridad HTTP
│   │   └── templates/      # Plantillas .docx oficiales UNSA (D34, D35, Procedimiento MC, Auditoría)
│   ├── frontend/           # SPA React 18 estática servida por FastAPI
│   └── mcp_server.py       # Servidor MCP (10 herramientas y 3 recursos sobre stdio)
├── knowledge_base/         # Datasets JSON (78 controles ISO 27701, 11 ISO 29100, 588 casos ANPD, Ley 29733)
├── docs/                   # Documentación técnica, ADRs, referencia HADS y diagramas interactivos Archify
├── media/                  # Corpus documental oficial UNSA, demos e imágenes de evidencia
├── BD/                     # Scripts SQL maestros del esquema institucional UNSA
├── tests/                  # Suite automatizada pytest (API, agentes, SQLGlot, DOCX y migración)
├── Dockerfile              # Imagen productiva (uvicorn backend.api.main:app --app-dir src)
└── run.py                  # Lanzador local de desarrollo
```

## Documentación Técnica

Consulta el [Índice Principal de Documentación](docs/README.md) para acceder a:

- **[Visión de Arquitectura y Patrones](docs/architecture/VISION_ARQUITECTURA.md)** y diagrama interactivo [arquitectura_backend_pims.html](docs/diagrams/arquitectura_backend_pims.html)
- **[Motores RAG, LangGraph, Text-to-SQL e IA Documental](docs/architecture/MOTOR_RAG_LANGGRAPH_Y_SQL.md)** · [flujo_multiagente_langgraph.html](docs/diagrams/flujo_multiagente_langgraph.html) · [base_conocimientos_agentes.html](docs/diagrams/base_conocimientos_agentes.html) · [documentacion_y_plantillas.html](docs/diagrams/documentacion_y_plantillas.html) · [esquema_base_datos.html](docs/diagrams/esquema_base_datos.html)
- **[Registros de Decisiones de Arquitectura (ADR)](docs/architecture/adr/README.md)**
- **Referencia HADS:** [Módulos del Backend](docs/reference/MODULOS_BACKEND.md) · [Endpoints API](docs/reference/API_ENDPOINTS.md) · [Esquema BD](docs/reference/ESQUEMA_BD.md)
- **[Guía de Operación, Pruebas y Despliegue](docs/guides/OPERACION_Y_DESPLIEGUE.md)** · **[Corpus Base](knowledge_base/README.md)**
