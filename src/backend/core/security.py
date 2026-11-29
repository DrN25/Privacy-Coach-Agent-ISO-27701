"""Middlewares de seguridad HTTP y control de caché para FastAPI."""

import base64
import binascii
import os
import secrets
from fastapi import Request
from fastapi.responses import JSONResponse

from .config import settings


def verify_production_basic_auth(request: Request) -> JSONResponse | None:
    """Valida HTTP Basic Auth en producción salvo el endpoint público de salud."""
    env = os.getenv("ENVIRONMENT", settings.environment)
    if env.lower() != "production" or request.url.path == "/api/status":
        return None

    authorization = request.headers.get("Authorization", "")
    try:
        scheme, encoded = authorization.split(" ", 1)
        username, password = base64.b64decode(encoded).decode("utf-8").split(":", 1)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        scheme, username, password = "", "", ""

    expected_user = os.getenv("APP_USERNAME", settings.app_username)
    expected_password = os.getenv("APP_PASSWORD", settings.app_password)
    valid_user = secrets.compare_digest(username, expected_user)
    valid_password = secrets.compare_digest(password, expected_password)
    if scheme.lower() != "basic" or not (valid_user and valid_password):
        return JSONResponse(
            status_code=401,
            content={"detail": "Autenticación requerida"},
            headers={"WWW-Authenticate": 'Basic realm="Privacy Coach"'},
        )
    return None
