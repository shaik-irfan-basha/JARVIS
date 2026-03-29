"""
File Control - File Indexing and Management System
Universal English Support
"""

import os
import re
import subprocess
import sys
import logging
import time
import json
from pathlib import Path
import asyncio
from asyncio import Lock
from fuzzywuzzy import process
from langchain.tools import tool

# Attempting to import pygetwindow for window control
try:
    import pygetwindow as gw
except ImportError:
    gw = None

# Configure system output for UTF-8 encoding
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

# Setting up logging system
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# --- CONFIGURATION ---
USER_HOME = Path.home()
PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DIRECTORIES = [
    "C:/",
    "D:/",
    str(USER_HOME / "Documents"),
    str(USER_HOME / "Desktop"),
    str(USER_HOME / "Downloads"),
    str(USER_HOME / "Videos"),
    str(USER_HOME / "Pictures"),
    str(USER_HOME / "Music"),
]
CACHE_FILE_PATH = str(OUTPUT_DIR / "file_index.json")
FUZZY_MATCH_THRESHOLD = 70
WINDOW_FOCUS_TIMEOUT = 5
EXECUTABLE_BLACKLIST = {".exe", ".bat", ".vbs", ".ps1", ".sh", ".cmd", ".msi"}

# --- WINDOW UTILITY FUNCTIONS ---

def find_and_focus_window(title_keyword: str) -> bool:
    """Finds and focuses a window matching the given keyword."""
    if not gw:
        return False
    title_keyword = title_keyword.lower().strip()
    try:
        all_windows = gw.getAllWindows()
    except Exception as e:
        logger.error(f"Error getting windows: {e}")
        return False

    for window in all_windows:
        try:
            if title_keyword in window.title.lower():
                if window.isMinimized:
                    window.restore()
                window.activate()
                logger.info(f"🪟 Window already open. Focused: {window.title}")
                return True
        except Exception as e:
            logger.warning(f"Error activating window: {e}")
            continue
    return False

async def await_and_focus_window(title_keyword: str) -> bool:
    """Waits for a window to appear (up to timeout) and focuses it."""
    if not gw:
        logger.warning("⚠ pygetwindow library not installed. Window focus not possible.")
        return False

    title_keyword = title_keyword.lower().strip()
    start_time = time.time()
    logger.info(f"⏳ Waiting {WINDOW_FOCUS_TIMEOUT}s for window '{title_keyword}'...")
    
    while time.time() - start_time < WINDOW_FOCUS_TIMEOUT:
        if find_and_focus_window(title_keyword):
            logger.info(f"🎯 Window opened and focused.")
            return True
        await asyncio.sleep(0.5)

    logger.warning(f"⚠ Window '{title_keyword}' did not appear within {WINDOW_FOCUS_TIMEOUT}s.")
    return False

# --- FILE INDEX MANAGER CLASS ---

class FileIndexManager:
    """
    Handles file indexing, caching, searching, and file opening.
    """
    def __init__(self, base_dirs=DEFAULT_DIRECTORIES, cache_path=CACHE_FILE_PATH):
        self.base_dirs = base_dirs
        self.cache_path = cache_path
        self.file_index = {}
        self.index_lock = Lock()
        self._index_age = None
        self._max_cache_age = 3600  # 1 hour in seconds
        logger.info(f"🗂️ File Manager initialized. Index directories: {base_dirs}")

    def _build_index_sync(self):
        """(Blocking) Scans directories and builds the index."""
        file_index = {}
        logger.info(f"📂 Starting file indexing from directories: {self.base_dirs}...")
        
        for base_dir in self.base_dirs:
            if not os.path.isdir(base_dir):
                logger.warning(f"⚠️ Directory not found: {base_dir}. Skipping.")
                continue
            try:
                for root, dirs, files in os.walk(base_dir):
                    for file in files:
                        try:
                            file_path = os.path.join(root, file)
                            file_index[file.lower()] = file_path
                        except Exception as e:
                            logger.warning(f"Could not process file {file} in {root}: {e}")
                            continue
            except PermissionError:
                logger.warning(f"🔒 Permission denied accessing '{base_dir}'. Skipping.")
            except Exception as e:
                logger.error(f"❌ Error indexing '{base_dir}': {e}")
        
        logger.info(f"✅ Total {len(file_index)} files indexed.")
        return file_index

    def _load_index_from_disk(self):
        """(Blocking) Loads index from cache file."""
        logger.info(f"💾 Loading disk cache from {self.cache_path}...")
        with open(self.cache_path, 'r', encoding='utf-8') as f:
            return json.load(f)

    def _save_index_to_disk(self):
        """(Blocking) Saves index to cache file."""
        logger.info(f"💾 Saving index to {self.cache_path}...")
        with open(self.cache_path, 'w', encoding='utf-8') as f:
            json.dump(self.file_index, f, indent=2, ensure_ascii=False)

    async def _build_and_save_index(self):
        """(Async) Builds index and saves to memory and disk."""
        self.file_index = await asyncio.to_thread(self._build_index_sync)
        if self.file_index:
            await asyncio.to_thread(self._save_index_to_disk)
    
    async def get_or_build_index(self):
        """(Async) Loads index from cache or builds a new one if needed."""
        async with self.index_lock:
            if self.file_index and self._index_age and (time.time() - self._index_age < self._max_cache_age):
                logger.info("ℹ️ Using index from memory cache.")
                return self.file_index

            try:
                if os.path.exists(self.cache_path):
                    cache_stat = os.stat(self.cache_path)
                    self._index_age = cache_stat.st_mtime
                    
                    if (time.time() - self._index_age < self._max_cache_age):
                        logger.info("ℹ️ Loading index from disk cache...")
                        self.file_index = await asyncio.to_thread(self._load_index_from_disk)
                        return self.file_index
                    else:
                        logger.info("ℹ️ Disk cache is stale. Re-indexing required.")
                else:
                    logger.info("ℹ️ Cache file not found. Indexing required.")
            
            except Exception as e:
                logger.error(f"❌ Error reading cache file: {e}. Re-indexing.")

            logger.info("🔄 Building new file index...")
            await self._build_and_save_index()
            self._index_age = time.time()
            return self.file_index

    async def search_file(self, query, index):
        """Searches for a file matching the query in the index."""
        choices = list(index.keys())
        if not choices:
            logger.warning("⚠ No files in index to match against.")
            return None

        best_match, score = await asyncio.to_thread(process.extractOne, query, choices)
        logger.info(f"🔍 Matched '{best_match}' for query '{query}' (Score: {score})")
        
        if score > FUZZY_MATCH_THRESHOLD:
            return {"name": best_match, "path": index[best_match]}
        return None

    async def open_file_os(self, item):
        """Opens the given file in the system (with blacklist check)."""
        try:
            path = item['path']
            _, ext = os.path.splitext(path)
            
            # Security check
            if ext.lower() in EXECUTABLE_BLACKLIST:
                logger.warning(f"🛡️ Unsafe file type blocked: {path}")
                return f"❌ Operation cancelled. Opening '{ext}' files is not safe."
                
            logger.info(f"📂 Opening file: {path}")
            
            if os.name == 'nt':
                await asyncio.to_thread(os.startfile, path)
            elif sys.platform == 'darwin':
                await asyncio.create_subprocess_shell(f'open "{path}"')
            else:
                await asyncio.create_subprocess_shell(f'xdg-open "{path}"')
            
            await await_and_focus_window(item["name"]) 
            return f"✅ File opened successfully: {item['name']}"
        except Exception as e:
            logger.error(f"❌ Error opening file '{item['path']}': {e}")
            return f"❌ Failed to open file. Reason: {e}"

    async def handle_play_request(self, name: str) -> str:
        """Full logic to handle a user's play request."""
        command = name.strip()
        
        if os.path.isfile(command):
            abs_path = os.path.abspath(command)

            # Allow access to any file if it exists
            # if not allowed:
            #     logger.warning(f"Access denied to file outside allowed directories: {command}")
            #     return "❌ Access to this file is not permitted."
            
            logger.info(f"ℹ️ Provided name is a direct file path: {command}")

            item = {"name": os.path.basename(command), "path": command}
            if find_and_focus_window(item["name"]):
                return f"✅ File already open. Window focused: {item['name']}"
            return await self.open_file_os(item)

        try:
            index = await self.get_or_build_index()
        except Exception as e:
            logger.error(f"❌ Critical error getting file index: {e}")
            return f"❌ Error loading file index: {e}"

        if not index:
            return "❌ File index is empty."

        item = await self.search_file(command, index)
        if not item:
            logger.warning(f"❌ File with name '{command}' not found.")
            return f"❌ Sorry, file named '{command}' could not be found."

        if find_and_focus_window(item["name"]):
            return f"✅ File already open. Window focused: {item['name']}"
        
        return await self.open_file_os(item)

    async def refresh_index(self) -> str:
        """Force-refreshes the file index."""
        logger.info("🔄 Refreshing file index on user request...")
        async with self.index_lock:
            await self._build_and_save_index()
            self._index_age = time.time()
        return "✅ File index refreshed successfully."

# --- LANGCHAIN TOOLS ---

file_manager = FileIndexManager(base_dirs=DEFAULT_DIRECTORIES, cache_path=CACHE_FILE_PATH)

@tool
async def Play_file(name: str) -> str:
    """
    Searches for and opens a file by name in configured directories.
    Supports fuzzy search and direct file paths.

    Use this tool when user wants to open a video, PDF, document, image, etc.
    Example prompts:
    - "Open my_resume.pdf from D drive"
    - "Show D:/Vacation photos/beach.jpg"
    - "Play movie.mp4"
    - "Open 'report' on my desktop"
    """
    return await file_manager.handle_play_request(name)

@tool
async def refresh_file_index() -> str:
    """
    Re-scans the file system and refreshes the file index.
    Use this when user says they added new files or if files are not being found.
    Example prompts: "Refresh file index", "Scan for new files"
    """
    return await file_manager.refresh_index()

# --- TESTING ---
