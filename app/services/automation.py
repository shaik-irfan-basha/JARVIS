"""
Automation Service for JARVIS
Handles file/application opening and system commands
Universal English Support
"""

import os
import subprocess
import platform
from pathlib import Path
from typing import Dict, Optional
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AutomationService:
    """Handles system automation tasks"""
    
    def __init__(self, custom_logger=None):
        self.logger = custom_logger or logger
        self.system = platform.system()
        
        self.log_info(f"🤖 Automation Service initialized on {self.system}")
        
    def log_info(self, msg: str):
        """Log info message"""
        if self.logger:
            self.logger.info(msg)
        else:
            print(f"[INFO] {msg}")
            
    def log_error(self, msg: str):
        """Log error message"""
        if self.logger:
            self.logger.error(msg)
        else:
            print(f"[ERROR] {msg}")

    def open_application(self, app_name: str) -> Dict[str, any]:
        """
        Open an application by name using the system's command
        
        Args:
            app_name: Name of application to open
            
        Returns:
            Dict with success status and message
        """
        app_name_lower = app_name.lower().strip()
        
        # Application command mapping
        app_map = {
            "notepad": "notepad",
            "calculator": "calc",
            "chrome": "chrome",
            "vlc": "vlc",
            "command prompt": "cmd",
            "cmd": "cmd",
            "control panel": "control",
            "settings": "start ms-settings:",
            "paint": "mspaint",
            "vs code": "code",
            "vscode": "code",
            "code": "code",
            "postman": "PostMan",
            "microsoft edge": "msedge",
            "edge": "msedge",
            "word": "winword",
            "excel": "excel",
            "powerpoint": "powerpnt",
            "file explorer": "explorer",
            "explorer": "explorer",
            "task manager": "taskmgr",
            "taskmgr": "taskmgr",
            "snipping tool": "snippingtool",
            "mail": "start outlookmail:",
            "photos": "start ms-photos:",
            "camera": "start microsoft.windows.camera:",
            "store": "start ms-windows-store:",
            "maps": "start bingmaps:",
            "weather": "start bingweather:",
        }
        
        # Get the correct command
        app_command = app_map.get(app_name_lower, app_name_lower)
        
        try:
            self.log_info(f"🚀 Attempting to start: {app_command}")
            
            if self.system == "Windows":
                # Proper way to open apps on Windows
                subprocess.Popen(f'start "" "{app_command}"', shell=True)
            elif self.system == "Darwin":  # macOS
                subprocess.Popen(["open", "-a", app_command])
            else:  # Linux
                subprocess.Popen([app_command])
                
            return {
                'success': True,
                'message': f"✅ {app_name} opened successfully",
                'executable': app_command
            }
            
        except Exception as e:
            self.log_error(f"Failed to open {app_name}: {str(e)}")
            return {
                'success': False,
                'message': f"❌ {app_name} failed to open: {str(e)}",
                'error': str(e)
            }
        
    def close_application(self, app_name: str) -> Dict[str, any]:
        """
        Close an application by name
        
        Args:
            app_name: Name of application to close
            
        Returns:
            Dict with success status and message
        """
        try:
            app_name_clean = app_name.lower().replace(' ', '')
            process_name = f"{app_name_clean}.exe"
            
            self.log_info(f"🛑 Closing application: {process_name}")

            if self.system == "Windows":
                result = subprocess.run(
                    ["taskkill", "/f", "/im", process_name],
                    capture_output=True, 
                    text=True
                )
                
                if "SUCCESS" in result.stdout.upper():
                    return {
                        'success': True,
                        'message': f"✅ {app_name} closed successfully"
                    }
                else:
                    return {
                        'success': False,
                        'message': f"⚠️ {app_name} issue closing: {result.stdout.strip()}"
                    }

            elif self.system == "Darwin":  # macOS
                subprocess.run(["pkill", "-f", app_name])
                return {
                    'success': True,
                    'message': f"✅ {app_name} closed"
                }
            else:  # Linux
                subprocess.run(["pkill", app_name])
                return {
                    'success': True,
                    'message': f"✅ {app_name} closed"
                }

        except Exception as e:
            self.log_error(f"Failed to close {app_name}: {str(e)}")
            return {
                'success': False,
                'message': f"❌ {app_name} failed to close: {str(e)}",
                'error': str(e)
            }

    def open_file(self, file_path: str) -> Dict[str, any]:
        """
        Open a file with its default application
        
        Args:
            file_path: Path to file
            
        Returns:
            Dict with success status and message
        """
        try:
            # Clean the path
            path = Path(file_path.strip('"').strip("'"))
            
            if not path.exists():
                return {
                    'success': False,
                    'message': f"❌ File not found: {file_path}"
                }
            
            self.log_info(f"📂 Opening file: {path}")
            
            if self.system == "Windows":
                os.startfile(str(path))
            elif self.system == "Darwin":  # macOS
                subprocess.run(['open', str(path)])
            else:  # Linux
                subprocess.run(['xdg-open', str(path)])
                
            return {
                'success': True,
                'message': f"✅ File opened: {path.name}",
                'path': str(path)
            }
            
        except Exception as e:
            self.log_error(f"Failed to open file: {str(e)}")
            return {
                'success': False,
                'message': f"❌ Failed to open file: {str(e)}",
                'error': str(e)
            }

    def open_url(self, url: str) -> Dict[str, any]:
        """
        Open URL in default browser
        
        Args:
            url: URL to open
            
        Returns:
            Dict with success status and message
        """
        try:
            import webbrowser
            
            # Add protocol if missing
            if not url.startswith(('http://', 'https://')):
                url = f'https://{url}'
            
            self.log_info(f"🌐 Opening URL: {url}")
            webbrowser.open(url)
            
            return {
                'success': True,
                'message': f"✅ URL opened: {url}",
                'url': url
            }
            
        except Exception as e:
            self.log_error(f"Failed to open URL: {str(e)}")
            return {
                'success': False,
                'message': f"❌ Failed to open URL: {str(e)}",
                'error': str(e)
            }

    def open_folder(self, folder_path: str) -> Dict[str, any]:
        """
        Open a folder in file explorer
        
        Args:
            folder_path: Path to folder
            
        Returns:
            Dict with success status and message
        """
        try:
            path = Path(folder_path.strip('"').strip("'"))
            
            if not path.exists():
                return {
                    'success': False,
                    'message': f"❌ Folder not found: {folder_path}"
                }
            
            if not path.is_dir():
                return {
                    'success': False,
                    'message': f"❌ Not a folder: {folder_path}"
                }
            
            self.log_info(f"📁 Opening folder: {path}")
            
            if self.system == "Windows":
                subprocess.Popen(f'explorer "{path}"')
            elif self.system == "Darwin":
                subprocess.Popen(['open', str(path)])
            else:
                subprocess.Popen(['xdg-open', str(path)])
            
            return {
                'success': True,
                'message': f"✅ Folder opened: {path.name}",
                'path': str(path)
            }
            
        except Exception as e:
            self.log_error(f"Failed to open folder: {str(e)}")
            return {
                'success': False,
                'message': f"❌ Failed to open folder: {str(e)}",
                'error': str(e)
            }

    def execute_command(self, user_input: str) -> Dict[str, any]:
        """
        Main method to route automation commands
        
        Args:
            user_input: User command string
            
        Returns:
            Dict with success status and message
        """
        user_input_lower = user_input.lower()
        
        # Detect file paths (Windows style)
        if ':\\' in user_input or user_input.startswith('/'):
            import re
            path_match = re.search(r'["\']([^"\']+)["\']|([A-Z]:\\[^\s]+)', user_input, re.IGNORECASE)
            if path_match:
                file_path = path_match.group(1) or path_match.group(2)
                path_obj = Path(file_path)
                if path_obj.is_dir():
                    return self.open_folder(file_path)
                else:
                    return self.open_file(file_path)
        
        # Detect URLs
        if any(x in user_input_lower for x in ['www.', '.com', '.org', '.net', '.in', 'http']):
            import re
            url_match = re.search(r'(https?://[^\s]+|www\.[^\s]+|\S+\.(com|org|net|io|in))', user_input)
            if url_match:
                return self.open_url(url_match.group(0))
        
        # Detect application opening
        open_keywords = ['open', 'launch', 'start', 'run']
        if any(keyword in user_input_lower for keyword in open_keywords):
            for keyword in open_keywords:
                if keyword in user_input_lower:
                    app_name = user_input_lower.split(keyword, 1)[1].strip()
                    app_name = app_name.replace('the', '').strip()
                    return self.open_application(app_name)
                
        # Detect closing commands
        close_keywords = ['close', 'exit', 'terminate', 'shut', 'kill']
        if any(keyword in user_input_lower for keyword in close_keywords):
            for keyword in close_keywords:
                if keyword in user_input_lower:
                    app_name = user_input_lower.split(keyword, 1)[1].strip()
                    app_name = app_name.replace('the', '').strip()
                    return self.close_application(app_name)
        
        # Detect folder opening
        folder_keywords = ['folder', 'directory']
        if any(keyword in user_input_lower for keyword in folder_keywords):
            # Try to extract path
            import re
            path_match = re.search(r'["\']([^"\']+)["\']', user_input)
            if path_match:
                return self.open_folder(path_match.group(1))
        
        return {
            'success': False,
            'message': "❌ Automation command not understood"
        }


# --- Singleton instance ---
_automation_service = None

def get_automation_service(custom_logger=None) -> AutomationService:
    """Get or create the automation service singleton"""
    global _automation_service
    if _automation_service is None:
        _automation_service = AutomationService(custom_logger)
    return _automation_service
