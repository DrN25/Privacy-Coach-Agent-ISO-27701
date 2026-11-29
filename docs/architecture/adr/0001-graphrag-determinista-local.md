# ADR-0001: Uso de GraphRAG determinista local sobre datasets JSON

- **Estado:** Aceptado
- **Fecha:** 2026-11-29

## Contexto

El sistema debe correlacionar hallazgos e incidentes de privacidad contra 78 controles de ISO/IEC 27701:2025, 11 principios de ISO/IEC 29100:2024, artículos de la Ley N.° 29733 y 588 resoluciones sancionadoras de la ANPD, manteniendo tiempos de respuesta predecibles en VPS de bajos recursos y trazabilidad exacta de citas normativas sin costo por embeddings.

## Decisión

Indexar en memoria al arranque ([graph_engine.py](../../../src/backend/infrastructure/knowledge/graph_engine.py)) los 4 archivos JSON en `knowledge_base/datasets/` mediante diccionarios de búsqueda O(1) (`controls_map`, `principles_map`), lista de adyacencia `adj` y función de puntuación ponderada determinista sobre infracciones y sector ANPD.

## Consecuencias

- **Positivas:** cero dependencias de bases vectoriales externas (Chroma/Qdrant) o descarga de modelos pesados; latencia < 5 ms al consultar subgrafos; citas 100% deterministas y reproducibles en tests.
- **Negativas:** ante búsquedas puramente parafraseadas fuera de palabras clave del mapa `_KEYWORDS_MAP`, la recuperación normativa depende del cruce por control ISO (`A.x.x`) o del contexto semántico que aporta el LLM en la fase `coach_agent`.

## Alternativas rechazadas

- **Embeddings densos locales (SentenceTransformers / FAISS):** rechazado por consumo de RAM/disco en despliegue Docker ligero y variabilidad no determinista en CI.
- **Dependencia directa en API externa de RAG:** rechazado por latencia y disponibilidad offline en demos universitarias.
