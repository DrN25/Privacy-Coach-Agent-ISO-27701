# ADR-0002: Persistencia SQLite multi-esquema local-first (`unsa_pims.db`)

- **Estado:** Aceptado (actualizado de esquema único `empresa_conocimiento.db`)
- **Fecha:** 2026-11-29

## Contexto

El sistema nació con un único archivo (`empresa_conocimiento.db`) y contemplaba paralelamente conectarse a PostgreSQL en despliegue mediante `PG_ENABLED`. Al evaluar la portabilidad y operación en VPS o entorno local, depender de un servidor PostgreSQL externo añade fricción de instalación y mantenimiento, mientras que conservar todas las tablas en un único SQLite mezclaba operación PIMS/DSPM, datasets normativos RAG y tablas completas del esquema académico (`BD/gestitel_base_de_datos.sql` y scripts `BD/equipos/`).

## Decisión

Mantener **SQLite 3 puro** bajo una arquitectura **multi-esquema (`ATTACH DATABASE`)** centrada en `src/data/unsa_pims.db` (`DATABASE_PATH`):
1. `main` (`unsa_pims.db`): **20 tablas** operativas activas (PIMS, DSPM, `a6_*` y `schema_migrations`) con `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000` y reparación de claves foráneas en migración `v2`.
2. `normativa` (`unsa_pims_normativa.db`): tablas `STRICT` normalizadas de los datasets JSON (`iso27701_controls`, `iso29100_principles`, `ley29733_articles`, `anpd_sanctions`, `dspm_rules_catalog`) e índices **FTS5** (`unicode61 remove_diacritics 2`).
3. `unsa_info` (`unsa_pims_unsa_info.db`): migración completa de las **58 tablas** `demo.*` de PostgreSQL más los **55 registros institucionales UNSA** de `BD/00_cimientos_unsa.sql` y `BD/equipos/01..08_*.sql`.
4. `plataforma` (`unsa_pims_plataforma.db`): migración completa de las **15 tablas** `public.*` de licencia y plataforma desde PostgreSQL.

Para soporte en producción y copias iniciales de volumen (`/var/data/unsa_pims.db`), `connection.py` copia automáticamente los cuatro archivos semilla cuando no existen, manteniendo además soporte de respaldo vivo mediante `sqlite3.Connection.backup()` desde `/api/db/checkpoint`.

## Consecuencias

- **Positivas:** despliegue *zero-dependency* en un contenedor único sin demonio PostgreSQL; separación limpia de dominios mediante `ATTACH DATABASE`; preservación íntegra de las 73 tablas PostgreSQL originales y búsqueda léxica FTS5 local; checkpoints consistentes en caliente incluso en modo WAL.
- **Negativas:** SQLite restringe claves foráneas entre archivos adjuntos distintos (mitigado manteniendo FKs estrictas dentro de cada dominio) y serializa escrituras simultáneas bajo `busy_timeout=5000`.

## Alternativas rechazadas

- **Desplegar PostgreSQL separado en producción:** rechazado por sobrecarga operativa frente a la portabilidad inmediata de SQLite WAL multi-esquema.
- **Mantener las ~94 tablas en un único archivo monolítico:** rechazado porque dificultaba el respaldo selectivo, la nomenclatura clara por dominio y la separación entre datos normativos de solo lectura y expedientes mutables.
