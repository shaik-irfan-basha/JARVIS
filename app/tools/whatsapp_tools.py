
from langchain.tools import tool
from app.services.whatsapp import whatsapp
import logging

logger = logging.getLogger(__name__)

@tool
async def start_whatsapp_service() -> str:
    """
    Launches WhatsApp Web automation service. 
    Required before sending messages or making calls.
    User may need to scan QR code on first launch.
    """
    return whatsapp.start()

@tool
async def send_whatsapp_message(contact_name: str, message: str) -> str:
    """
    Sends a message to a contact on WhatsApp.
    Requires 'start_whatsapp_service' to be running.
    Example: "Send 'Hello' to Mom"
    """
    return whatsapp.send_message(contact_name, message)

@tool
async def read_whatsapp_messages() -> str:
    """
    Reads unread messages from active WhatsApp chats.
    Required service to be running.
    """
    return whatsapp.read_unread()

@tool
async def make_whatsapp_call(contact_name: str, video: bool = False) -> str:
    """
    Calls a contact on WhatsApp.
    Set video=True for video call.
    """
    return whatsapp.make_call(contact_name, video)

@tool
async def reply_whatsapp(message: str) -> str:
    """
    Replies to the currently open chat window.
    Use this after reading messages or opening a chat.
    """
    return whatsapp.reply_last(message)
