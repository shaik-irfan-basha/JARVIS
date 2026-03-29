
import logging
import asyncio
from typing import List, Optional
from langchain.tools import tool

# Attempt to import pyvda
try:
    from pyvda import AppView, VirtualDesktop, get_virtual_desktops
    PYVDA_AVAILABLE = True
except ImportError:
    PYVDA_AVAILABLE = False

# Logger setup
logger = logging.getLogger(__name__)

@tool
async def create_new_desktop() -> str:
    """
    Creates a new virtual desktop and switches to it.
    """
    if not PYVDA_AVAILABLE:
        return "❌ Virtual desktop support not available. Please install 'pyvda'."
    
    try:
        def _create():
            desktop = VirtualDesktop.create()
            desktop.go()
            return desktop.number
            
        desktop_number = await asyncio.to_thread(_create)
        return f"✅ Created and switched to new virtual desktop #{desktop_number}."
    except Exception as e:
        logger.error(f"Error creating desktop: {e}")
        return f"❌ Failed to create virtual desktop: {e}"

@tool
async def list_virtual_desktops() -> str:
    """
    Lists all available virtual desktops.
    """
    if not PYVDA_AVAILABLE:
        return "❌ Virtual desktop support not available."
    
    try:
        def _list():
            desktops = get_virtual_desktops()
            current = VirtualDesktop.current()
            return desktops, current.number

        desktops, current_number = await asyncio.to_thread(_list)
        
        info = []
        for d in desktops:
            prefix = "👉" if d.number == current_number else "  "
            info.append(f"{prefix} Desktop {d.number} (ID: {d.id})")
            
        return "🖥️ Virtual Desktops:\n" + "\n".join(info)
    except Exception as e:
        return f"❌ Failed to list desktops: {e}"

@tool
async def switch_desktop(desktop_number: int) -> str:
    """
    Switches to a specific virtual desktop by number (1-based index).
    """
    if not PYVDA_AVAILABLE:
        return "❌ Virtual desktop support not available."

    try:
        def _switch():
            desktops = get_virtual_desktops()
            if 1 <= desktop_number <= len(desktops):
                target = desktops[desktop_number - 1]
                target.go()
                return True
            return False

        success = await asyncio.to_thread(_switch)
        if success:
            return f"✅ Switched to Desktop {desktop_number}."
        else:
            return f"❌ Desktop {desktop_number} does not exist."
    except Exception as e:
        return f"❌ Failed to switch desktop: {e}"

@tool
async def remove_desktop(desktop_number: int) -> str:
    """
    Removes a virtual desktop by number.
    Note: You cannot remove the last remaining desktop.
    """
    if not PYVDA_AVAILABLE:
        return "❌ Virtual desktop support not available."

    try:
        def _remove():
            desktops = get_virtual_desktops()
            if 1 <= desktop_number <= len(desktops):
                target = desktops[desktop_number - 1]
                target.remove()
                return True
            return False

        success = await asyncio.to_thread(_remove)
        if success:
            return f"🗑️ Removed Desktop {desktop_number}."
        else:
            return f"❌ Desktop {desktop_number} not found."
    except Exception as e:
        return f"❌ Failed to remove desktop: {e}"

@tool
async def move_window_to_desktop(window_title: str, desktop_number: int) -> str:
    """
    Moves a window to a specific virtual desktop.
    """
    if not PYVDA_AVAILABLE:
        return "❌ Virtual desktop support not available."

    try:
        def _move():
            # Find window using pyvda's AppView or logic similar to windows.py
            # pyvda has AppView which can move windows
            import pygetwindow as gw
            
            # Use pygetwindow to find the HWND first (more reliable matching)
            target_window = None
            for w in gw.getAllWindows():
                if window_title.lower() in w.title.lower():
                    target_window = w
                    break
            
            if not target_window:
                return "Window not found"

            # Move using pyvda
            view = AppView(target_window._hWnd)
            desktops = get_virtual_desktops()
            
            if 1 <= desktop_number <= len(desktops):
                target_desk = desktops[desktop_number - 1]
                view.move(target_desk)
                return "Success"
            else:
                return "Invalid desktop number"

        result = await asyncio.to_thread(_move)
        
        if result == "Success":
            return f"✅ Moved '{window_title}' to Desktop {desktop_number}."
        elif result == "Window not found":
            return f"❌ Window '{window_title}' not found."
        else:
            return f"❌ Invalid desktop number {desktop_number}."
            
    except Exception as e:
        return f"❌ Error moving window: {e}"
