"""
JARVIS Core Module
==================

The brain of JARVIS - contains the AI agent, reasoning engine,
memory systems, and personality configuration.

Components:
    agent: Main AI agent with LiveKit integration
    reasoning: Tool registry and AI reasoning wrappers
    personality: MCU-authentic JARVIS identity and prompts
    memory: Memory extraction and consolidation
    memory_store: Persistent conversation storage
    knowledge: Simple fact-based memory (remember/recall)
    globals: Global state management (CNS)
"""

from app.core.globals import get_globals

__all__ = [
    "get_globals",
]
