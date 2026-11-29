# Guía de Operación, Pruebas y Despliegue

Guía práctica orientada a ejecutar, validar y desplegar el sistema en desarrollo y producción.

## 1. Ejecución Local

1. Configura las variables de entorno en `.env` (usa `.env.example` como plantilla):
   - `OPENROUTER_API_KEY`: clave para `LunaLLMClient` (`openrouter_model` por defecto: `openai/gpt-6-luna`).
   - `DATABASE_PATH`: ruta a la base SQLite principal (si se omite, usa `src/data/unsa_pims.db`, adjuntando automáticamente `unsa_pims_normativa.db`, `unsa_pims_unsa_info.db` y `unsa_pims_plataforma.db`).
   - `UNSA_A2A_URL` / `UNSA_A2A_ENABLED`: URL JSON-RPC del agente externo `unsa-mind` (opcional; degrada de forma segura si no responde).
2. Arranca el servidor de desarrollo desde la raíz del proyecto:
   ```bash
   python run.py
   ```
   O directamente con Uvicorn:
   ```bash
   uvicorn backend.api.main:app --app-dir src --host 127.0.0.1 --port 8000 --reload
   ```
3. Accede a `http://127.0.0.1:8000` para la aplicación web y `/docs` para Swagger/OpenAPI.

## 2. Despliegue en Contenedor / VPS

El [Dockerfile](../../Dockerfile) expone el puerto `8000` bajo un usuario sin privilegios (`app`), ejecuta healthcheck sobre `/api/status` y arranca:

```bash
uvicorn backend.api.main:app --app-dir src --host 0.0.0.0 --port ${PORT}
```

- **Persistencia en volumen:** `ENVIRONMENT=production` con `DATABASE_PATH=/var/data/unsa_pims.db`. Si el volumen montado está vacío, `connection.py` copia automáticamente los cuatro archivos semilla desde `src/data/` (`unsa_pims*.db`) antes de ejecutar migraciones idempotentes (`schema.py`, `normativa_schema.py` y `pg_migrator.py`).
- **Seguridad obligatoria en producción:** `APP_USERNAME` y `APP_PASSWORD` deben estar definidos en el entorno; de lo contrario `lifespan` aborta el arranque para impedir exposición sin autenticación HTTP Basic.

## 3. Servidor MCP (Model Context Protocol)

El archivo [src/mcp_server.py](../../src/mcp_server.py) expone **10 herramientas** (`dspm_get_status`, `dspm_audit_repository`, `dspm_classify_column`, `graphrag_query_normative`, `anpd_search_sanctions`, `coach_consult`, `dspm_apply_remediation`, `dspm_reset_repository`, `dspm_load_demo_case`, `dspm_ingest_file`) y **3 recursos** (`privacy://graph/summary`, `privacy://dspm/rules-catalog`, `privacy://anpd/statistics`) sobre transporte `stdio`.

## 4. Verificación y Controles de Calidad (CI)

Suite verificada de forma local y en [ci.yml](../../.github/workflows/ci.yml):

```bash
python -m compileall -q src knowledge_base tests
python -m ruff check src knowledge_base tests
python -m bandit -q -r src -x tests
python -m pytest
```
