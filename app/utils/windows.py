import os
import subprocess
import logging
import sys
import asyncio
from fuzzywuzzy import process
import shutil
from pathlib import Path 

# Attempting to import Windows-specific libraries
try:
    import win32gui
    import win32con
except ImportError:
    win32gui = None
    win32con = None

try:
    import pygetwindow as gw
except ImportError:
    gw = None

# Importing 'send2trash' for safe deletion
try:
    import send2trash
except ImportError:
    send2trash = None

from langchain.tools import tool

# Encoding and logger setup
sys.stdout.reconfigure(encoding='utf-8')
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- CONFIGURATION ---


# Default base path (can be overridden by absolute paths)
BASE_PATH = Path.home() / "Documents"

# Command map for common applications
APP_MAPPINGS = {
    "notepad": "notepad",
    "calculator": "calc",
    "chrome": "chrome",
    "vlc": "vlc",
    "command prompt": "cmd",
    "control panel": "control",
    "settings": "start ms-settings:",
    "paint": "mspaint",
    "vs code": "code",
    "postman": "Postman",
    "jio sphere browser": "JioSphere",
    "whatsapp": "start whatsapp:"
}

# --- HELPER FUNCTIONS ---

async def find_window(title_keyword: str, threshold: int = 80) -> 'gw.Win32Window | None':
    """
    Finds the best matching window using pygetwindow and fuzzywuzzy.
    """
    if not gw:
        logger.warning("⚠ pygetwindow library missing.")
        return None
    
    title_keyword = title_keyword.lower().strip()
    
    try:
        # gw.getAllWindows() is blocking, so run in thread
        all_windows = await asyncio.to_thread(gw.getAllWindows)
    except Exception as e:
        logger.error(f"❌ Error getting windows: {e}")
        return None

    window_titles = [win.title for win in all_windows if win.title.strip()]
    if not window_titles:
        logger.warning("⚠ No active windows found.")
        return None
    
    # process.extractOne is CPU-intensive, so run in thread
    best_match, score = await asyncio.to_thread(process.extractOne, title_keyword, window_titles)
    
    if score >= threshold:
        for win in all_windows:
            if win.title == best_match:
                logger.info(f"🔍 Window found: '{best_match}' (Score: {score})")
                return win
                
    logger.warning(f"⚠ No matching window found for '{title_keyword}' (Best Score: {score})")
    return None

async def poll_and_focus(title_keyword: str, timeout: int = 2) -> bool:
    """
    Waits for a window to appear (up to timeout) and focuses it.
    """
    logger.info(f"⏳ Waiting {timeout}s for window '{title_keyword}'...")
    for _ in range(int(timeout * 5)):  # Check every 0.2s
        window = await find_window(title_keyword)
        if window:
            try:
                # window.activate() is blocking
                await asyncio.to_thread(window.activate)
                logger.info(f"🪟 Window focused: {window.title}")
                return True
            except Exception as e:
                logger.warning(f"❌ Error activating window: {e}")
                return False # Stop if activation fails
        await asyncio.sleep(0.2)
        
    logger.warning(f"⚠ Window '{title_keyword}' did not appear within {timeout}s.")
    return False

# --- APP CONTROL TOOLS ---

@tool
async def open_app(app_title: str) -> str:
    
    """
    Opens a desktop app or focuses it if already open.
    Use this tool when user asks to launch an application on computer.
    Example prompts: "Open Notepad", "Launch Chrome"
    """
    app_title = app_title.lower().strip()
    
    # 1. Check if app is already open
    window = await find_window(app_title)
    if window:
        try:
            if window.isMinimized:
                await asyncio.to_thread(window.restore)
            await asyncio.to_thread(window.activate)
            return f"✅ App '{app_title}' is already open. Focused."
        except Exception as e:
            logger.warning(f"❌ Error activating existing window: {e}")
            # If failed, try opening anyway

    # 2. If not open, launch it
    app_command = APP_MAPPINGS.get(app_title, app_title)
    try:
        logger.info(f"🚀 Launching app '{app_title}'... (Command: {app_command})")
        
        # subprocess.Popen can be blocking, determine shell based on OS
        if os.name == 'nt':  # Windows
            proc = await asyncio.create_subprocess_shell(
                f'cmd.exe /c start "" "{app_command}"',
                stderr=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                shell=True
            )
        else:  # Linux/Mac
            proc = await asyncio.create_subprocess_shell(
                app_command,
                stderr=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE
            )
            
        stdout, stderr = await proc.communicate()

        if proc.returncode != 0:
            logger.error(f"❌ Error executing '{app_command}': {stderr.decode()}")
            raise Exception(stderr.decode())

        # 3. Focus the app after launch
        if await poll_and_focus(app_title):
            return f"🚀 App '{app_title}' launched and focused."
        else:
            return f"🚀 App '{app_title}' launched, but failed to focus window."
            
    except FileNotFoundError:
        logger.error(f"❌ Command '{app_command}' not found.")
        return f"❌ Could not launch '{app_title}'. Please ensure it is installed."
    except Exception as e:
        logger.error(f"❌ Error launching '{app_title}': {e}")
        return f"❌ Error launching '{app_title}': {e}"

@tool
async def close_app(window_title: str) -> str:
    """
    Politely closes an application window by title.
    Use this when user wants to close an app or window.
    Example prompts: "Close Notepad", "Close VLC"
    """
    # 1. Find window first
    window = await find_window(window_title)
    if not window:
        return f"❌ No window found with name '{window_title}'."

    try:
        # 2. Use win32gui (preferred) for polite close
        if win32gui and win32con:
            def _polite_close():
                # _hWnd gets handle directly from pygetwindow
                win32gui.PostMessage(window._hWnd, win32con.WM_CLOSE, 0, 0)
            
            # PostMessage is blocking, run in thread
            await asyncio.to_thread(_polite_close)
            logger.info(f"✅ Sent Close signal (WM_CLOSE) to '{window.title}'.")
            return f"✅ Request sent to close window '{window.title}'."
        
        # 3. Fallback: Force close using pygetwindow
        else:
            logger.warning("⚠ win32gui unavailable. Falling back to pygetwindow.close().")
            await asyncio.to_thread(window.close)
            return f"✅ Window '{window.title}' closed forcefully."
            
    except Exception as e:
        logger.error(f"❌ Error closing window '{window.title}': {e}")
        return f"❌ Error closing window '{window.title}': {e}"

# --- FILE AND FOLDER TOOLS ---

def resolve_path(path_str: str) -> Path:
    """Resolves path, using BASE_PATH if not absolute."""
    path = Path(path_str)
    if path.is_absolute():
        return path
    return BASE_PATH / path_str

async def create_folder(path_name: str) -> str:
    """Creates a new folder."""
    try:
        full_path = resolve_path(path_name)
        await asyncio.to_thread(os.makedirs, full_path, exist_ok=True)
        return f"✅ Folder created: {full_path}"
    except Exception as e:
        return f"❌ Error creating folder: {e}"

async def recycle_item(item_name: str) -> str:
    """Sends a file or folder to Recycle Bin."""
    if not send2trash:
        return "❌ 'send2trash' library not installed."
        
    try:
        item_path = resolve_path(item_name)
        if not item_path.exists():
            return f"❌ '{item_path}' not found."
        
        await asyncio.to_thread(send2trash.send2trash, str(item_path))
        return f"🗑️ Sent to Recycle Bin: {item_path}"
    except Exception as e:
        return f"❌ Error recycling item: {e}"

async def rename_item(old_name: str, new_name: str) -> str:
    """Renames a file or folder."""
    try:
        old_path = resolve_path(old_name)
        if not old_path.exists():
            return f"❌ '{old_path}' not found."

        # If new_name is just a name, keep same parent dir
        new_path = Path(new_name)
        if not new_path.is_absolute():
            new_path = old_path.parent / new_name
            
        await asyncio.to_thread(os.rename, old_path, new_path)
        return f"✅ Renamed to: {new_path}"
    except Exception as e:
        return f"❌ Error renaming: {e}"

async def move_item(src_name: str, dest_name: str) -> str:
    """Moves a file or folder."""
    try:
        src_path = resolve_path(src_name)
        dest_path = resolve_path(dest_name)
        
        if not src_path.exists():
            return f"❌ Source '{src_path}' not found."
            
        await asyncio.to_thread(shutil.move, src_path, dest_path)
        return f"✅ Moved to: {dest_path}"
    except Exception as e:
        return f"❌ Error moving: {e}"

async def copy_item(src_name: str, dest_name: str) -> str:
    """Copies a file or folder."""
    try:
        src_path = resolve_path(src_name)
        dest_path = resolve_path(dest_name)
        
        if not src_path.exists():
            return f"❌ Source '{src_path}' not found."
            
        if src_path.is_dir():
            await asyncio.to_thread(shutil.copytree, src_path, dest_path)
        else:
            await asyncio.to_thread(shutil.copy2, src_path, dest_path)
            
        return f"✅ Copied to: {dest_path}"
    except Exception as e:
        return f"❌ Error copying: {e}"

@tool
async def manage_file_or_folder(action: str, item_name: str, target_name: str = "") -> str:
    """
    Manages files and folders (create, delete, rename, move, copy).
    Supports absolute paths. If relative, defaults to Documents folder.
    
    Actions:
    - create: Create folder (item_name)
    - delete/recycle: Recycle bin (item_name)
    - rename: Rename (item_name to target_name)
    - move: Move (item_name to target_name)
    - copy: Copy (item_name to target_name)
    """
    action = action.lower().strip()
    item_name = item_name.strip()
    target_name = target_name.strip()

    if action == "create":
        return await create_folder(item_name)
    elif action in ["delete", "recycle"]:
        return await recycle_item(item_name)
    elif action == "rename":
        if not target_name: return "❌ Target name required for rename."
        return await rename_item(item_name, target_name)
    elif action == "move":
        if not target_name: return "❌ Destination required for move."
        return await move_item(item_name, target_name)
    elif action == "copy":
        if not target_name: return "❌ Destination required for copy."
        return await copy_item(item_name, target_name)
    else:
        return "❌ Invalid action. Use: create, delete, rename, move, copy"

# --- Extreme Automation Tools ---

@tool
async def system_power(action: str) -> str:
    """
    Control system power state.
    Actions: shutdown, restart, sleep, lock
    """
    action = action.lower().strip()
    try:
        if action == "shutdown":
            cmd = "shutdown /s /t 1"
            msg = "🔌 System shutting down in 1 second..."
        elif action == "restart":
            cmd = "shutdown /r /t 1"
            msg = "🔄 System restarting in 1 second..."
        elif action == "sleep":
            cmd = "rundll32.exe powrprof.dll,SetSuspendState 0,1,0"
            msg = "💤 Sleeping..."
        elif action == "lock":
            cmd = "rundll32.exe user32.dll,LockWorkStation"
            msg = "🔒 Workstation locked."
        else:
            return "❌ Unknown power action. Use: shutdown, restart, sleep, lock"

        if os.name == 'nt':
            await asyncio.to_thread(os.system, cmd)
        return f"✅ {msg}"
    except Exception as e:
        return f"❌ Power action failed: {e}"


@tool
async def empty_recycle_bin() -> str:
    """Permanently deletes all items in the Recycle Bin."""
    if not win32gui:
        return "❌ win32gui not available."
    
    try:
        # SHEmptyRecycleBin flags: 
        # SHERB_NOCONFIRMATION = 0x00000001
        # SHERB_NOPROGRESSUI = 0x00000002
        # SHERB_NOSOUND = 0x00000004
        flags = 1 | 2 | 4 
        from win32com.shell import shell, shellcon
        
        await asyncio.to_thread(shell.SHEmptyRecycleBin, None, None, flags)
        return "🗑️ Recycle Bin emptied successfully."
    except Exception as e:
        return f"❌ Failed to empty Recycle Bin: {e}"


@tool
async def set_brightness(level: int) -> str:
    """Set screen brightness (0-100)."""
    try:
        # WMI method for brightness
        import wmi
        c = wmi.WMI(namespace='wmi')
        methods = c.WmiMonitorBrightnessMethods()[0]
        await asyncio.to_thread(methods.WmiSetBrightness, level, 0)
        return f"🔆 Brightness set to {level}%"
    except ImportError:
        return "❌ 'wmi' module missing. Run: pip install wmi"
    except Exception as e:
        return f"❌ Failed to set brightness: {e}"

@tool
async def minimize_window(window_title: str) -> str:
    """Minimizes a window by title."""
    window = await find_window(window_title)
    if not window:
        return f"❌ Window '{window_title}' not found."
    
    try:
        if win32gui and win32con:
            await asyncio.to_thread(win32gui.ShowWindow, window._hWnd, win32con.SW_MINIMIZE)
        else:
            await asyncio.to_thread(window.minimize)
        return f"✅ Minimized '{window.title}'."
    except Exception as e:
        return f"❌ Error minimizing window: {e}"

@tool
async def maximize_window(window_title: str) -> str:
    """Maximizes a window by title."""
    window = await find_window(window_title)
    if not window:
        return f"❌ Window '{window_title}' not found."
    
    try:
        if win32gui and win32con:
            await asyncio.to_thread(win32gui.ShowWindow, window._hWnd, win32con.SW_MAXIMIZE)
        else:
            await asyncio.to_thread(window.maximize)
        return f"✅ Maximized '{window.title}'."
    except Exception as e:
        return f"❌ Error maximizing window: {e}"

@tool
async def restore_window(window_title: str) -> str:
    """Restores a minimized or maximized window."""
    window = await find_window(window_title)
    if not window:
        return f"❌ Window '{window_title}' not found."
    
    try:
        if win32gui and win32con:
            await asyncio.to_thread(win32gui.ShowWindow, window._hWnd, win32con.SW_RESTORE)
        else:
            await asyncio.to_thread(window.restore)
        await asyncio.to_thread(window.activate)
        return f"✅ Restored and focused '{window.title}'."
    except Exception as e:
        return f"❌ Error restoring window: {e}"

@tool
async def switch_to_window(window_title: str) -> str:
    """Switches focus to a specific window."""
    if await poll_and_focus(window_title):
        return f"✅ Switched to window matching '{window_title}'."
    return f"❌ Could not find or switch to window '{window_title}'."

