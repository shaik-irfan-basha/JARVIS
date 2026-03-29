import os
import asyncio
import hashlib
import json
import time
import logging
from typing import List, Dict, Any, Optional
# from memory_store import ConversationMemory # REMOVED: Module does not exist
from pydantic import BaseModel
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

class ConversationMemory:
    """Simple file-based conversation memory storage"""
    def __init__(self, user_id: str):
        self.user_id = user_id
        # Use project-relative path for memory storage
        project_root = Path(__file__).parent.parent.parent.resolve()
        self.base_path = project_root / "output" / "memory" / user_id
        self.base_path.mkdir(parents=True, exist_ok=True)
        self.history_file = self.base_path / "history.json"
        self._ensure_file()
        logger.info(f"Memory storage initialized at: {self.base_path}")

    def _ensure_file(self):
        if not self.history_file.exists():
            self.history_file.write_text("[]", encoding="utf-8")

    def save_conversation(self, conversation_wrapper: Dict[str, Any]) -> bool:
        try:
            # Load existing
            try:
                data = json.loads(self.history_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                data = []
            
            # Append new
            data.append(conversation_wrapper)
            
            # Save
            self.history_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
            return True
        except Exception as e:
            logger.error(f"Failed to save conversation: {e}")
            return False

    def get_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            data = json.loads(self.history_file.read_text(encoding="utf-8"))
            return data[-limit:]
        except Exception:
            return []

class MemoryExtractor:
    def __init__(self):
        self.saved_message_count = 0
        # Use USER_ID from .env, default to jarvis_user if not found 
        self.user_id = os.getenv("USER_ID", "jarvis_user")
        logger.info(f"MemoryExtractor initialized for user: {self.user_id}")

    def _serialize_for_hash(self, obj):
        """
        Recursively converts Pydantic objects or nested data into serializable dicts.
        This is necessary for consistency.
        """
        if isinstance(obj, BaseModel):
            # Use Pydantic's method to convert model to dict
            return obj.model_dump()
        elif isinstance(obj, dict):
            # Recursively serialize dictionary values
            return {k: self._serialize_for_hash(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            # Recursively serialize list items
            return [self._serialize_for_hash(item) for item in obj]
        else:
            # Return primitive types as is
            return obj

    async def run(self, chat_history_list): # Renamed 'session' to 'chat_history_list' for clarity
        """
        The main loop that checks for and saves new conversations.
        It now receives the chat history list directly.
        """
        # Initialize conversation memory storage for the specific user 
        memory = ConversationMemory(self.user_id)

        # The argument 'chat_history_list' IS the list we need to watch.
        current_chat_history = chat_history_list

        while True:
            # Pause briefly to prevent busy-waiting
            await asyncio.sleep(1)

            # Check if new messages have appeared in the live chat history
            if len(current_chat_history) > self.saved_message_count:
                new_message_count = len(current_chat_history) - self.saved_message_count
                logger.info(f"{new_message_count} new message(s) detected. Saving...")

                # Get only the messages that haven't been saved yet
                new_messages = current_chat_history[self.saved_message_count:]

                # Process and save each new message individually
                for message in new_messages:
                        try:
                            # Convert the message object (potentially Pydantic) to a plain dictionary
                            serialized_message = self._serialize_for_hash(message)

                            # Create the structure expected by the memory storage class
                            conversation_wrapper = {
                                "messages": [serialized_message], # Store one message per entry
                                "timestamp": time.time() # Add current timestamp
                            }

                            # Attempt to save the conversation entry
                            success = memory.save_conversation(conversation_wrapper)

                            if success:
                                # Log success with message ID if available
                                msg_id = getattr(message, 'id', 'unknown')
                                logger.info(f"Saved new message with ID: {msg_id}")
                            else:
                                logger.error(f"Failed to save message")
                        except Exception as e:
                            # Log any errors during the saving process for a single message
                            logger.error(f"Error saving individual message: {e}", exc_info=True)

                # Update the count of saved messages to the current total
                self.saved_message_count = len(current_chat_history)

            else:
                # No new messages detected since the last check
                pass