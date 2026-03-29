# Enhanced System Services for JARVIS
# Battery, RAM, CPU, Disk, Network monitoring + Volume, Brightness controls + Screen reader tools

import psutil
import platform
import socket
import logging
import asyncio
import subprocess
import os
from datetime import datetime
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------
# SYSTEM MONITORING
# ---------------------------------------------------------------------

def get_system_report() -> dict:
    """
    Fetches comprehensive system status: CPU, RAM, Disk, Battery, Network.
    Returns a dictionary of values.
    """
    try:
        # CPU Info
        cpu_usage = psutil.cpu_percent(interval=0.5)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()
        cpu_freq_ghz = round(cpu_freq.current / 1000, 2) if cpu_freq else "N/A"
        
        # RAM Info
        ram = psutil.virtual_memory()
        ram_usage = ram.percent
        ram_used_gb = round(ram.used / (1024**3), 2)
        ram_total_gb = round(ram.total / (1024**3), 2)
        ram_available_gb = round(ram.available / (1024**3), 2)

        # Disk Info
        disk = psutil.disk_usage('/')
        disk_total_gb = round(disk.total / (1024**3), 2)
        disk_used_gb = round(disk.used / (1024**3), 2)
        disk_free_gb = round(disk.free / (1024**3), 2)
        disk_percent = disk.percent

        # Battery Info
        battery_info = {"status": "No Battery", "percent": None, "plugged": None, "time_left": None}
        battery = psutil.sensors_battery()
        if battery:
            time_left = "Calculating..."
            if battery.secsleft > 0 and battery.secsleft != psutil.POWER_TIME_UNLIMITED:
                hours = battery.secsleft // 3600
                minutes = (battery.secsleft % 3600) // 60
                time_left = f"{hours}h {minutes}m"
            elif battery.power_plugged:
                time_left = "Charging"
            
            battery_info = {
                "status": "Plugged In" if battery.power_plugged else "On Battery",
                "percent": battery.percent,
                "plugged": battery.power_plugged,
                "time_left": time_left
            }

        # Network Info
        net_info = get_network_info_sync()

        return {
            "timestamp": datetime.now().isoformat(),
            "cpu": {
                "usage_percent": cpu_usage,
                "cores": cpu_count,
                "frequency_ghz": cpu_freq_ghz
            },
            "memory": {
                "usage_percent": ram_usage,
                "used_gb": ram_used_gb,
                "total_gb": ram_total_gb,
                "available_gb": ram_available_gb,
                "details": f"{ram_used_gb}GB / {ram_total_gb}GB ({ram_usage}%)"
            },
            "disk": {
                "usage_percent": disk_percent,
                "used_gb": disk_used_gb,
                "total_gb": disk_total_gb,
                "free_gb": disk_free_gb,
                "details": f"{disk_used_gb}GB / {disk_total_gb}GB ({disk_percent}%)"
            },
            "battery": battery_info,
            "network": net_info,
            "os": {
                "system": platform.system(),
                "release": platform.release(),
                "version": platform.version(),
                "machine": platform.machine(),
                "hostname": socket.gethostname()
            }
        }

    except Exception as e:
        logger.error(f"Error getting system stats: {e}")
        return {"error": str(e)}


def get_network_info_sync() -> Dict[str, Any]:
    """Get network connection information."""
    try:
        # Get all network interfaces
        net_if = psutil.net_if_addrs()
        net_io = psutil.net_io_counters()
        
        # Get active connections count
        connections = psutil.net_connections()
        
        # Get IP addresses
        ip_addresses = {}
        for iface, addrs in net_if.items():
            for addr in addrs:
                if addr.family == socket.AF_INET:  # IPv4
                    ip_addresses[iface] = addr.address
        
        # Get connection status
        try:
            # Test internet connectivity
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            internet_status = "Connected"
        except OSError:
            internet_status = "Disconnected"
        
        return {
            "internet_status": internet_status,
            "ip_addresses": ip_addresses,
            "bytes_sent_mb": round(net_io.bytes_sent / (1024**2), 2),
            "bytes_recv_mb": round(net_io.bytes_recv / (1024**2), 2),
            "active_connections": len(connections)
        }
    except Exception as e:
        logger.error(f"Network info error: {e}")
        return {"error": str(e)}


def get_cpu_detailed() -> Dict[str, Any]:
    """Get detailed CPU information per core."""
    try:
        per_cpu = psutil.cpu_percent(interval=0.5, percpu=True)
        cpu_times = psutil.cpu_times()
        
        return {
            "overall_percent": psutil.cpu_percent(interval=0.1),
            "per_core_percent": per_cpu,
            "core_count": psutil.cpu_count(),
            "logical_cores": psutil.cpu_count(logical=True),
            "user_time": round(cpu_times.user, 2),
            "system_time": round(cpu_times.system, 2),
            "idle_time": round(cpu_times.idle, 2)
        }
    except Exception as e:
        return {"error": str(e)}


def get_memory_detailed() -> Dict[str, Any]:
    """Get detailed memory information including swap."""
    try:
        ram = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        return {
            "ram": {
                "total_gb": round(ram.total / (1024**3), 2),
                "available_gb": round(ram.available / (1024**3), 2),
                "used_gb": round(ram.used / (1024**3), 2),
                "free_gb": round(ram.free / (1024**3), 2),
                "usage_percent": ram.percent
            },
            "swap": {
                "total_gb": round(swap.total / (1024**3), 2),
                "used_gb": round(swap.used / (1024**3), 2),
                "free_gb": round(swap.free / (1024**3), 2),
                "usage_percent": swap.percent
            }
        }
    except Exception as e:
        return {"error": str(e)}


def get_disk_partitions() -> List[Dict[str, Any]]:
    """Get all disk partition information."""
    try:
        partitions = []
        for part in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(part.mountpoint)
                partitions.append({
                    "device": part.device,
                    "mountpoint": part.mountpoint,
                    "fstype": part.fstype,
                    "total_gb": round(usage.total / (1024**3), 2),
                    "used_gb": round(usage.used / (1024**3), 2),
                    "free_gb": round(usage.free / (1024**3), 2),
                    "usage_percent": usage.percent
                })
            except PermissionError:
                continue
        return partitions
    except Exception as e:
        return [{"error": str(e)}]


def get_running_processes(limit: int = 10) -> List[Dict[str, Any]]:
    """Get top processes by memory usage."""
    try:
        processes = []
        for proc in psutil.process_iter(['pid', 'name', 'memory_percent', 'cpu_percent']):
            try:
                pinfo = proc.info
                processes.append({
                    "pid": pinfo['pid'],
                    "name": pinfo['name'],
                    "memory_percent": round(pinfo['memory_percent'] or 0, 2),
                    "cpu_percent": round(pinfo['cpu_percent'] or 0, 2)
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        
        # Sort by memory usage
        processes.sort(key=lambda x: x['memory_percent'], reverse=True)
        return processes[:limit]
    except Exception as e:
        return [{"error": str(e)}]


# ---------------------------------------------------------------------
# VOLUME CONTROL
# ---------------------------------------------------------------------

async def get_volume() -> Dict[str, Any]:
    """Get current system volume level."""
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        
        def _get_volume():
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            
            current_vol = volume.GetMasterVolumeLevelScalar()
            is_muted = volume.GetMute()
            
            return {
                "volume_percent": round(current_vol * 100),
                "is_muted": bool(is_muted)
            }
        
        return await asyncio.to_thread(_get_volume)
    except ImportError:
        return {"error": "pycaw not installed. Run: pip install pycaw"}
    except Exception as e:
        return {"error": str(e)}


async def set_volume(level: int) -> str:
    """Set system volume (0-100)."""
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        
        level = max(0, min(100, level))  # Clamp to 0-100
        
        def _set_volume():
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMasterVolumeLevelScalar(level / 100, None)
        
        await asyncio.to_thread(_set_volume)
        return f"🔊 Volume set to {level}%"
    except ImportError:
        return "❌ pycaw not installed. Run: pip install pycaw"
    except Exception as e:
        return f"❌ Failed to set volume: {e}"


async def mute_volume(mute: bool = True) -> str:
    """Mute or unmute system volume."""
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        
        def _mute():
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            volume.SetMute(1 if mute else 0, None)
        
        await asyncio.to_thread(_mute)
        return "🔇 Volume muted" if mute else "🔊 Volume unmuted"
    except ImportError:
        return "❌ pycaw not installed. Run: pip install pycaw"
    except Exception as e:
        return f"❌ Failed to mute: {e}"


async def adjust_volume(delta: int) -> str:
    """Adjust volume up or down by delta percent."""
    try:
        current = await get_volume()
        if "error" in current:
            return current["error"]
        
        new_level = max(0, min(100, current["volume_percent"] + delta))
        return await set_volume(new_level)
    except Exception as e:
        return f"❌ Volume adjustment failed: {e}"


# ---------------------------------------------------------------------
# BRIGHTNESS CONTROL
# ---------------------------------------------------------------------

async def get_brightness() -> Dict[str, Any]:
    """Get current screen brightness level."""
    try:
        import wmi
        
        def _get_brightness():
            c = wmi.WMI(namespace='wmi')
            brightness_info = c.WmiMonitorBrightness()[0]
            return {
                "current_brightness": brightness_info.CurrentBrightness,
                "levels": list(brightness_info.Level)
            }
        
        return await asyncio.to_thread(_get_brightness)
    except ImportError:
        return {"error": "wmi not installed. Run: pip install wmi"}
    except IndexError:
        return {"error": "No monitor brightness control available (desktop monitor?)"}
    except Exception as e:
        return {"error": str(e)}


async def set_brightness(level: int) -> str:
    """Set screen brightness (0-100)."""
    try:
        import wmi
        
        level = max(0, min(100, level))
        
        def _set_brightness():
            c = wmi.WMI(namespace='wmi')
            methods = c.WmiMonitorBrightnessMethods()[0]
            methods.WmiSetBrightness(level, 0)
        
        await asyncio.to_thread(_set_brightness)
        return f"🔆 Brightness set to {level}%"
    except ImportError:
        return "❌ wmi not installed. Run: pip install wmi"
    except IndexError:
        return "❌ Brightness control not available (desktop monitor?)"
    except Exception as e:
        return f"❌ Failed to set brightness: {e}"


# ---------------------------------------------------------------------
# SCREEN READER TOOLS
# ---------------------------------------------------------------------

async def read_screen_text() -> str:
    """
    Capture and OCR the entire screen to read text.
    Requires: pytesseract, Pillow, pyautogui
    """
    try:
        import pyautogui
        from PIL import Image
        import pytesseract
        
        def _capture_and_read():
            # Capture screenshot
            screenshot = pyautogui.screenshot()
            
            # OCR the image
            text = pytesseract.image_to_string(screenshot)
            return text.strip()
        
        text = await asyncio.to_thread(_capture_and_read)
        
        if not text:
            return "📖 No text detected on screen."
        
        # Limit response length
        if len(text) > 2000:
            text = text[:2000] + "... (truncated)"
        
        return f"📖 Screen Text:\n{text}"
    except ImportError as ie:
        missing = str(ie).split("'")[1] if "'" in str(ie) else "unknown"
        return f"❌ Missing dependency: {missing}. Install with pip."
    except Exception as e:
        return f"❌ Screen reading failed: {e}"


async def read_active_window_text() -> str:
    """
    Capture and OCR only the active/focused window.
    """
    try:
        import pyautogui
        from PIL import Image
        import pytesseract
        import pygetwindow as gw
        
        def _capture_window():
            # Get active window
            active = gw.getActiveWindow()
            if not active:
                return "No active window found."
            
            # Get window bounds
            left, top, width, height = active.left, active.top, active.width, active.height
            
            # Capture region
            screenshot = pyautogui.screenshot(region=(left, top, width, height))
            
            # OCR
            text = pytesseract.image_to_string(screenshot)
            return text.strip()
        
        text = await asyncio.to_thread(_capture_window)
        
        if not text or text == "No active window found.":
            return f"📖 {text if text else 'No text detected.'}"
        
        if len(text) > 2000:
            text = text[:2000] + "... (truncated)"
        
        return f"📖 Window Text:\n{text}"
    except ImportError as ie:
        return f"❌ Missing dependency. Install: pytesseract, pygetwindow, pyautogui"
    except Exception as e:
        return f"❌ Window reading failed: {e}"


async def get_selected_text() -> str:
    """
    Get currently selected/highlighted text using clipboard.
    Simulates Ctrl+C and reads clipboard.
    """
    try:
        import pyperclip
        import pyautogui
        import time
        
        def _get_selected():
            # Save current clipboard
            try:
                old_clipboard = pyperclip.paste()
            except:
                old_clipboard = ""
            
            # Clear clipboard
            pyperclip.copy("")
            
            # Simulate Ctrl+C to copy selection
            pyautogui.hotkey('ctrl', 'c')
            time.sleep(0.2)  # Wait for clipboard
            
            # Get new clipboard content
            try:
                selected = pyperclip.paste()
            except:
                selected = ""
            
            # Restore old clipboard if nothing was selected
            if not selected and old_clipboard:
                pyperclip.copy(old_clipboard)
            
            return selected
        
        text = await asyncio.to_thread(_get_selected)
        
        if not text:
            return "📋 No text currently selected."
        
        return f"📋 Selected Text:\n{text}"
    except ImportError:
        return "❌ pyperclip not installed. Run: pip install pyperclip"
    except Exception as e:
        return f"❌ Failed to get selected text: {e}"


async def get_clipboard_text() -> str:
    """Get current clipboard content."""
    try:
        import pyperclip
        
        text = await asyncio.to_thread(pyperclip.paste)
        
        if not text:
            return "📋 Clipboard is empty."
        
        if len(text) > 1000:
            text = text[:1000] + "... (truncated)"
        
        return f"📋 Clipboard:\n{text}"
    except ImportError:
        return "❌ pyperclip not installed. Run: pip install pyperclip"
    except Exception as e:
        return f"❌ Clipboard read failed: {e}"


async def set_clipboard_text(text: str) -> str:
    """Set clipboard content."""
    try:
        import pyperclip
        
        await asyncio.to_thread(pyperclip.copy, text)
        return "📋 Text copied to clipboard."
    except ImportError:
        return "❌ pyperclip not installed. Run: pip install pyperclip"
    except Exception as e:
        return f"❌ Clipboard write failed: {e}"


# ---------------------------------------------------------------------
# NETWORK TOOLS
# ---------------------------------------------------------------------

async def get_network_details() -> Dict[str, Any]:
    """Get comprehensive network information."""
    try:
        # Get hostname and IP
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        
        # Get all interfaces
        interfaces = []
        for iface, addrs in psutil.net_if_addrs().items():
            iface_info = {"name": iface, "addresses": []}
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    iface_info["addresses"].append({
                        "type": "IPv4",
                        "address": addr.address,
                        "netmask": addr.netmask
                    })
            if iface_info["addresses"]:
                interfaces.append(iface_info)
        
        # Network stats
        stats = psutil.net_io_counters()
        
        # Connection test
        try:
            socket.create_connection(("8.8.8.8", 53), timeout=3)
            internet = "Connected"
        except:
            internet = "Disconnected"
        
        return {
            "hostname": hostname,
            "local_ip": local_ip,
            "internet_status": internet,
            "interfaces": interfaces,
            "stats": {
                "bytes_sent_mb": round(stats.bytes_sent / (1024**2), 2),
                "bytes_recv_mb": round(stats.bytes_recv / (1024**2), 2),
                "packets_sent": stats.packets_sent,
                "packets_recv": stats.packets_recv
            }
        }
    except Exception as e:
        return {"error": str(e)}


async def get_public_ip() -> str:
    """Get public IP address."""
    try:
        import requests
        
        def _get_ip():
            resp = requests.get("https://api.ipify.org?format=json", timeout=5)
            return resp.json().get("ip", "Unknown")
        
        ip = await asyncio.to_thread(_get_ip)
        return f"🌐 Public IP: {ip}"
    except ImportError:
        return "❌ requests not installed"
    except Exception as e:
        return f"❌ Failed to get public IP: {e}"
