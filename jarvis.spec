# -*- mode: python ; coding: utf-8 -*-
# JARVIS PyInstaller Spec File
# Created for building a standalone executable

import sys
from pathlib import Path

block_cipher = None

# Get the project root directory
project_root = Path(SPECPATH)

# Data files to include
datas = [
    (str(project_root / 'app' / 'config.yaml'), 'app'),
    (str(project_root / '.env'), '.'),
    (str(project_root / '.env.example'), '.'),
]

# Check and add optional data directories
optional_data = [
    ('app/ui', 'app/ui'),
    ('app/data', 'app/data'),
]

for src, dst in optional_data:
    src_path = project_root / src
    if src_path.exists():
        datas.append((str(src_path), dst))

# Hidden imports that PyInstaller might miss
hiddenimports = [
    # Core
    'app',
    'app.core',
    'app.core.agent',
    'app.core.reasoning',
    'app.core.memory',
    'app.core.memory_store',
    'app.core.knowledge',
    'app.core.personality',
    'app.core.globals',
    
    # Services
    'app.services',
    'app.services.automation',
    'app.services.cloud',
    'app.services.image',
    'app.services.video',
    'app.services.system',
    'app.services.whatsapp',
    'app.services.mcp',
    
    # UI (PySide6-based HUD)
    'app.ui',
    'app.ui.hud',
    'PySide6',
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    
    # Tools
    'app.tools',
    'app.tools.search',
    'app.tools.weather',
    'app.tools.vision',
    'app.tools.vision_tools',
    'app.tools.system_tools',
    'app.tools.facts',
    'app.tools.media',
    'app.tools.network',
    'app.tools.whatsapp_tools',
    
    # Utils
    'app.utils',
    'app.utils.config',
    'app.utils.logger',
    'app.utils.files',
    'app.utils.windows',
    'app.utils.input',
    'app.utils.documents',
    'app.utils.virtual_desktops',
    
    # UI
    'app.ui',
    'app.ui.hud',
    
    # External dependencies
    'livekit',
    'livekit.agents',
    'livekit.plugins.google',
    'livekit.plugins.deepgram',
    'livekit.plugins.elevenlabs',
    'livekit.plugins.silero',
    'livekit.plugins.noise_cancellation',
    'google.generativeai',
    'supabase',
    'httpx',
    'dotenv',
    'yaml',
    'PIL',
    'cv2',
    'numpy',
    'pyautogui',
    'pyperclip',
    'keyboard',
    'mouse',
    'pygetwindow',
    'pyttsx3',
    'ultralytics',
    'face_recognition',
    'docx',
    'pptx',
    'pikepdf',
    'speedtest',
]

a = Analysis(
    ['jarvis.py'],
    pathex=[str(project_root)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'scipy',
        'pandas',
        'jupyter',
        'notebook',
        'pytest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='JARVIS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,  # Set to False for GUI-only mode
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='app/ui/assets/jarvis_icon.ico' if (project_root / 'app/ui/assets/jarvis_icon.ico').exists() else None,
)
