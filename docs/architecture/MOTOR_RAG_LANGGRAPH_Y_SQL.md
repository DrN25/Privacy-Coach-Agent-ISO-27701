# Motores de Conocimiento, LangGraph, Text-to-SQL e IA Documental

Documentación técnica del núcleo inteligente del sistema tal como está implementado en `src/backend/`.

> [!TIP]
> Explora los diagramas interactivos asociados (haz clic en cualquier nodo para abrir su descripción detallada en español): [flujo_multiagente_langgraph.html](../diagrams/flujo_multiagente_langgraph.html) · [base_conocimientos_agentes.html](../diagrams/base_conocimientos_agentes.html) · [documentacion_y_plantillas.html](../diagrams/documentacion_y_plantillas.html)

---

## 1. Motor Normativo GraphRAG Local (`PIMSGraphEngine`)

Implementado en [graph_engine.py](../../src/backend/infrastructure/knowledge/graph_engine.py) y expuesto vía [bridge.py](../../src/backend/infrastructure/knowledge/bridge.py) sin necesidad de base vectorial ni llamadas externas de embeddings:

- **Datasets cargados en memoria (`knowledge_base/datasets/`):**
  - `iso27701_2025_graph.json`: **78 controles** ISO/IEC 27701:2025 mapeados a roles (`Controller`, `Processor`, `Shared`), guía del Anexo B y puente legal peruano (`peru_legal_bridge`: Ley 29733, D.S. 003-2013-JUS, Directiva de Seguridad).
  - `iso29100_2024_principles.json`: **11 principios** de privacidad ISO/IEC 29100:2024 vinculados por lista de adyacencia `adj[control_id] -> [principle_ids]`.
  - `anpd_sanciones_dataset.json`: **588 resoluciones sancionadoras** de la ANPD Perú.
  - `ley_29733_articulos.json`: texto oficial de artículos de la Ley N.° 29733 servido bajo `/api/legal-reference/articulo/{ref_id}`.
- **Dos mecanismos de resolución determinista:**
  1. **Router O(1) (`DSPM_RULE_ROUTER`):** asigna identificadores canónicos (p. ej. `RULE_UNENCRYPTED_SENSITIVE_STORAGE -> ["A.3.26"]`) y el catálogo `CATALOGO_REGLAS` (`R-001`..`R-007` en [rules_catalog.py](../../src/backend/core/rules_catalog.py)) entrega control, multa base UIT/PEN (`VALOR_UIT_PEN = 5150.0`) y precedente base.
  2. **Scoring determinista de precedentes (`find_sanctions_for_control`):** puntúa las 588 resoluciones ANPD por coincidencias en infracciones/medidas (`+10` por palabra clave), entidad (`+3`) y sector preferente (`+2`), construyendo el subgrafo `extraer_subgrafo_control(control_id)` con latencia de milisegundos.

---

## 2. Orquestación Multi-Agente con LangGraph (`AuditState`)

El grafo compilado `grafo_multiagente_principal` ([graph.py](../../src/backend/agents/graph.py)) ejecuta **8 nodos** conectados sobre el estado tipado `AuditState` ([state.py](../../src/backend/agents/state.py)):

1. **`supervisor`** ([supervisor.py](../../src/backend/agents/supervisor.py)): clasifica el último mensaje en una de 6 intenciones (`remediacion`, `hibrido`, `sql_query`, `normativo`, `contexto`, `dictamen`).
2. **`sql_agent`** ([sql_agent.py](../../src/backend/agents/sql_agent.py)): se activa si `intencion` es `sql_query` o `hibrido`, o si hay `selected_incident_id` con términos operativos (`pendiente`, `falta`, `acción`, `responsable`, `medida`, `cierre`, etc.).
3. **`context_agent`** ([context_agent.py](../../src/backend/agents/context_agent.py)): extrae inventario real desde SQLite (`archivos_cargados`, `inventario_activos_datos`, `clausulas_documentales`).
4. **`profiler_agent`** ([profiler_agent.py](../../src/backend/agents/profiler_agent.py)): aplica `perfilar_columna()` sobre columnas afectadas (formato `tabla.columna`).
5. **`dspm_agent`** ([dspm_agent.py](../../src/backend/agents/dspm_agent.py)): correlaciona por código de regla explícito, regex (`R-001..R-007` o `A.x.x`), expediente activo (`incident_code`) o mayor severidad en hallazgos.
6. **`normative_agent`** ([normative_agent.py](../../src/backend/agents/normative_agent.py)): consulta `PIMSGraphEngine.get_subgraph()` + precedentes ANPD e invoca de forma opcional al agente externo `unsa-mind` vía protocolo A2A JSON-RPC 2.0 (`unsa_a2a_client.py`), ensamblando el `expediente_texto`.
7. **`coach_agent`** ([coach_agent.py](../../src/backend/agents/coach_agent.py)): carga dinámicamente el prompt pericial desde `.agents/skills/agente-incidentes-brechas/SKILL.md` junto a `ADAPTIVE_OUTPUT_RULES`, inyecta `ui_context`, expediente activo y filas SQL reales, e infiere vía `LunaLLMClient` (OpenRouter).
8. **`reflection`** ([reflection.py](../../src/backend/agents/reflection.py)): evalúa sustancia mínima (`>= 25` chars en `sql_query`, `>= 100` en dictamen general) y presencia de `BEGIN; ... COMMIT;` en remediaciones técnicas con `ALTER TABLE`. Si rechaza y `iteracion < 2`, `ruta_condicional_reflexion` cicla hacia `coach_agent`; al aprobar o alcanzar `iteracion >= 2`, finaliza en `__end__`.

Cada nodo registra un paso en `trazabilidad`, devuelto al cliente web para inspección transparente en el panel del chat.

---

## 3. Text-to-SQL en Tiempo Real con Guardrail AST (`sqlglot`)

Cuando el usuario realiza preguntas cuantitativas o de estado sobre el PIMS (`POST /api/chat`), `nodo_sql_agent` sigue un protocolo estricto de defensa en profundidad:

1. **Prompt grounded (`SCHEMA_GROUNDING`):** expone las 12 tablas principales con sus enumeraciones de negocio (`status IN ('I','E','C')`, `severity`, `incident_type`) junto con los esquemas adjuntos de solo lectura (`normativa.*`, `unsa_info.*`, `plataforma.*`) y solicita respuesta JSON `{"sql": "SELECT ..."}`.
2. **Validación sintáctica y AST (`validate_and_transpile_sql`):**
   - Parsea como `postgres` o `sqlite` y exige **exactamente una sentencia** `exp.Select` o `exp.Union`.
   - Rechaza nodos AST prohibidos (`FORBIDDEN_EXPR_TYPES`: `Insert`, `Update`, `Delete`, `Drop`, `Alter`, `Create`, `Command`, `Pragma`, `Attach`, `Transaction`, `Commit`, `Rollback`, `Into`).
   - Verifica que toda tabla referenciada pertenezca a `SCHEMA_ALLOWLISTS` (`main`, `normativa`, `unsa_info`, `plataforma`) o a un CTE propio, mapeando prefijos heredados `demo.*` / `public.*` al esquema SQLite correspondiente.
   - Bloquea columnas `password` y cualquier `SELECT *` cuando participa `auth_user`.
   - Fuerza un límite superior `LIMIT 100`.
3. **Bucle de auto-reparación (hasta 3 intentos):** si el parseo AST o la ejecución SQLite fallan, devuelve el error al LLM en un turno interno para corregir la consulta antes de degradar limpiamente a `warn`.
4. **Conexión física de solo lectura (`execute_readonly_sql`):** abre SQLite usando URI `?mode=ro` y ejecuta `PRAGMA query_only = ON;`.
5. **Regla anti-alucinación en `coach_agent`:** obliga al modelo final a responder exclusivamente con los conteos, códigos, fechas y responsables presentes en las filas SQL reales recuperadas.

---

## 4. Ingesta Documental, Perfilado LPDP e Inspector IA

- **Perfilado de columnas DDL (`lpdp_profiler.py`):** utiliza `sqlglot` (`exp.Create` / `exp.ColumnDef`) en [document_processor.py](../../src/backend/services/document_processor.py) y clasifica columnas mediante **Candado 1** (taxonomía cerrada `CategoriaDatoLPDP` + regex canónicas `PATRONES_CANONICOS`).
- **OCR y extracción multi-formato:** PyMuPDF (`fitz`) extrae texto nativo de PDFs y, cuando una página tiene menos de 40 caracteres útiles, renderiza a 2.0× e invoca **RapidOCR** bajo carga perezosa (`_get_rapidocr_engine`). Los `.docx` se procesan mediante [docx_importer.py](../../src/backend/services/docx_importer.py) para extraer formularios D34, fichas de incidentes y tablas de No Conformidades (Apéndice 2).
- **Motor DSPM determinista (`AuditService`):** evalúa en memoria sobre los repositorios las reglas `R-001`..`R-007` y `AUD-NC` sin escribir SQL en la capa de servicios.
- **Subagente IA Documental (`doc_inspector_agent.py`):** invocado bajo demanda vía `POST /api/inspector/ai-analyze`; analiza hasta 80 columnas y 60 cláusulas contra el catálogo completo de 78 controles ISO 27701 y **descarta cualquier código inventado** que no supere `_normalize_control_id()`.
