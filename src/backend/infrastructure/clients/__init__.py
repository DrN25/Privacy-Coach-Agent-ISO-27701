"""Adaptadores de clientes externos (LLM OpenRouter y agente institucional UNSA A2A)."""

from .llm_client import DEFAULT_MODEL, LLMResponse, LunaLLMClient, default_luna_client
from .unsa_a2a_client import DEFAULT_UNSA_A2A_URL, UNSAA2AClient, unsa_a2a_client

__all__ = [
    "DEFAULT_MODEL",
    "DEFAULT_UNSA_A2A_URL",
    "LLMResponse",
    "LunaLLMClient",
    "UNSAA2AClient",
    "default_luna_client",
    "unsa_a2a_client",
]
