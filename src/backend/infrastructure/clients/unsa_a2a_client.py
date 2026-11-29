"""Cliente A2A (JSON-RPC 2.0) para consulta al agente normativo institucional UNSA (unsa-mind)."""

import logging
import os
import uuid
from typing import Any, Dict, Optional

import httpx

from ...core.config import settings

DEFAULT_UNSA_A2A_URL = "http://localhost:8001/a2a"
logger = logging.getLogger(__name__)


class UNSAA2AClient:
    """Cliente A2A v0.3.0 que interactúa con el agente institucional unsa-mind."""

    def __init__(self, url: Optional[str] = None, api_key: Optional[str] = None, timeout: float = 3.5):
        self.url = (url or os.getenv("UNSA_A2A_URL") or getattr(settings, "unsa_a2a_url", DEFAULT_UNSA_A2A_URL)).strip()
        self.api_key = (api_key or os.getenv("UNSA_A2A_API_KEY") or getattr(settings, "unsa_a2a_api_key", "")).strip()
        self.timeout = timeout

    @property
    def headers(self) -> Dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    @property
    def agent_card_url(self) -> str:
        base = self.url.split("/a2a")[0]
        return f"{base}/.well-known/agent-card.json"

    def verificar_conexion(self) -> bool:
        try:
            with httpx.Client(timeout=1.5) as client:
                res = client.get(self.agent_card_url, headers=self.headers)
                return res.status_code == 200 and "Asistente" in res.text
        except Exception:
            return False

    def consultar_normativa(self, pregunta: str, context_id: Optional[str] = None) -> Dict[str, Any]:
        cid = context_id or f"tif-audit-{uuid.uuid4().hex[:8]}"
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "message/send",
            "params": {
                "message": {
                    "role": "user",
                    "messageId": f"msg-{uuid.uuid4().hex[:8]}",
                    "parts": [{"kind": "text", "text": pregunta}],
                    "contextId": cid,
                }
            },
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                res = client.post(self.url, json=payload, headers=self.headers)
                if res.status_code == 200:
                    data = res.json()
                    result = data.get("result", {})
                    parts = result.get("parts", [])
                    meta = result.get("metadata", {})
                    text = parts[0].get("text", "") if parts else ""
                    return {
                        "disponible": True,
                        "abstained": meta.get("abstained", False),
                        "respuesta": text,
                        "citas": meta.get("citations", []),
                        "context_id": result.get("contextId", cid),
                    }
        except Exception as exc:
            logger.warning("No se pudo consultar el agente UNSA (%s)", type(exc).__name__)

        return {
            "disponible": False,
            "abstained": True,
            "respuesta": "Agente UNSA no disponible.",
            "citas": [],
            "context_id": cid,
        }


unsa_a2a_client = UNSAA2AClient()
