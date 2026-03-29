"""
JARVIS - Network Tools
Features: WiFi Password Retrieval, Internet Speed Test
"""

from livekit.agents import function_tool
import logging
import asyncio
import subprocess
import re
import json

logger = logging.getLogger(__name__)

@function_tool(description="Get the password for a saved WiFi network.")
async def get_wifi_password(ssid: str = "") -> str:
    """
    Retrieves WiFi password. 
    If ssid is empty, lists available profiles.
    """
    try:
        if not ssid:
            # List profiles
            cmd = "netsh wlan show profiles"
            output = await asyncio.to_thread(subprocess.check_output, cmd, shell=True)
            output = output.decode("utf-8", errors="ignore")
            return f"📂 Saved WiFi Profiles:\n{output}"
        
        # Get password for specific SSID
        cmd = f'netsh wlan show profile name="{ssid}" key=clear'
        output = await asyncio.to_thread(subprocess.check_output, cmd, shell=True)
        output = output.decode("utf-8", errors="ignore")
        
        # Extract key content
        match = re.search(r"Key Content\s*:\s*(.*)", output)
        if match:
            password = match.group(1).strip()
            return f"🔑 WiFi Password for '{ssid}': {password}"
        else:
            return f"⚠️ Password not found/visible for '{ssid}'."
            
    except Exception as e:
        return f"❌ WiFi info failed: {e}"

@function_tool(description="Check internet connection speed.")
async def check_internet_speed() -> str:
    """Checks download/upload speed using speedtest-cli."""
    try:
        # Check if speedtest-cli is installed
        cmd = "speedtest-cli --simple"
        output = await asyncio.to_thread(subprocess.check_output, cmd, shell=True)
        return f"🚀 Internet Speed:\n{output.decode('utf-8')}"
    except FileNotFoundError:
        return "❌ 'speedtest-cli' not found. Run `pip install speedtest-cli`."
    except Exception as e:
        return f"❌ Speed test failed: {e}"
