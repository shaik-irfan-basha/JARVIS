from dotenv import load_dotenv
load_dotenv()
import asyncio
import json
import logging
from pathlib import Path
from livekit.agents import function_tool
import os
import traceback

# --- Tool Imports ---

try:
    from app.tools.search import google_search as google_search_langchain_tool
    from app.tools.search import get_current_datetime as get_datetime_langchain_tool
    LANGCHAIN_SEARCH_TOOLS_AVAILABLE = True
except ImportError as e:
    logging.error(f"Failed to import Langchain search tools: {e}")
    google_search_langchain_tool = None
    get_datetime_langchain_tool = None
    LANGCHAIN_SEARCH_TOOLS_AVAILABLE = False

try:
    from app.tools.weather import get_weather as get_weather_langchain_tool
    LANGCHAIN_WEATHER_TOOL_AVAILABLE = True
except ImportError as e:
    logging.error(f"Failed to import weather tool: {e}")
    get_weather_langchain_tool = None
    LANGCHAIN_WEATHER_TOOL_AVAILABLE = False


try:
    from app.services.automation import get_automation_service
    AUTOMATION_AVAILABLE = True
    logging.info("✅ Automation service loaded.")
except Exception as e:
    logging.error(f"Automation service import failed: {e}", exc_info=True)
    get_automation_service = None
    AUTOMATION_AVAILABLE = False

try:
    from app.services.image import generate_image, generate_with_style
    IMAGE_GEN_AVAILABLE = True
    logging.info("✅ Image generation tools loaded.")
except Exception as e:
    logging.warning(f"⚠️ Image generation not available: {e}")
    generate_image = None
    generate_with_style = None
    IMAGE_GEN_AVAILABLE = False


try:
    from app.services.video import generate_video, generate_from_image
    VIDEO_GEN_AVAILABLE = True
    logging.info("✅ Video generation tools loaded.")
except Exception as e:
    logging.warning(f"⚠️ Video generation not available: {e}")
    generate_video = None
    generate_from_image = None
    VIDEO_GEN_AVAILABLE = False



try:
    from app.services.system import get_system_report
    SYSTEM_STATS_AVAILABLE = True
    logging.info("✅ System stats tool loaded.")
except ImportError as e:
    logging.warning(f"⚠️ System stats tool not available: {e}")
    get_system_report = None
    SYSTEM_STATS_AVAILABLE = False

try:
    from app.core.knowledge import remember_fact, recall_fact, get_all_memories
    KNOWLEDGE_BASE_AVAILABLE = True
    logging.info("✅ Knowledge base loaded.")
except ImportError as e:
    logging.warning(f"⚠️ Knowledge base not available: {e}")
    remember_fact = None
    recall_fact = None
    get_all_memories = None
    KNOWLEDGE_BASE_AVAILABLE = False


# --- New Feature Imports ---
try:
    from app.tools.media import play_youtube, send_whatsapp
    MEDIA_TOOLS_AVAILABLE = True
except ImportError:
    MEDIA_TOOLS_AVAILABLE = False

try:
    from app.tools.network import get_wifi_password, check_internet_speed
    NETWORK_TOOLS_AVAILABLE = True
except ImportError:
    NETWORK_TOOLS_AVAILABLE = False

try:
    from app.tools.facts import get_news, tell_joke
    INFO_TOOLS_AVAILABLE = True
except ImportError:
    INFO_TOOLS_AVAILABLE = False

try:
    from app.tools.vision_tools import start_camera, stop_camera, take_photo, get_vision_report, extract_frames_from_video
    VISION_TOOLS_AVAILABLE = True
except ImportError:
    VISION_TOOLS_AVAILABLE = False

try:
    from app.utils.documents import (
        read_document, 
        convert_document, 
        images_to_pdf, 
        merge_pdfs
    )
    DOCUMENT_TOOLS_AVAILABLE = True
except ImportError:
    DOCUMENT_TOOLS_AVAILABLE = False


try:
    from app.tools.system_tools import all_system_tools
    SYSTEM_TOOLS_AVAILABLE = True
    logging.info(f"✅ System tools loaded: {len(all_system_tools)}")
except ImportError as e:
    logging.warning(f"⚠️ System tools not available: {e}")
    all_system_tools = []
    SYSTEM_TOOLS_AVAILABLE = False

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

try:
    from app.tools.whatsapp_tools import (
        start_whatsapp_service,
        send_whatsapp_message,
        read_whatsapp_messages,
        make_whatsapp_call,
        reply_whatsapp
    )
    WHATSAPP_TOOLS_AVAILABLE = True
except ImportError:
    WHATSAPP_TOOLS_AVAILABLE = False
    
# --- Initialize Automation Service ---
automation = None
if AUTOMATION_AVAILABLE and get_automation_service:
    try:
        automation = get_automation_service(custom_logger=logger)
        logger.info("✅ Automation service initialized.")
    except Exception as e:
        logger.error(f"Automation service init error: {e}", exc_info=True)
        AUTOMATION_AVAILABLE = False


# --- Helpers ---
def format_error_json(tool_name, error):
    # Log as warning to avoid noisy stack traces in the console for runtime errors
    logger.warning(f"Tool execution failed: {tool_name} - {error}")
    return json.dumps({
        "success": False,
        "tool_used": tool_name,
        "error_type": type(error).__name__,
        "error_message": f"Error in {tool_name}: {str(error)}"
    })


# ---------------------------------------
# Google Search Wrapper
# ---------------------------------------
@function_tool(description="Search Google for any information.")
async def google_search(query: str) -> str:
    logger.info(f"⚡ Google Search: {query}")
    if not google_search_langchain_tool:
        return json.dumps({"success": False, "error": "Google search unavailable."})
    try:
        result = await google_search_langchain_tool.ainvoke(query)
        return json.dumps({"success": True, "result": result})
    except Exception as e:
        return format_error_json("google_search", e)


# ---------------------------------------
# Datetime Wrapper
# ---------------------------------------
@function_tool(description="Get current date and time.")
async def get_current_datetime():
    logger.info("⚡ Get datetime")
    if not get_datetime_langchain_tool:
        return json.dumps({"success": False})
    try:
        result = await get_datetime_langchain_tool.ainvoke("")
        return json.dumps({"success": True, "result": result})
    except Exception as e:
        return format_error_json("get_current_datetime", e)


# ---------------------------------------
# Weather Tool Wrapper
# ---------------------------------------
@function_tool(description="Get weather for a city or current location.")
async def get_weather(city: str = ""):
    logger.info(f"⚡ Get weather: {city}")
    if not get_weather_langchain_tool:
        return json.dumps({"success": False})
    try:
        result = await get_weather_langchain_tool.ainvoke(city)
        return json.dumps({"success": True, "result": result})
    except Exception as e:
        return format_error_json("get_weather", e)


# ---------------------------------------
# Automation Tools
# ---------------------------------------
@function_tool(description="Open any application by name.")
async def open_application(app_name: str):
    try:
        result = await asyncio.to_thread(automation.open_application, app_name)
        result["tool_used"] = "open_application"
        return json.dumps(result)
    except Exception as e:
        return format_error_json("open_application", e)


@function_tool(description="Close an application by name.")
async def close_application(app_name: str):
    try:
        result = await asyncio.to_thread(automation.close_application, app_name)
        result["tool_used"] = "close_application"
        return json.dumps(result)
    except Exception as e:
        return format_error_json("close_application", e)


@function_tool(description="Open any file or folder by path.")
async def open_file_or_folder(path: str):
    try:
        result = await asyncio.to_thread(automation.open_file_or_folder, path)
        result["tool_used"] = "open_file_or_folder"
        return json.dumps(result)
    except Exception as e:
        return format_error_json("open_file_or_folder", e)


@function_tool(description="Open any website URL.")
async def open_url(url: str):
    try:
        result = await asyncio.to_thread(automation.open_url, url)
        result["tool_used"] = "open_url"
        return json.dumps(result)
    except Exception as e:
        return format_error_json("open_url", e)


# ---------------------------------------
# Image Generation Wrappers
# ---------------------------------------
@function_tool(description="Generate an image based on a text prompt.")
async def generate_image_tool(prompt: str, negative_prompt: str = ""):
    try:
        message = await asyncio.to_thread(generate_image, prompt, negative_prompt)
        return json.dumps({"success": True, "tool_used": "generate_image", "message": message})
    except Exception as e:
        return format_error_json("generate_image", e)


@function_tool(description="Generate an image with a style.")
async def generate_with_style_tool(prompt: str, style: str = "realistic"):
    try:
        message = await asyncio.to_thread(generate_with_style, prompt, style)
        return json.dumps({"success": True, "tool_used": "generate_with_style", "message": message})
    except Exception as e:
        return format_error_json("generate_with_style", e)


# ---------------------------------------
# Video Tools
# ---------------------------------------
@function_tool(description="Generate a video from text prompt.")
async def generate_video_tool(prompt: str, style: str = None, negative_prompt: str = ""):
    try:
        message = await asyncio.to_thread(
            generate_video, 
            prompt=prompt, 
            style=style, 
            extra={"negative_prompt": negative_prompt}
        )
        return json.dumps({"success": True, "tool_used": "generate_video", "message": message})
    except Exception as e:
        return format_error_json("generate_video", e)


@function_tool(description="Generate a video from an image.")
async def generate_from_image_tool(image_path: str, prompt: str, motion_strength: float = 0.8):
    try:
        message = await asyncio.to_thread(generate_from_image, image_path, prompt, motion_strength)
        return json.dumps({"success": True, "tool_used": "generate_from_image", "message": message})
    except Exception as e:
        return format_error_json("generate_from_image", e)


# ---------------------------------------
# Collect All Tools
# ---------------------------------------
all_tools = []

if LANGCHAIN_SEARCH_TOOLS_AVAILABLE:
    all_tools.extend([google_search, get_current_datetime])

if LANGCHAIN_WEATHER_TOOL_AVAILABLE:
    all_tools.append(get_weather)

if AUTOMATION_AVAILABLE:
    all_tools.extend([
        open_application,
        close_application,
        open_file_or_folder,
        open_url
    ])

if IMAGE_GEN_AVAILABLE:
    all_tools.extend([
        generate_image_tool,
        generate_with_style_tool
    ])

if VIDEO_GEN_AVAILABLE:
    all_tools.extend([
        generate_video_tool,
        generate_from_image_tool
    ])

if SYSTEM_STATS_AVAILABLE:
    # Note: Enhanced system tools are now in system_tools.py
    pass

# Register enhanced system tools (monitoring, volume, brightness, screen reader)
if SYSTEM_TOOLS_AVAILABLE and all_system_tools:
    all_tools.extend(all_system_tools)
    logger.info(f"✅ Added {len(all_system_tools)} system tools to JARVIS.")

if KNOWLEDGE_BASE_AVAILABLE:
    all_tools.extend([
        remember_fact,
        recall_fact,
        get_all_memories
    ])


# ---------------------------------------
# New Real-World Features
# ---------------------------------------

@function_tool(description="Take a screenshot and save it. Returns the file path.")
async def take_screenshot():
    """Take a screenshot and save to outputs folder."""
    try:
        import pyautogui
        from datetime import datetime
        
        # Use project output folder
        project_root = Path(__file__).parent.parent.parent.resolve()
        output_dir = project_root / "output" / "screenshots"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = output_dir / f"screenshot_{timestamp}.png"
        
        # Take screenshot
        screenshot = await asyncio.to_thread(pyautogui.screenshot)
        await asyncio.to_thread(screenshot.save, str(filepath))
        
        return json.dumps({
            "success": True, 
            "tool_used": "take_screenshot", 
            "message": f"Screenshot saved: {filepath}"
        })
    except ImportError:
        return json.dumps({"success": False, "error": "pyautogui not installed. Run: pip install pyautogui"})
    except Exception as e:
        return format_error_json("take_screenshot", e)

all_tools.append(take_screenshot)


# --- Register Extreme Automation Tools ---
from app.utils.windows import (
    system_power, 
    empty_recycle_bin, 
    set_brightness,
    minimize_window,
    maximize_window,
    restore_window,
    switch_to_window
)

try:
    from app.utils.virtual_desktops import (
        create_new_desktop,
        list_virtual_desktops,
        switch_desktop,
        remove_desktop,
        move_window_to_desktop
    )
    VIRTUAL_DESKTOP_AVAILABLE = True
except ImportError:
    VIRTUAL_DESKTOP_AVAILABLE = False


@function_tool(description="Control system power (shutdown, restart, sleep, lock).")
async def system_power_tool(action: str):
    try:
        res = await system_power.ainvoke(action)
        return json.dumps({"success": True, "result": res})
    except Exception as e:
        return format_error_json("system_power", e)

@function_tool(description="Empty the recycle bin permanently.")
async def empty_recycle_bin_tool():
    try:
        res = await empty_recycle_bin.ainvoke({})
        return json.dumps({"success": True, "result": res})
    except Exception as e:
        return format_error_json("empty_recycle_bin", e)

@function_tool(description="Set screen brightness from 0 to 100.")
async def set_brightness_tool(level: int):
    try:
        res = await set_brightness.ainvoke(level)
        return json.dumps({"success": True, "result": res})
    except Exception as e:
        return format_error_json("set_brightness", e)

all_tools.extend([
    system_power_tool, 
    empty_recycle_bin_tool, 
    set_brightness_tool,
    minimize_window,
    maximize_window,
    restore_window,
    switch_to_window
])

if VIRTUAL_DESKTOP_AVAILABLE:
    all_tools.extend([
        create_new_desktop,
        list_virtual_desktops,
        switch_desktop,
        remove_desktop,
        move_window_to_desktop
    ])


# --- Register Media & Network Tools ---
if MEDIA_TOOLS_AVAILABLE:
    all_tools.extend([play_youtube, send_whatsapp])

if NETWORK_TOOLS_AVAILABLE:
    all_tools.extend([get_wifi_password, check_internet_speed])

if INFO_TOOLS_AVAILABLE:
    all_tools.extend([get_news, tell_joke])

if VISION_TOOLS_AVAILABLE:
    all_tools.extend([
        start_camera, 
        stop_camera, 
        take_photo, 
        get_vision_report,
        extract_frames_from_video
    ])

if DOCUMENT_TOOLS_AVAILABLE:
    all_tools.extend([
        read_document,
        convert_document,
        images_to_pdf,
        merge_pdfs
    ])



if WHATSAPP_TOOLS_AVAILABLE:
    all_tools.extend([
        start_whatsapp_service,
        send_whatsapp_message,
        read_whatsapp_messages,
        make_whatsapp_call,
        reply_whatsapp
    ])


@function_tool(description="Save a quick note to a file. Use for reminders or important information.")
async def save_note(note: str, filename: str = ""):
    """Save a quick note to the notes folder."""
    try:
        from datetime import datetime
        
        # Use project output folder
        project_root = Path(__file__).parent.parent.parent.resolve()
        notes_dir = project_root / "output" / "notes"
        notes_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename if not provided
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"note_{timestamp}.txt"
        elif not filename.endswith(".txt"):
            filename += ".txt"
        
        filepath = notes_dir / filename
        
        # Add timestamp to note
        timestamp_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        content = f"[{timestamp_str}]\n{note}\n"
        
        # Append to file
        def _write_note():
            with filepath.open("a", encoding="utf-8") as fh:
                fh.write(content)
        await asyncio.to_thread(_write_note)
        
        return json.dumps({
            "success": True,
            "tool_used": "save_note",
            "message": f"Note saved to: {filepath}"
        })
    except Exception as e:
        return format_error_json("save_note", e)

all_tools.append(save_note)


@function_tool(description="Control system volume. Actions: up, down, mute.")
async def volume_control(action: str):
    """Control system volume using keyboard shortcuts."""
    try:
        from pynput.keyboard import Key, Controller
        keyboard = Controller()
        
        action = action.lower().strip()
        
        if action == "up":
            await asyncio.to_thread(keyboard.press, Key.media_volume_up)
            await asyncio.to_thread(keyboard.release, Key.media_volume_up)
            return json.dumps({"success": True, "message": "Volume increased"})
        elif action == "down":
            await asyncio.to_thread(keyboard.press, Key.media_volume_down)
            await asyncio.to_thread(keyboard.release, Key.media_volume_down)
            return json.dumps({"success": True, "message": "Volume decreased"})
        elif action == "mute":
            await asyncio.to_thread(keyboard.press, Key.media_volume_mute)
            await asyncio.to_thread(keyboard.release, Key.media_volume_mute)
            return json.dumps({"success": True, "message": "Volume muted/unmuted"})
        else:
            return json.dumps({"success": False, "error": f"Unknown action: {action}. Use: up, down, mute"})
    except Exception as e:
        return format_error_json("volume_control", e)

all_tools.append(volume_control)


logger.info(f"✅ JARVIS Tools loaded: {len(all_tools)}")