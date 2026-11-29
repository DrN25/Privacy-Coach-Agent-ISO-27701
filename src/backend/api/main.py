"""
Aplicación Principal FastAPI (Capa de Presentación / API).
Patrón App Factory (`create_app`) con lifespan, seguridad HTTP, CORS, routers y SPA estática.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from ..core.config import settings
from ..core.paths import FRONTEND_DIR
from ..core.security import verify_production_basic_auth
from ..infrastructure.database import init_db
from .routers import ALL_ROUTERS


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.is_production and (not settings.app_username or not settings.app_password):
        raise RuntimeError("APP_USERNAME y APP_PASSWORD son obligatorios en producción")
    init_db()
    yield


def create_app() -> FastAPI:
    """Construye y configura la instancia principal de la aplicación FastAPI."""
    application = FastAPI(
        title="Privacy & DSPM Multi-Agent System",
        description="Sistema Multi-Agente de Auditoría de Privacidad (ISO 27701, ISO 29100, Ley 29733) con LangGraph y GPT-6 Luna",
        version="3.0.0",
        lifespan=lifespan,
    )

    @application.middleware("http")
    async def production_basic_auth(request, call_next):
        auth_error = verify_production_basic_auth(request)
        if auth_error is not None:
            return auth_error
        return await call_next(request)

    @application.middleware("http")
    async def add_no_cache_headers(request, call_next):
        response = await call_next(request)
        if not settings.is_production:
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    @application.exception_handler(OSError)
    async def os_error_handler(_request, _exc):
        return JSONResponse(status_code=404, content={"error": "Ruta inválida en sistema operativo"})

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=settings.cors_origins_list != ["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for api_router in ALL_ROUTERS:
        application.include_router(api_router)

    if FRONTEND_DIR.exists():
        application.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")

    return application


app = create_app()
