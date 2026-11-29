FROM python:3.13-slim

LABEL org.opencontainers.image.title="privacy-coach"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    ENVIRONMENT=production \
    DATABASE_PATH=/var/data/unsa_pims.db

WORKDIR /app

RUN addgroup --system app && adduser --system --ingroup app app

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app src ./src
COPY --chown=app:app knowledge_base ./knowledge_base
COPY --chown=app:app BD ./BD
COPY --chown=app:app .agents/skills/agente-incidentes-brechas ./.agents/skills/agente-incidentes-brechas
COPY --chown=app:app media/evidencias ./media/evidencias
COPY --chown=app:app media/documents ./media/documents
COPY --chown=app:app media/demos ./media/demos

RUN mkdir -p /var/data /app/media/uploads && chown app:app /var/data /app/media/uploads

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://0.0.0.0:' + os.getenv('PORT', '8000') + '/api/status', timeout=3)"

CMD ["sh", "-c", "exec uvicorn backend.api.main:app --app-dir src --host 0.0.0.0 --port ${PORT}"]
