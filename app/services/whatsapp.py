
import os
import time
import logging
import asyncio
from pathlib import Path
from typing import List, Optional, Dict

# Selenium Imports
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from webdriver_manager.chrome import ChromeDriverManager
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

logger = logging.getLogger(__name__)

class WhatsAppService:
    """
    Controls WhatsApp Web via Selenium.
    Maintains a persistent browser session.
    """
    def __init__(self, headless: bool = False):
        self.driver = None
        self.headless = headless
        self.data_dir = Path(os.getcwd()) / "data" / "whatsapp_profile"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
    def start(self) -> str:
        """Starts the Chrome browser with persistent profile."""
        if not SELENIUM_AVAILABLE:
            return "❌ Selenium not installed."

        if self.driver:
            return "✅ WhatsApp Service already running."

        try:
            options = Options()
            # User data dir for persistence (no need to scan QR every time)
            options.add_argument(f"user-data-dir={self.data_dir}")
            
            if self.headless:
                options.add_argument("--headless=new")
                
            # Anti-detection
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option("useAutomationExtension", False)

            logger.info("🚀 Starting Chrome for WhatsApp...")
            service = Service(ChromeDriverManager().install())
            self.driver = webdriver.Chrome(service=service, options=options)
            
            # Open WhatsApp Web
            self.driver.get("https://web.whatsapp.com")
            logger.info("🌐 Navigated to web.whatsapp.com")
            
            return "✅ WhatsApp Service started. Please ensure you are logged in."
        except Exception as e:
            logger.error(f"Failed to start WhatsApp Service: {e}")
            return f"❌ Failed to start service: {e}"

    def stop(self):
        """Stops the browser."""
        if self.driver:
            self.driver.quit()
            self.driver = None
            logger.info("🛑 WhatsApp Service stopped.")
            
    def _wait_for_login(self, timeout=30) -> bool:
        """Waits for the main chat list to appear."""
        try:
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.ID, "pane-side"))
            )
            return True
        except:
            return False

    def _find_chat(self, contact_name: str) -> bool:
        """Searches and opens a chat."""
        try:
            # 1. New Chat Button or Search Box
            search_box = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[contenteditable='true'][data-tab='3']"))
            )
            
            # 2. Clear and Type
            search_box.clear()
            search_box.send_keys(contact_name)
            time.sleep(2) # Wait for results
            
            # 3. Press Enter to select first result
            search_box.send_keys(Keys.ENTER)
            time.sleep(1)
            return True
        except Exception as e:
            logger.error(f"Search failed for {contact_name}: {e}")
            return False

    def send_message(self, contact: str, message: str) -> str:
        """Sends a text message."""
        if not self.driver: return "❌ Service not running."
        
        try:
            if not self._find_chat(contact):
                return f"❌ Could not find contact: {contact}"
            
            # Type message
            msg_box = self.driver.find_element(By.CSS_SELECTOR, "div[contenteditable='true'][data-tab='10']")
            
            # Handle new lines
            for line in message.split('\n'):
                msg_box.send_keys(line)
                msg_box.send_keys(Keys.SHIFT, Keys.ENTER)
            
            msg_box.send_keys(Keys.ENTER)
            return f"✅ Sent message to {contact}."
        except Exception as e:
            return f"❌ Send failed: {e}"

    def read_unread(self, limit: int = 5) -> str:
        """Reads recent unread messages."""
        if not self.driver: return "❌ Service not running."
        
        try:
            # Look for unread badges in the side pane
            # This selector looks for the green badge with numbers
            unread_chats = self.driver.find_elements(By.CSS_SELECTOR, "span[aria-label*='unread']")
            
            if not unread_chats:
                return "📭 No unread messages found."

            report = []
            for i, chat in enumerate(unread_chats[:limit]):
                # Click to open
                chat.click()
                time.sleep(1)
                
                # Get Chat Name (Header)
                header = self.driver.find_element(By.CSS_SELECTOR, "header")
                name = header.find_element(By.CSS_SELECTOR, "span[title]").get_attribute("title")
                
                # Get Last Messages
                all_msgs = self.driver.find_elements(By.CSS_SELECTOR, "div.message-in")
                last_msgs = [m.text for m in all_msgs[-3:]] # Last 3
                
                report.append(f"📩 **{name}**:\n" + "\n".join(last_msgs))
            
            return "\n\n".join(report)
        except Exception as e:
            return f"❌ Error reading messages: {e}"

    def make_call(self, contact: str, video: bool = False) -> str:
        """Initiates an audio or video call."""
        if not self.driver: return "❌ Service not running."
        
        try:
            if not self._find_chat(contact):
                return f"❌ Could not find contact: {contact}"
            
            # Find Call Buttons
            # Video: title="Video call"
            # Audio: title="Voice call"
            title = "Video call" if video else "Voice call"
            btn = self.driver.find_element(By.CSS_SELECTOR, f"div[title='{title}']")
            btn.click()
            
            call_type = "Video" if video else "Voice"
            return f"📞 Calling {contact} ({call_type})..."
        except Exception as e:
            return f"❌ Call failed: {e}"

    def reply_last(self, text: str) -> str:
        """Replies to the currently open chat."""
        if not self.driver: return "❌ Service not running."
        
        try:
            msg_box = self.driver.find_element(By.CSS_SELECTOR, "div[contenteditable='true'][data-tab='10']")
            msg_box.send_keys(text)
            msg_box.send_keys(Keys.ENTER)
            return "✅ Reply sent."
        except Exception as e:
            return f"❌ Reply failed (Open a chat first): {e}"

# Singleton Instance
whatsapp = WhatsAppService()
