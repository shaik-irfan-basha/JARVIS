
import os
import sys
import logging
import asyncio

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("VERIFIER")

sys.path.insert(0, os.getcwd())

def check_imports():
    logger.info("--- Checking Imports ---")
    modules = [
        "app.core.agent",
        "app.core.reasoning",
        "app.services.whatsapp",
        "app.services.automation",
        "app.utils.windows",
        "app.utils.documents",
        "app.utils.virtual_desktops",
        "app.tools.vision_tools",
    ]
    
    for mod in modules:
        try:
            __import__(mod)
            logger.info(f"✅ Import successful: {mod}")
        except Exception as e:
            logger.error(f"❌ Import failed: {mod} -> {e}")

def check_env():
    logger.info("--- Checking Environment ---")
    from dotenv import load_dotenv
    load_dotenv()
    
    required = ["GOOGLE_API_KEY", "LIVEKIT_URL", "LIVEKIT_API_KEY", "LIVEKIT_API_SECRET"]
    for var in required:
        val = os.getenv(var)
        if val:
            logger.info(f"✅ Env var found: {var}")
        else:
            logger.warning(f"⚠️ Env var missing: {var}")

async def check_tools():
    logger.info("--- Checking Tools Initialization ---")
    try:
        from app.core.reasoning import all_tools
        logger.info(f"✅ Loaded {len(all_tools)} tools in reasoning.py")
        
        for tool in all_tools:
            name = getattr(tool, "name", str(tool))
            logger.info(f"   - Tool: {name}")
            
    except Exception as e:
        logger.error(f"❌ Tool loading failed: {e}")

if __name__ == "__main__":
    check_env()
    check_imports()
    asyncio.run(check_tools())
