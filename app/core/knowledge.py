"""
JARVIS - Knowledge Base
Simple persistent memory using JSON.
Stores key-value pairs of user facts.
"""

import json
import os
from typing import Optional
from pathlib import Path

# Use absolute path relative to project root to avoid working-directory issues
_PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
MEMORY_FILE = str(_PROJECT_ROOT / "data" / "memory.json")

def _load_memory() -> dict:
    """Load memory from JSON file."""
    if not os.path.exists(MEMORY_FILE):
        return {}
    try:
        with open(MEMORY_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def _save_memory(data: dict):
    """Save memory to JSON file."""
    os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
    with open(MEMORY_FILE, "w") as f:
        json.dump(data, f, indent=4)


from livekit.agents import function_tool
from app.utils.config import config
from app.services.cloud import supabase_service
from app.utils.logger import logger

@function_tool
def remember_fact(key: str, value: str) -> str:
    """
    Save a fact about the user.
    Args:
        key: The topic (e.g., "name", "preference", "wifi_password")
        value: The detail (e.g., "Revanth", "Dark mode", "12345")
    """
    # 1. Save Locally
    data = _load_memory()
    data[key.lower()] = value
    _save_memory(data)
    
    # 2. Sync to Cloud (if enabled)
    if config.get('cloud.enabled') and config.get('cloud.sync_memories'):
        try:
            user_id = config.get('agent.user_name', 'user') + "_01"
            supabase_service.save_memory(user_id, key.lower(), value)
            logger.info(f"☁️ Synced fact to cloud: {key}")
        except Exception as e:
            logger.error(f"Failed to sync fact to cloud: {e}")
            
    return f"Saved: {key} = {value}"

@function_tool
def recall_fact(key: str) -> str:
    """
    Recall a specific fact.
    Args:
        key: The topic to recall.
    """
    data = _load_memory()
    return data.get(key.lower(), f"Naaku {key} gurthu ledu Sir.") # I don't remember {key}

@function_tool
def get_all_memories() -> str:
    """Return all stored memories."""
    data = _load_memory()
    if not data:
        return "Memory empty ga undi Sir."
    return "\n".join([f"{k}: {v}" for k, v in data.items()])
