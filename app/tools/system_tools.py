"""
JARVIS - System Control Tools
Full system monitoring, volume, brightness, screen reading tools
Registered as LiveKit function tools
"""

from livekit.agents import function_tool
import logging
import asyncio
import json

logger = logging.getLogger(__name__)

# Import system service functions
try:
    from app.services.system import (
        get_system_report,
        get_cpu_detailed,
        get_memory_detailed,
        get_disk_partitions,
        get_running_processes,
        get_volume,
        set_volume,
        mute_volume,
        adjust_volume,
        get_brightness,
        set_brightness,
        read_screen_text,
        read_active_window_text,
        get_selected_text,
        get_clipboard_text,
        set_clipboard_text,
        get_network_details,
        get_public_ip
    )
    SYSTEM_AVAILABLE = True
    logger.info("✅ System services loaded.")
except ImportError as e:
    logger.error(f"System services import failed: {e}")
    SYSTEM_AVAILABLE = False


# ---------------------------------------------------------------------
# SYSTEM MONITORING TOOLS
# ---------------------------------------------------------------------

@function_tool(description="Get comprehensive system status including CPU, RAM, disk, battery, and network.")
async def get_system_status() -> str:
    """Returns full system report with CPU, RAM, disk, battery, and network status."""
    try:
        report = await asyncio.to_thread(get_system_report)
        if "error" in report:
            return f"❌ Error: {report['error']}"
        
        # Format a nice summary
        cpu = report.get("cpu", {})
        mem = report.get("memory", {})
        disk = report.get("disk", {})
        bat = report.get("battery", {})
        net = report.get("network", {})
        
        summary = f"""📊 **System Status**
        
🖥️ **CPU**: {cpu.get('usage_percent', 'N/A')}% ({cpu.get('cores', 'N/A')} cores @ {cpu.get('frequency_ghz', 'N/A')} GHz)
🧠 **RAM**: {mem.get('details', 'N/A')}
💾 **Disk**: {disk.get('details', 'N/A')}
🔋 **Battery**: {bat.get('percent', 'N/A')}% - {bat.get('status', 'N/A')} ({bat.get('time_left', 'N/A')})
🌐 **Network**: {net.get('internet_status', 'N/A')}"""
        
        return summary
    except Exception as e:
        return f"❌ System status failed: {e}"


@function_tool(description="Get detailed CPU usage information including per-core stats.")
async def get_cpu_info() -> str:
    """Returns detailed CPU usage per core."""
    try:
        info = await asyncio.to_thread(get_cpu_detailed)
        if "error" in info:
            return f"❌ Error: {info['error']}"
        
        cores_str = ", ".join([f"{p}%" for p in info.get('per_core_percent', [])])
        return f"""🖥️ **CPU Details**
Overall: {info.get('overall_percent', 'N/A')}%
Cores ({info.get('core_count', 'N/A')}): {cores_str}
User Time: {info.get('user_time', 'N/A')}s
System Time: {info.get('system_time', 'N/A')}s"""
    except Exception as e:
        return f"❌ CPU info failed: {e}"


@function_tool(description="Get detailed memory/RAM usage including swap.")
async def get_memory_info() -> str:
    """Returns detailed RAM and swap memory usage."""
    try:
        info = await asyncio.to_thread(get_memory_detailed)
        if "error" in info:
            return f"❌ Error: {info['error']}"
        
        ram = info.get('ram', {})
        swap = info.get('swap', {})
        
        return f"""🧠 **Memory Details**
RAM: {ram.get('used_gb', 'N/A')}GB / {ram.get('total_gb', 'N/A')}GB ({ram.get('usage_percent', 'N/A')}%)
Available: {ram.get('available_gb', 'N/A')}GB
Swap: {swap.get('used_gb', 'N/A')}GB / {swap.get('total_gb', 'N/A')}GB ({swap.get('usage_percent', 'N/A')}%)"""
    except Exception as e:
        return f"❌ Memory info failed: {e}"


@function_tool(description="Get battery status including percentage and time remaining.")
async def get_battery_status() -> str:
    """Returns current battery status, percentage, and time remaining."""
    try:
        report = await asyncio.to_thread(get_system_report)
        bat = report.get("battery", {})
        
        if bat.get("status") == "No Battery":
            return "🔌 No battery detected (desktop PC)."
        
        return f"""🔋 **Battery Status**
Charge: {bat.get('percent', 'N/A')}%
Status: {bat.get('status', 'N/A')}
Time Remaining: {bat.get('time_left', 'N/A')}"""
    except Exception as e:
        return f"❌ Battery info failed: {e}"


@function_tool(description="Get list of disk partitions and their usage.")
async def get_disk_info() -> str:
    """Returns all disk partitions with usage details."""
    try:
        partitions = await asyncio.to_thread(get_disk_partitions)
        if partitions and "error" in partitions[0]:
            return f"❌ Error: {partitions[0]['error']}"
        
        result = "💾 **Disk Partitions**\n"
        for p in partitions:
            result += f"\n{p.get('device', 'N/A')}: {p.get('used_gb', 'N/A')}GB / {p.get('total_gb', 'N/A')}GB ({p.get('usage_percent', 'N/A')}%)"
        
        return result
    except Exception as e:
        return f"❌ Disk info failed: {e}"


@function_tool(description="Get top running processes by memory usage.")
async def get_top_processes(limit: int = 5) -> str:
    """Returns top processes sorted by memory usage."""
    try:
        procs = await asyncio.to_thread(get_running_processes, limit)
        if procs and "error" in procs[0]:
            return f"❌ Error: {procs[0]['error']}"
        
        result = f"📋 **Top {limit} Processes (by memory)**\n"
        for p in procs:
            result += f"\n• {p.get('name', 'N/A')} - RAM: {p.get('memory_percent', 'N/A')}%, CPU: {p.get('cpu_percent', 'N/A')}%"
        
        return result
    except Exception as e:
        return f"❌ Process list failed: {e}"


# ---------------------------------------------------------------------
# VOLUME CONTROL TOOLS
# ---------------------------------------------------------------------

@function_tool(description="Get current system volume level.")
async def get_volume_level() -> str:
    """Returns current volume percentage and mute status."""
    try:
        vol = await get_volume()
        if "error" in vol:
            return f"❌ {vol['error']}"
        
        mute_status = "🔇 Muted" if vol.get('is_muted') else "🔊 Not muted"
        return f"🔊 Volume: {vol.get('volume_percent', 'N/A')}% ({mute_status})"
    except Exception as e:
        return f"❌ Volume check failed: {e}"


@function_tool(description="Set system volume to a specific level (0-100).")
async def set_volume_level(level: int) -> str:
    """Sets volume to specified percentage (0-100)."""
    try:
        return await set_volume(level)
    except Exception as e:
        return f"❌ Set volume failed: {e}"


@function_tool(description="Toggle mute on/off for system volume.")
async def toggle_mute(mute: bool = True) -> str:
    """Mutes (True) or unmutes (False) system volume."""
    try:
        return await mute_volume(mute)
    except Exception as e:
        return f"❌ Mute toggle failed: {e}"


@function_tool(description="Increase or decrease volume by a specified amount.")
async def adjust_volume_level(change: int) -> str:
    """Adjusts volume up (positive) or down (negative) by percentage."""
    try:
        return await adjust_volume(change)
    except Exception as e:
        return f"❌ Volume adjust failed: {e}"


# ---------------------------------------------------------------------
# BRIGHTNESS CONTROL TOOLS
# ---------------------------------------------------------------------

@function_tool(description="Get current screen brightness level.")
async def get_brightness_level() -> str:
    """Returns current screen brightness percentage."""
    try:
        bright = await get_brightness()
        if "error" in bright:
            return f"❌ {bright['error']}"
        
        return f"🔆 Brightness: {bright.get('current_brightness', 'N/A')}%"
    except Exception as e:
        return f"❌ Brightness check failed: {e}"


@function_tool(description="Set screen brightness to a specific level (0-100).")
async def set_brightness_level(level: int) -> str:
    """Sets screen brightness to specified percentage (0-100)."""
    try:
        return await set_brightness(level)
    except Exception as e:
        return f"❌ Set brightness failed: {e}"


# ---------------------------------------------------------------------
# SCREEN READER TOOLS
# ---------------------------------------------------------------------

@function_tool(description="Read all text visible on the screen using OCR.")
async def read_screen() -> str:
    """Captures screenshot and uses OCR to read all visible text."""
    try:
        return await read_screen_text()
    except Exception as e:
        return f"❌ Screen reading failed: {e}"


@function_tool(description="Read text from the currently active window.")
async def read_window() -> str:
    """Captures the active window and reads text using OCR."""
    try:
        return await read_active_window_text()
    except Exception as e:
        return f"❌ Window reading failed: {e}"


@function_tool(description="Get currently selected/highlighted text.")
async def get_selection() -> str:
    """Gets the currently selected text by simulating Ctrl+C."""
    try:
        return await get_selected_text()
    except Exception as e:
        return f"❌ Selection failed: {e}"


@function_tool(description="Read clipboard contents.")
async def read_clipboard() -> str:
    """Returns current clipboard text content."""
    try:
        return await get_clipboard_text()
    except Exception as e:
        return f"❌ Clipboard read failed: {e}"


@function_tool(description="Copy text to clipboard.")
async def write_clipboard(text: str) -> str:
    """Copies specified text to system clipboard."""
    try:
        return await set_clipboard_text(text)
    except Exception as e:
        return f"❌ Clipboard write failed: {e}"


# ---------------------------------------------------------------------
# NETWORK TOOLS
# ---------------------------------------------------------------------

@function_tool(description="Get detailed network information including IP addresses.")
async def get_network_info() -> str:
    """Returns network details including interfaces and stats."""
    try:
        info = await get_network_details()
        if "error" in info:
            return f"❌ {info['error']}"
        
        result = f"""🌐 **Network Info**
Hostname: {info.get('hostname', 'N/A')}
Local IP: {info.get('local_ip', 'N/A')}
Internet: {info.get('internet_status', 'N/A')}
Data Sent: {info.get('stats', {}).get('bytes_sent_mb', 'N/A')} MB
Data Received: {info.get('stats', {}).get('bytes_recv_mb', 'N/A')} MB"""
        
        return result
    except Exception as e:
        return f"❌ Network info failed: {e}"


@function_tool(description="Get public/external IP address.")
async def get_my_ip() -> str:
    """Returns the public IP address of this computer."""
    try:
        return await get_public_ip()
    except Exception as e:
        return f"❌ IP lookup failed: {e}"


# ---------------------------------------------------------------------
# COLLECT ALL TOOLS
# ---------------------------------------------------------------------

all_system_tools = []

if SYSTEM_AVAILABLE:
    all_system_tools = [
        # Monitoring
        get_system_status,
        get_cpu_info,
        get_memory_info,
        get_battery_status,
        get_disk_info,
        get_top_processes,
        # Volume
        get_volume_level,
        set_volume_level,
        toggle_mute,
        adjust_volume_level,
        # Brightness
        get_brightness_level,
        set_brightness_level,
        # Screen reader
        read_screen,
        read_window,
        get_selection,
        read_clipboard,
        write_clipboard,
        # Network
        get_network_info,
        get_my_ip,
    ]
    logger.info(f"✅ System tools loaded: {len(all_system_tools)}")
