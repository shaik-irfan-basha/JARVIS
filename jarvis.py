#!/usr/bin/env python3
"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║                                                                               ║
║       ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗                                ║
║       ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝                                ║
║       ██║███████║██████╔╝██║   ██║██║███████╗                                ║
║  ██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║                                ║
║  ╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║                                ║
║   ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝                                ║
║                                                                               ║
║         Just A Rather Very Intelligent System                                 ║
║                                                                               ║
║         Created by Shaik Irfan Basha                                          ║
║         "At your service, Sir. Always."                                       ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝

JARVIS - The Ultimate AI Assistant
===================================

A real-time multimodal AI assistant with native audio understanding,
computer vision, and full system control capabilities.

Built with Google Gemini 2.0 Flash and LiveKit for zero-latency voice interactions.

Usage:
    python jarvis.py console    # Voice-based console mode (default)
    python jarvis.py gui        # Legacy HUD mode
    python jarvis.py setup      # Run API key setup wizard

"""

import sys
import os
import argparse
import logging
from pathlib import Path

# Add project root to path for imports
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

# Also add 'app' for backwards compatibility during migration
sys.path.insert(0, os.path.join(PROJECT_ROOT, "app"))


def get_env_path():
    """Get the path to .env file."""
    if getattr(sys, 'frozen', False):
        # Running as compiled exe
        return Path(sys.executable).parent / '.env'
    else:
        # Running as script
        return Path(PROJECT_ROOT) / '.env'


def check_setup_needed():
    """Check if first-run setup is needed."""
    env_path = get_env_path()
    
    if not env_path.exists():
        return True
    
    # Quick check for required keys
    from dotenv import load_dotenv
    load_dotenv(env_path)
    
    required = ["GOOGLE_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"]
    for key in required:
        if not os.getenv(key):
            return True
    
    return False


def run_setup_wizard():
    """Run the setup wizard for API key configuration."""
    print("\n🔧 First-run setup required. Launching configuration wizard...\n")
    try:
        from app.ui.setup_wizard import SetupWizard
        wizard = SetupWizard()
        success = wizard.run()
        if success:
            # Reload environment after setup
            from dotenv import load_dotenv
            load_dotenv(get_env_path(), override=True)
        return success
    except ImportError as e:
        print(f"⚠️ GUI not available: {e}")
        print("Please create a .env file manually with your API keys.")
        print("See .env.example for required keys.")
        return False
    except Exception as e:
        print(f"⚠️ Setup wizard error: {e}")
        return False


def setup_env():
    """Load environment variables from .env file."""
    from dotenv import load_dotenv
    load_dotenv(get_env_path())


def run_launcher():
    """Start JARVIS in launcher mode (default for exe) - uses HUD."""
    print("🖥️ Starting JARVIS HUD...")
    try:
        from app.ui.hud import launch_gui
        launch_gui()
    except ImportError as e:
        print(f"⚠️ HUD not available: {e}")
        print("Falling back to console mode...")
        run_console()


def run_console():
    """Start JARVIS in voice console mode."""
    from app.utils.logger import logger
    logger.info("🚀 Starting JARVIS in Console Mode...")
    
    # Use existing stable app imports
    from app.core import agent
    
    from livekit.agents import cli, WorkerOptions
    cli.run_app(WorkerOptions(entrypoint_fnc=agent.entrypoint))


def run_gui():
    """Start JARVIS in GUI/HUD mode."""
    from app.utils.logger import logger
    logger.info("🖥️ Starting JARVIS in GUI Mode (Iron Man HUD)...")
    
    # Use existing stable app imports
    from app.ui import hud
    hud.start_gui_standalone()


def print_banner():
    """Print the JARVIS startup banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════════╗
    ║   J.A.R.V.I.S - Just A Rather Very Intelligent System         ║
    ║   Created by Shaik Irfan Basha                                ║
    ╚═══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """Main entry point for JARVIS."""
    print_banner()
    
    parser = argparse.ArgumentParser(
        description="JARVIS - Your Personal AI Assistant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Modes:
  (default)    Text chat interface with voice mode option
  console      Voice-only console mode (requires mic)
  gui          Iron Man HUD interface
  setup        Configure API keys

Examples:
  jarvis.exe              Start text chat interface
  jarvis.exe console      Start voice console mode
  jarvis.exe gui          Start Iron Man HUD
  jarvis.exe setup        Configure API keys
        """
    )
    
    parser.add_argument(
        "mode", 
        choices=["launcher", "console", "gui", "setup"], 
        nargs="?", 
        default="launcher",
        help="Run mode: launcher (text chat), console (voice), gui (HUD), or setup"
    )
    
    args = parser.parse_args()
    
    # Handle setup mode
    if args.mode == "setup":
        run_setup_wizard()
        return
    
    # Check if setup is needed on first run
    if check_setup_needed():
        if not run_setup_wizard():
            print("\n❌ Setup cancelled or failed. Cannot start JARVIS without API keys.")
            print("   Run 'jarvis.exe setup' to configure API keys.")
            sys.exit(1)
    
    # Load environment
    setup_env()

    if args.mode == "gui":
        run_gui()
    elif args.mode == "console":
        run_console()
    else:
        run_launcher()


if __name__ == "__main__":
    main()

