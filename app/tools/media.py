"""
JARVIS - Media Tools
Features: YouTube Playback, WhatsApp Messaging
"""

from livekit.agents import function_tool
import logging
import asyncio
import json

logger = logging.getLogger(__name__)

# Try importing pywhatkit
try:
    import pywhatkit
    PYWHATKIT_AVAILABLE = True
except ImportError:
    PYWHATKIT_AVAILABLE = False
    logger.warning("pywhatkit not installed. YouTube/WhatsApp tools disabled.")

@function_tool(description="Play a song or video on YouTube.")
async def play_youtube(topic: str) -> str:
    """Plays a video on YouTube."""
    if not PYWHATKIT_AVAILABLE:
        return "❌ pywhatkit library missing. Run `pip install pywhatkit`."

    try:
        # pywhatkit.playonyt is blocking, run in thread
        await asyncio.to_thread(pywhatkit.playonyt, topic)
        return f"▶️ Playing '{topic}' on YouTube Sir."
    except Exception as e:
        logger.error(f"YouTube play failed: {e}")
        return f"❌ Failed to play on YouTube: {e}"

@function_tool(description="Send a WhatsApp message. format: +919999999999, message")
async def send_whatsapp(phone_no: str, message: str) -> str:
    """Sends a WhatsApp message instantly."""
    if not PYWHATKIT_AVAILABLE:
        return "❌ pywhatkit library missing."

    try:
        # sendwhatmsg_instantly
        await asyncio.to_thread(pywhatkit.sendwhatmsg_instantly, phone_no, message, 15, True, 2)
        return f"✅ WhatsApp message sent to {phone_no}."
    except Exception as e:
        logger.error(f"WhatsApp send failed: {e}")
        return f"❌ Failed to send WhatsApp: {e}"
