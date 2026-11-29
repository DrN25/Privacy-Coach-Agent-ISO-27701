# ADR-0004: Text-to-SQL acotado con guardrail AST SQLGlot y conexión solo lectura

- **Estado:** Aceptado
- **Fecha:** 2026-11-29

## Contexto

Los auditores consultan en lenguaje natural métricas vivas de la base (pendientes por año, críticos por responsable, requisitos de cierre) desde el panel del Coach. Permitir que un LLM ejecute SQL generado libremente contra la misma BD operativa introduce riesgo de inyección DDL/DML o exposición de credenciales (`auth_user.password`).

## Decisión

Encapsular la ejecución SQL en [sql_agent.py](../../../src/backend/agents/sql_agent.py) mediante `validate_and_transpile_sql()` con `sqlglot`:
- Se exige exactamente un `Select`/`Union` libre de expresiones prohibidas (`Insert`, `Update`, `Delete`, `Drop`, `Alter`, `Create`, `Pragma`, etc.).
- Se autorizan tablas por esquema en `SCHEMA_ALLOWLISTS` (`main`, `normativa`, `unsa_info`, `plataforma`) o CTEs locales, traduciendo prefijos heredados `demo.*` / `public.*`, bloqueando `password` y `SELECT *` sobre `auth_user` en cualquier esquema, e imponiendo `LIMIT 100`.
- La ejecución física en `execute_readonly_sql()` abre `unsa_pims.db` con URI `?mode=ro`, `PRAGMA query_only = ON;` y adjunta `normativa`, `unsa_info` y `plataforma` también en modo `?mode=ro`.

## Consecuencias

- **Positivas:** mitigación estructural frente a mutaciones accidentales o inyección de múltiples sentencias; auto-corrección controlada en hasta 3 intentos ante errores de dialecto.
- **Negativas:** consultas complejas que requieran subconsultas no cubiertas por `SCHEMA_GROUNDING` o más de 100 filas quedan truncadas por diseño.

## Alternativas rechazadas

- **Validación mediante expresiones regulares únicamente:** rechazado por fragilidad ante comentarios SQL, múltiples sentencias o alias anidados.
- **Ejecución de solo herramientas estáticas predefinidas:** rechazado porque restringía preguntas cruzadas ad-hoc entre incidentes, acciones A.3.12 y medidas correctivas D34.
