"""
JARVIS Utilities Module
=======================

System-level utilities and helpers for JARVIS operations.

Components:
    config: ConfigManager singleton for .env and config.yaml
    logger: JarvisLogger with rotating file support
    windows: Windows control (apps, power, brightness, volume)
    input: Keyboard and mouse control via pynput
    files: File indexing and fuzzy search
"""

from app.utils.config import ConfigManager, config
from app.utils.logger import logger

__all__ = [
    "ConfigManager",
    "config",
    "logger",
]
