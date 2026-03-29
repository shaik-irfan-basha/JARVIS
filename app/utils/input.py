import asyncio
import time 
import codecs
import logging
import threading
from typing import List

from langchain.tools import tool
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Button, Controller as MouseController

# Setting up logging system
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SafeController:
    """
    A controller class for safely managing keyboard and mouse actions.
    Only works when in 'active' state.
    """
    def __init__(self):
        self.active = False
        self._lock = threading.Lock()
        self.keyboard = KeyboardController()
        self.mouse = MouseController()
        
        # Extended special keys including F-keys
        self.special_keys = {
            "enter": Key.enter, "space": Key.space, "tab": Key.tab,
            "shift": Key.shift, "ctrl": Key.ctrl, "alt": Key.alt,
            "esc": Key.esc, "backspace": Key.backspace, "delete": Key.delete,
            "up": Key.up, "down": Key.down, "left": Key.left, "right": Key.right,
            "caps_lock": Key.caps_lock, "cmd": Key.cmd, "win": Key.cmd,
            "home": Key.home, "end": Key.end,
            "page_up": Key.page_up, "page_down": Key.page_down,
            "volume_up": Key.media_volume_up,
            "volume_down": Key.media_volume_down,
            "volume_mute": Key.media_volume_mute,
        }
        # Dynamically adding F1 to F12 keys
        for i in range(1, 13):
            self.special_keys[f'f{i}'] = getattr(Key, f'f{i}')

    def resolve_key(self, key):
        """Returns the actual key object for the given key name."""
        if key is None:
            return None
        key_lower = key.lower()
        # If it's a regular letter or digit, return it directly
        if len(key_lower) == 1 and key_lower in "abcdefghijklmnopqrstuvwxyz0123456789":
            return key_lower
        # If it's a special key, return from the map
        return self.special_keys.get(key_lower)

    def log_action(self, action: str):
        """Logs each action to the log file."""
        if self.is_active():
            logger.info(f"ACTION (Active): {action}")
        else:
            logger.warning(f"ACTION (Blocked): {action}")

    def activate(self):
        """Activates the controller."""
        with self._lock:
            if self.active:
                return "✅ Controller is already active."
            self.active = True
            self.log_action("Controller activated.")
            return "✅ Controller successfully activated. Commands will now be executed."

    def deactivate(self):
        """Deactivates the controller."""
        if not self.active:
            return "✅ Controller is already inactive."
        self.active = False
        self.log_action("Controller deactivated.")
        return "✅ Controller deactivated. Commands are now suspended."

    def is_active(self):
        with self._lock:
            return self.active

    # --- CONTROLLER METHODS (now async using to_thread) ---

    async def move_cursor(self, direction: str, distance: int = 100):
        self.log_action(f"Mouse move attempt: {direction} by {distance} pixels")
        if not self.is_active(): return "🛑 Controller is inactive."
        
        dx, dy = 0, 0
        if direction == "left": dx = -distance
        elif direction == "right": dx = +distance
        elif direction == "up": dy = -distance
        elif direction == "down": dy = +distance
        else:
            return f"❌ Invalid direction: {direction}"

        # mouse.move is blocking, so using to_thread
        await asyncio.to_thread(self.mouse.move, dx, dy)
        return f"🖱️ Mouse moved {direction}."

    async def mouse_click(self, button: str = "left"):
        self.log_action(f"Mouse click attempt: {button}")
        if not self.is_active(): return "🛑 Controller is inactive."
        
        async def _click():
            if button == "left": self.mouse.click(Button.left, 1)
            elif button == "right": self.mouse.click(Button.right, 1)
            elif button == "double": self.mouse.click(Button.left, 2)
            else: return False
            return True

        if not await asyncio.to_thread(_click):
            return f"❌ Invalid click type: {button}"
            
        return f"🖱️ {button.capitalize()} click executed."

    async def scroll_cursor(self, direction: str, amount: int = 10):
        self.log_action(f"Mouse scroll attempt: {direction}")
        if not self.is_active(): return "🛑 Controller is inactive."
        
        scroll_amount = amount if direction == "up" else -amount
        await asyncio.to_thread(self.mouse.scroll, 0, scroll_amount)
        return f"🖱️ Scrolled {direction}."

    async def type_text(self, text: str):
        self.log_action(f"Text type attempt: {text}")
        if not self.is_active(): return "🛑 Controller is inactive."
        
        try:
            # Converts escape sequences ('\n', '\t') to actual characters
            text_to_type = codecs.decode(text, "unicode_escape")
        except Exception as e:
            logger.error(f"Text decoding error: {e}")
            return f"❌ Text decoding error: {e}"

        # keyboard.type is blocking but fast
        await asyncio.to_thread(self.keyboard.type, text_to_type)
        await asyncio.sleep(0.05) # Small delay for typing to complete
        return f"⌨️ Typed: {text}"

    async def press_key(self, key: str):
        self.log_action(f"Key press attempt: {key}")
        if not self.is_active(): return "🛑 Controller is inactive."
        
        k = self.resolve_key(key)
        if k is None:
            return f"❌ Invalid key: {key}"

        # keyboard.tap is blocking (presses and releases)
        await asyncio.to_thread(self.keyboard.tap, k)
        return f"⌨️ Key '{key}' pressed."

    async def press_hotkey(self, keys: List[str]):
        self.log_action(f"Hotkey attempt: {' + '.join(keys)}")
        if not self.is_active(): return "🛑 Controller is inactive."
        
        resolved_keys = []
        for k in keys:
            resolved_key = self.resolve_key(k)
            if resolved_key is None:
                return f"❌ Invalid key in hotkey: {k}"
            resolved_keys.append(resolved_key)

        def _press_sync(keys_to_press):
            """Sync function to execute in blocking thread"""
            try:
                for k in keys_to_press:
                    self.keyboard.press(k)
                time.sleep(0.05) # Short time to hold keys
            finally:
                # Release in reverse order to ensure proper key release
                for k in reversed(keys_to_press):
                    self.keyboard.release(k)
        
        await asyncio.to_thread(_press_sync, resolved_keys)
        return f"⌨️ Hotkey {' + '.join(keys)} pressed."

# --- TOOLS ---

# Creating a single instance of the controller
controller = SafeController()

@tool
async def activate_computer_control(confirmation: bool) -> str:
    """
    Activates computer control tools.
    Requires explicit confirmation (confirmation=True) from the user.
    Example: "Yes, take control" -> confirmation=True
    """
    if not confirmation:
        controller.log_action("Activation denied due to missing confirmation.")
        return "🛑 Activation failed. User confirmation not provided."
    return controller.activate()

@tool
async def deactivate_computer_control() -> str:
    """
    Deactivates computer control tools.
    All mouse and keyboard commands will be suspended.
    """
    return controller.deactivate()

@tool
async def move_cursor_tool(direction: str, distance: int = 100):
    """
    Moves the mouse cursor in a specific direction (up, down, left, right).
    Only works if 'activate_computer_control' tool is activated.
    """
    return await controller.move_cursor(direction, distance)

@tool
async def mouse_click_tool(button: str = "left"):
    """
    Simulates a mouse click (left, right, double).
    Only works if 'activate_computer_control' tool is activated.
    """
    return await controller.mouse_click(button)

@tool
async def scroll_cursor_tool(direction: str, amount: int = 10):
    """
    Scrolls the screen vertically (up, down).
    Only works if 'activate_computer_control' tool is activated.
    """
    return await controller.scroll_cursor(direction, amount)

@tool
async def type_text_tool(text: str):
    """
    Types the given text. Supports '\\n' (enter) or '\\t' (tab).
    Only works if 'activate_computer_control' tool is activated.
    """
    return await controller.type_text(text)

@tool
async def press_key_tool(key: str):
    """
    Presses a single key (e.g., enter, esc, f5, a, 1).
    Only works if 'activate_computer_control' tool is activated.
    """
    return await controller.press_key(key)

@tool
async def press_hotkey_tool(keys: List[str]):
    """
    Presses a keyboard shortcut (e.g., [ctrl, s] or [win, d]).
    Only works if 'activate_computer_control' tool is activated.
    """
    return await controller.press_hotkey(keys)

@tool
async def control_volume_tool(action: str, amount: int = 2):
    """
    Control system volume (up/down/mute).
    Only works if 'activate_computer_control' tool is activated.
    """
    controller.log_action(f"Volume control: {action}")
    if not controller.is_active():
        return "🛑 Controller is inactive."
    
    try:
        if action.lower() == "up":
            for _ in range(amount):
                await controller.press_key("volume_up")
                await asyncio.sleep(0.1)
        elif action.lower() == "down":
            for _ in range(amount):
                await controller.press_key("volume_down")
                await asyncio.sleep(0.1)
        elif action.lower() == "mute":
            await controller.press_key("volume_mute")
        else:
            return f"❌ Invalid action: {action}. Use 'up', 'down', or 'mute'"
        
        return f"🔊 Volume {action} executed."
    except Exception as e:
        logger.error(f"Volume control error: {e}")
        return f"❌ Volume control failed: {e}"