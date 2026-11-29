# ADR-0003: Arquitectura modular en capas, App Factory y mixins de repositorio

- **Estado:** Aceptado
- **Fecha:** 2026-11-29

## Contexto

El crecimiento iterativo del prototipo dejó 9 módulos legacy duplicados en la raíz de `src/backend/`, un `repository.py` monolítico de 1,518 líneas, un router `incidents.py` de 955 líneas con lógica IA y formato Word mezclados, SQL disperso en servicios y routers, y una importación circular desde `coach.py` hacia `backend.app`.

## Decisión

1. Separar el código en 6 capas (`core/`, `domain/`, `infrastructure/`, `services/`, `agents/`, `api/`), eliminando shims residuales y `src/run.py`.
2. Centralizar rutas de proyecto y seguridad HTTP Basic Auth en [paths.py](../../../src/backend/core/paths.py) y [security.py](../../../src/backend/core/security.py).
3. Dividir la persistencia en 4 mixins de dominio compuestos en `AuditRepository`, extraer exportación Word a `services/docx_export/` y orquestación de borradores a `services/incident_service.py`.
4. Introducir `create_app()` en [main.py](../../../src/backend/api/main.py), schemas DTO dedicados en `api/schemas/`, inyección `Depends` en [dependencies.py](../../../src/backend/api/dependencies.py) y 7 routers cohesivos sin SQL directo.

## Consecuencias

- **Positivas:** eliminación total de ciclos de importación y duplicación DDL; archivos acotados y legibles; pruebas y despliegue apuntando al único entrypoint `backend.api.main:app`.
- **Negativas:** los tests y scripts externos deben importar módulos por su ubicación definitiva (sin atajos legacy en `backend.*`).

## Alternativas rechazadas

- **Mantener módulos puente/shims temporales en `src/backend/`:** rechazado porque perpetúa acoplamientos y confunde el punto de entrada único del sistema.
