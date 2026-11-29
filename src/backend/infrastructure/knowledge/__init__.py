"""Capa de conocimiento normativo local (GraphRAG + puente singleton)."""

from .bridge import KnowledgeBridge, knowledge_bridge
from .graph_engine import DSPM_RULE_ROUTER, PIMSGraphEngine

__all__ = ["DSPM_RULE_ROUTER", "KnowledgeBridge", "PIMSGraphEngine", "knowledge_bridge"]
