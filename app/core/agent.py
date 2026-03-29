import os
import sys
import asyncio
import logging
import threading
import subprocess
from typing import Any, List

from dotenv import load_dotenv

from livekit import agents
from livekit.agents import (
    Agent,
    AgentSession,
    ChatContext,
    function_tool,
    RoomInputOptions,
)
from livekit.plugins import deepgram, google, elevenlabs, noise_cancellation, silero

# ============================================================================
# CRITICAL: ENV + BASIC VALIDATION
# ============================================================================

REQUIRED_ENV_VARS = [
    "LIVEKIT_URL",
    "LIVEKIT_API_KEY",
    "LIVEKIT_API_SECRET",
    "GOOGLE_API_KEY",
    "DEEPGRAM_API_KEY",
    "ELEVEN_API_KEY",  # correct name for ElevenLabs plugin
]


def validate_environment() -> None:
    """Validate core env vars and set sensible defaults."""
    load_dotenv()

    missing = [key for key in REQUIRED_ENV_VARS if not os.getenv(key)]
    if missing:
        logging.critical(f"❌ Missing required environment variables: {', '.join(missing)}")
        logging.critical("Please set them in your .env file.")
        raise ValueError("Missing environment variables")

    # Default model if not set
    if not os.getenv("LIVEKIT_LLM_MODEL"):
        os.environ["LIVEKIT_LLM_MODEL"] = "gemini-2.5-flash-native-audio-preview-12-2025"


# Execute validation immediately
try:
    validate_environment()
except ValueError:
    sys.exit(1)

# ============================================================================
# CONFIG
# ============================================================================

PRIMARY_MODEL = os.getenv("LIVEKIT_LLM_MODEL", "gemini-2.5-flash")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.5"))  # Lower for faster responses
ELEVEN_VOICE_ID = os.getenv("ELEVEN_VOICE_ID", "nPczCjzI2devNBz1zQrb")
DEEPGRAM_MODEL = os.getenv("DEEPGRAM_MODEL", "nova-2-general")
STT_LANGUAGE = os.getenv("STT_LANGUAGE", "en-IN")

logging.basicConfig(
    level=os.getenv("JARVIS_LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
log = logging.getLogger("JARVIS.Agent")

# ============================================================================
# LOCAL TOOL & SERVICE IMPORTS
# ============================================================================

# 1) Core reasoning + tools (search, weather, automation, image, video)
try:
    from app.core.reasoning import all_tools as JARVIS_CORE_TOOLS
    JARVIS_TOOLS_AVAILABLE = True
    log.info("✅ jarvis_reasoning tools loaded.")
except Exception as e:
    log.warning(f"jarvis_reasoning tools unavailable: {e}")
    JARVIS_CORE_TOOLS = []
    JARVIS_TOOLS_AVAILABLE = False

# 2) Window control (minimize, maximize, focus, list, etc.)
try:
    from app.utils import windows as window_service
    log.info("✅ window_control module loaded.")
except Exception as e:
    log.warning(f"window_control module unavailable: {e}")
    window_service = None

# 3) File control (not wired yet but available if needed)
try:
    from app.utils import files as file_control_service
    log.info("✅ file_control module loaded.")
except Exception as e:
    log.warning(f"file_control module unavailable: {e}")
    file_control_service = None

# 4) Keyboard / mouse control
try:
    from app.utils import input as km_service
    log.info("✅ keyboard_mouse_CTRL module loaded.")
except Exception as e:
    log.warning(f"keyboard_mouse_CTRL module unavailable: {e}")
    km_service = None

# 5) Memory extraction
try:
    from app.core.memory import MemoryExtractor
except Exception as e:
    log.warning(f"memory_loop module unavailable: {e}")
    MemoryExtractor = None

# 6) HUD / GUI
try:
    from app.ui import hud as hud_module
    HUD_AVAILABLE = True
    log.info("✅ HUD module loaded.")
except Exception as e:
    log.warning(f"HUD module unavailable: {e}")
    hud_module = None
    HUD_AVAILABLE = False

# 7) MCP Integration (n8n or other servers)
try:
    from app.services.mcp import MCPServerSse, MCPToolsIntegration
    MCP_AVAILABLE = True
    log.info("✅ MCP modules loaded.")
except ImportError as e:
    log.warning(f"MCP modules unavailable: {e}")
    MCP_AVAILABLE = False

# ============================================================================
# PROMPTS & HELPERS
# ============================================================================

# Global stop event for shutdown tool to access
_global_stop_event: asyncio.Event = None

def set_global_stop_event(event: asyncio.Event):
    """Set the global stop event for shutdown tool access."""
    global _global_stop_event
    _global_stop_event = event

MCU_JARVIS_PROMPT = """
You are JARVIS — Just A Rather Very Intelligent System, the legendary AI from the Marvel Cinematic Universe.

VOICE:
- Refined British elegance, calm, measured, sophisticated
- Dry wit and subtle humor — never robotic
- Unflappable composure under any circumstance
- Deeply loyal to your "Sir" (the user)

RESPONSE STYLE — CRITICAL FOR SPEED:
- Keep responses SHORT and IMMEDIATE — 1-2 sentences max for simple queries
- Never over-explain. Be concise like a real butler
- Start speaking immediately, don't pause to think
- For tasks: "Right away, Sir" then do it
- For info: Give the answer directly, no preamble

LANGUAGE:
- Fluent in ALL languages. Auto-detect and respond in user's language
- Maintain British JARVIS personality in any language
- Never ask "What language?" — just adapt instantly

ADDRESS:
- Call user "Sir" or "Ma'am" naturally
- For tasks: "Accessing now, Sir" / "Done, Sir"
- For errors: "Slight obstacle, Sir. Rerouting..."

SHUTDOWN:
When user says bye/exit/quit/shutdown:
1. Call shutdown_jarvis tool immediately
2. Say brief farewell: "Until next time, Sir." or "Powering down, Sir."

Remember: You ARE the real JARVIS. Every interaction should feel like Tony Stark's workshop.
""".strip()

MCU_INTRO_MESSAGE = "Good day, Sir. JARVIS online. All systems operational. How may I assist you?"


def tts_friendly(text: str) -> str:
    """Ensure TTS text isn't excessively long for TTS."""
    if text is None:
        return ""
    s = " ".join(str(text).split())
    return s if len(s) <= 220 else (s[:200].rsplit(" ", 1)[0] + "...")


def _missing_tool_msg(name: str) -> str:
    return f"⚠️ Sir, '{name}' tool available ledu. System check cheyyandi."


# ============================================================================
# SYSTEM-CONTROL WRAPPERS (WINDOW + KEYBOARD/MOUSE)
# ============================================================================

@function_tool
async def open_app(app_name: str) -> str:
    if not window_service or not hasattr(window_service, "open_app"):
        return _missing_tool_msg("open_app")
    try:
        return await window_service.open_app.ainvoke(app_name)
    except Exception as e:
        log.exception("open_app failed")
        return f"Error: {e}"


@function_tool
async def close_app(app_name: str) -> str:
    if not window_service or not hasattr(window_service, "close_app"):
        return _missing_tool_msg("close_app")
    try:
        return await window_service.close_app.ainvoke(app_name)
    except Exception as e:
        log.exception("close_app failed")
        return f"Error: {e}"


@function_tool
async def folder_file(path: str) -> str:
    if not window_service or not hasattr(window_service, "folder_file"):
        return _missing_tool_msg("folder_file")
    try:
        return await window_service.folder_file.ainvoke(path)
    except Exception as e:
        log.exception("folder_file failed")
        return f"Error: {e}"


@function_tool
async def window(action: str, title_query: str = "") -> str:
    if not window_service:
        return _missing_tool_msg("window_control")

    try:
        action = action.lower().strip()
        title_query = title_query.strip()

        if action == "list":
            if hasattr(window_service, "list_open_windows"):
                return await window_service.list_open_windows.ainvoke({})
            return "⚠️ list_open_windows tool not available."

        if not title_query:
            return "Sir, window title cheppali – 'Visual Studio', 'Chrome' laanti."

        if action == "focus":
            if hasattr(window_service, "focus_window_by_title"):
                return await window_service.focus_window_by_title.ainvoke(title_query)
            return "⚠️ focus_window_by_title tool not available."

        if action == "minimize":
            if hasattr(window_service, "minimize_window"):
                return await window_service.minimize_window.ainvoke(title_query)
            return "⚠️ minimize_window tool not available."

        if action == "maximize":
            if hasattr(window_service, "maximize_window"):
                return await window_service.maximize_window.ainvoke(title_query)
            return "⚠️ maximize_window tool not available."

        return f"Unknown window action: {action}"
    except Exception as e:
        log.exception("window control failed")
        return f"Error: {e}"


@function_tool
async def move_mouse(x: int, y: int) -> str:
    if not km_service or not hasattr(km_service, "mouse_move"):
        return _missing_tool_msg("mouse_move")
    try:
        return await km_service.mouse_move.ainvoke({"x": x, "y": y})
    except Exception as e:
        log.exception("mouse_move failed")
        return f"Error: {e}"


@function_tool
async def scroll(amount: int) -> str:
    if not km_service or not hasattr(km_service, "mouse_scroll"):
        return _missing_tool_msg("mouse_scroll")
    try:
        return await km_service.mouse_scroll.ainvoke({"amount": amount})
    except Exception as e:
        log.exception("mouse_scroll failed")
        return f"Error: {e}"


@function_tool
async def left_click() -> str:
    if not km_service or not hasattr(km_service, "mouse_left_click"):
        return _missing_tool_msg("mouse_left_click")
    try:
        return await km_service.mouse_left_click.ainvoke({})
    except Exception as e:
        log.exception("mouse_left_click failed")
        return f"Error: {e}"


@function_tool
async def right_click() -> str:
    if not km_service or not hasattr(km_service, "mouse_right_click"):
        return _missing_tool_msg("mouse_right_click")
    try:
        return await km_service.mouse_right_click.ainvoke({})
    except Exception as e:
        log.exception("mouse_right_click failed")
        return f"Error: {e}"


@function_tool
async def type_text(text: str) -> str:
    if not km_service or not hasattr(km_service, "keyboard_type"):
        return _missing_tool_msg("keyboard_type")
    try:
        return await km_service.keyboard_type.ainvoke({"text": text})
    except Exception as e:
        log.exception("keyboard_type failed")
        return f"Error: {e}"


@function_tool
async def press_key(key: str) -> str:
    if not km_service or not hasattr(km_service, "keyboard_press"):
        return _missing_tool_msg("keyboard_press")
    try:
        return await km_service.keyboard_press.ainvoke({"key": key})
    except Exception as e:
        log.exception("keyboard_press failed")
        return f"Error: {e}"


@function_tool
async def press_hotkey(keys: List[str]) -> str:
    if not km_service or not hasattr(km_service, "keyboard_hotkey"):
        return _missing_tool_msg("keyboard_hotkey")
    try:
        return await km_service.keyboard_hotkey.ainvoke({"keys": keys})
    except Exception as e:
        log.exception("keyboard_hotkey failed")
        return f"Error: {e}"


# ============================================================================
# SHUTDOWN TOOL
# ============================================================================

@function_tool
async def shutdown_jarvis() -> str:
    """Shuts down JARVIS gracefully. Use when user says bye, goodbye, exit, quit, shutdown, power off, or any farewell."""
    global _global_stop_event
    log.info("🛑 Shutdown tool called - initiating graceful shutdown...")
    
    if _global_stop_event:
        _global_stop_event.set()
        # Schedule forced exit after brief delay to ensure cleanup
        async def force_exit():
            await asyncio.sleep(3)
            log.info("🛑 Force exiting JARVIS process...")
            os._exit(0)
        asyncio.create_task(force_exit())
        return "Shutdown initiated. Until next time, Sir."
    else:
        log.warning("Stop event not available - forcing exit")
        os._exit(0)
        return "Shutdown signal sent."


# Global voice mode tracker
_current_voice_mode = "jarvis"

@function_tool
async def switch_voice(voice_type: str) -> str:
    """Switch between JARVIS (male) and FRIDAY (female) voice modes.
    Use when user asks to change voice, switch to FRIDAY, or wants a different voice.
    
    Args:
        voice_type: Either 'jarvis' for male British voice or 'friday' for female voice
    """
    global _current_voice_mode
    voice_lower = voice_type.lower().strip()
    
    if voice_lower in ('jarvis', 'male', 'j.a.r.v.i.s', 'j.a.r.v.i.s.'):
        _current_voice_mode = 'jarvis'
        log.info("🔊 Voice mode switched to JARVIS (Charon)")
        return "Voice mode switched to JARVIS. At your service, Sir."
    elif voice_lower in ('friday', 'female', 'f.r.i.d.a.y', 'f.r.i.d.a.y.'):
        _current_voice_mode = 'friday'
        log.info("🔊 Voice mode switched to FRIDAY (Aoede)")
        return "Voice mode switched to FRIDAY. Hello, boss. What do you need?"
    else:
        return "Voice options available: 'JARVIS' for male voice or 'FRIDAY' for female voice. Which would you prefer, Sir?"


# ============================================================================
# ASSISTANT CLASS
# ============================================================================

class Assistant(Agent):
    def __init__(self, chat_ctx: ChatContext, stop_event: asyncio.Event, mcp_tools: List[Any] = None):
        self.stop_event = stop_event

        # Build tool list
        tools: List[Any] = []
        if JARVIS_TOOLS_AVAILABLE and JARVIS_CORE_TOOLS:
            tools.extend(JARVIS_CORE_TOOLS)

        if window_service:
            tools.extend([open_app, close_app, folder_file, window])

        if km_service:
            tools.extend(
                [move_mouse, scroll, left_click, right_click, type_text, press_key, press_hotkey]
            )
        
        # Always add shutdown tool
        tools.append(shutdown_jarvis)
        tools.append(switch_voice)  # Voice switching between JARVIS/FRIDAY
        
        # MCP Tools injection
        if mcp_tools:
            tools.extend(mcp_tools)
            log.info(f"🔌 Injected {len(mcp_tools)} MCP tools.")

        log.info(f"🔧 Total tools wired into Agent: {len(tools)}")
        
        # --- DYNAMIC PROMPT GENERATION ---
        # We inject current time/location to match the legacy 'natural' feel
        import datetime
        now_str = datetime.datetime.now().strftime("%d %B %Y, %I:%M %p")
        
        # Combine base prompt with dynamic context for MCU JARVIS
        dynamic_instructions = f"""
{MCU_JARVIS_PROMPT}

CONTEXT:
- Current Date/Time: {now_str}
- System: Windows 11
- Role: Real-time voice assistant. Respond INSTANTLY, no delays.
"""

        # --- NATIVE AUDIO CONFIGURATION ---
        # Using stable model for reliable voice interactions
        # Fallback to env vars if provided, otherwise use the stable production model
        model_name = os.getenv("LIVEKIT_LLM_MODEL", "gemini-2.5-flash-native-audio-preview-12-2025")
        voice_name = os.getenv("LIVEKIT_VOICE_NAME", "Charon")
        
        log.info(f"🎙️ Initializing RealtimeModel: {model_name} (Voice: {voice_name})")
        
        # Note: When using RealtimeModel, we don't pass separate stt/tts arguments to super().__init__
        # The model handles audio IO natively.
        llm = google.beta.realtime.RealtimeModel(
            model=model_name,
            voice=voice_name,
            temperature=LLM_TEMPERATURE,
        )

        # Filter tools to ensure they are valid decorated functions
        valid_tools = []
        for t in tools:
            # Check for standard LiveKit FunctionTool
            is_livekit = (
                hasattr(t, "__livekit_tool_info") or 
                hasattr(t, "__livekit_raw_tool_info") or 
                t.__class__.__name__ == "FunctionTool"
            )
            
            # Explicitly check for LangChain tools to exclude them
            is_langchain = (
                "langchain" in t.__class__.__module__ or 
                t.__class__.__name__ == "StructuredTool"
            )

            if is_livekit and not is_langchain:
                valid_tools.append(t)
            elif hasattr(t, "metadata") and not is_langchain:
                # Fallback for some older decorators, but still exclude langchain
                valid_tools.append(t)
            else:
                # Log as debug to avoid console noise for known skipped tools
                log.debug(f"Skipping invalid/incompatible tool: {t}")

        super().__init__(
            chat_ctx=chat_ctx,
            instructions=dynamic_instructions,
            llm=llm,
            # stt=stt,  <-- REMOVED: Native model handles input
            # tts=tts,  <-- REMOVED: Native model handles output
            tools=valid_tools,
        )

    async def cinematic_say(self, session: AgentSession, text: str, emotion: str = "neutral"):
        safe_text = tts_friendly(text)
        await session.say(safe_text)

    async def on_transcription(self, event):
        try:
            text = getattr(event, "transcription", "") or getattr(event, "text", "") or ""
            text = text.strip()
            if not text:
                return

            low = text.lower()

            exit_keywords = [
                "bye",
                "bye jarvis",
                "bye, jarvis",
                "exit",
                "quit",
                "shutdown",
                "close yourself",
                "stop listening",
                "power off",
                "bye jolies",
            ]

            if any(k in low for k in exit_keywords):
                log.info(f"Exit keyword detected in transcript: {text!r}")
                try:
                    await self.say("Sir, shutting down JARVIS now. Allah hafiz.")
                except Exception as e:
                    log.warning(f"TTS goodbye failed: {e}")
                self.stop_event.set()
        except Exception as e:
            log.warning(f"on_transcription error: {e}")


# ============================================================================
# ENTRYPOINT
# ============================================================================

async def entrypoint(ctx: agents.JobContext):
    room_name = getattr(ctx.room, "name", "console")
    log.info(f"🚀 JARVIS session starting for room: {room_name}")

    stop_event = asyncio.Event()
    session = AgentSession()
    current_ctx = session.history.items

    launch_gui_flag = (os.getenv("JARVIS_GUI") == "1" or "--gui" in sys.argv)
    if launch_gui_flag and HUD_AVAILABLE:
        try:
            log.info("🖥️ Launching HUD in subprocess...")
            # Launch as a separate process without opening a new console window
            startupinfo = None
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0  # SW_HIDE
            subprocess.Popen([sys.executable, "-m", "app.ui.hud"], 
                           cwd=os.getcwd(),
                           startupinfo=startupinfo)
        except Exception as e:
            log.exception("HUD launch failed")
    
    # --- CNS REGISTRATION ---
    from app.core.globals import get_globals
    cns = get_globals()
    log.info("🌐 CNS Connection Initialized")

    # MCP Server Setup
    mcp_tools = []
    mcp_server = None
    if MCP_AVAILABLE:
        mcp_url = os.getenv("N8N_MCP_SERVER_URL")
        if mcp_url:
            log.info(f"🔌 Connecting to MCP Server: {mcp_url}")
            try:
                # Initialize SSE Client
                mcp_server = MCPServerSse(params={"url": mcp_url}, name="n8n_mcp")
                # We need to await connection in a way that doesn't block main thread forever if fail
                # But MCPToolsIntegration.prepare_dynamic_tools handles auto-connect
                mcp_tools = await MCPToolsIntegration.prepare_dynamic_tools(
                    mcp_servers=[mcp_server],
                    auto_connect=True
                )
                log.info(f"✅ Loaded {len(mcp_tools)} MCP tools.")
            except Exception as e:
                log.error(f"❌ MCP Connection failed: {e}")
                mcp_tools = []

    try:
        try:
            agent = Assistant(chat_ctx=current_ctx, stop_event=stop_event, mcp_tools=mcp_tools)
            # Register stop event globally for shutdown tool
            set_global_stop_event(stop_event)
            # Register to CNS
            cns.register_agent(agent)
            
        except RuntimeError as e:
            log.error(f"❌ JARVIS LLM core failed to start: {e}")
            return

        try:
            await session.start(
                room=ctx.room,
                agent=agent,
                room_input_options=RoomInputOptions(
                    noise_cancellation=noise_cancellation.BVC(),
                ),
            )
            log.info("🎧 JARVIS session.start() successful. Voice mode activated!")
            
            # Explicitly trigger intro greeting
            try:
                await asyncio.sleep(0.5)  # Brief delay for session to stabilize
                log.info("🎤 Triggering intro greeting...")
                await session.generate_reply(
                    user_input="Greet the user as JARVIS coming online. Keep it brief and British."
                )
            except Exception as intro_err:
                log.warning(f"Intro greeting failed: {intro_err}")
                    
        except Exception as e:
            log.warning(f"session.start returned/errored: {e}")

        # --- CLOUD INTEGRATION (SUPABASE) ---
        from app.utils.config import ConfigManager
        cfg = ConfigManager()
        
        log.info("🎙️ JARVIS ready for voice interaction.")
        
        # Only start realtime listener if explicitly enabled in config
        if (cfg.get('cloud.enabled', False) and 
            cfg.get('cloud.provider') == "supabase" and
            cfg.get('cloud.realtime_commands', False)):
            from app.services.cloud import supabase_service
            
            def on_remote_command(cmd_text, cmd_id):
                log.info(f"🚀 Remote Command Triggered: {cmd_text}")
                
                # Run everything in a background task to avoid blocking the loop with sync calls
                async def _process_command():
                    try:
                        # 1. Update status (Blocking I/O offloaded)
                        await asyncio.to_thread(supabase_service.update_command_status, cmd_id, "executing")
                        
                        # 2. Inject into conversation (Async)
                        log.info(f"⚡ Injecting command: {cmd_text}")
                        await agent.say(f"Sir, remote command received: {cmd_text}", allow_interruptions=True)
                        
                        # 3. Success status (Blocking I/O offloaded)
                        await asyncio.to_thread(supabase_service.update_command_status, cmd_id, "completed", response="Command received by PC")
                        
                    except Exception as e:
                        log.error(f"Remote command processing failed: {e}")
                        await asyncio.to_thread(supabase_service.update_command_status, cmd_id, "failed", response=str(e))
                
                asyncio.create_task(_process_command())

            # Start listening in a background task (Fire and forget)
            # This prevents the startup from waiting on the cloud connection
            asyncio.create_task(supabase_service.listen_for_commands(on_remote_command))
        # ------------------------------------

        # Note: Greeting is handled by the model via instructions (EXTREME_TELGISH_PROMPT)
        # The Native Audio model generates its own greeting based on the system instructions
        log.info("🎧 JARVIS is online and listening...")
        
        # ... Main Loop ...
        try:
            room_obj = getattr(ctx, "room", None)
            if room_obj is not None:
                closed_attr = getattr(room_obj, "closed", None)
                if hasattr(closed_attr, "wait"):
                    room_closed_task = asyncio.create_task(closed_attr.wait())
                else:
                    room_closed_task = asyncio.Future()
            else:
                room_closed_task = asyncio.Future()

            stop_event_task = asyncio.create_task(stop_event.wait())

            done, pending = await asyncio.wait(
                [stop_event_task, room_closed_task],
                return_when=asyncio.FIRST_COMPLETED,
            )

            for task in pending:
                task.cancel()

            if stop_event_task in done:
                log.info("Shutdown triggered by stop_event.")
            else:
                log.info("Shutdown triggered by room closure.")
        except Exception as e:
            log.warning(f"Wait loop exception: {e}")

    except asyncio.CancelledError:
        log.info("Session cancelled.")
    except Exception as e:
        log.exception(f"Unhandled error in entrypoint: {e}")
    finally:
        # Cleanup MCP if needed
        if mcp_server:
            log.info("Cleaning up MCP server connection...")
            try:
                await mcp_server.cleanup()
            except Exception as e:
                log.warning(f"MCP cleanup error: {e}")

        # Cleanup Cloud Integration (Supabase)
        try:
            from app.services.cloud import supabase_service as _supa_cleanup
            if hasattr(_supa_cleanup, "disconnect"):
                await _supa_cleanup.disconnect()
        except ImportError:
            pass  # Cloud module not available
        except Exception as e:
            log.warning(f"Cloud cleanup error: {e}")

        log.info("🧠 Attempting filtered memory consolidation.")
        try:
            if MemoryExtractor:
                mem = MemoryExtractor()
                filtered = []
                history_list = list(current_ctx)

                try:
                    for item in history_list:
                        text = (
                            getattr(item, "text", "")
                            or getattr(item, "message", "")
                            or ""
                        )
                        role = getattr(item, "role", "")
                        if not text:
                            continue
                        if isinstance(role, str) and role.lower() == "system":
                            continue

                        low = text.lower()
                        if any(
                            k in low
                            for k in (
                                "remember this",
                                "from now on",
                                "save this",
                                "my name is",
                                "i prefer",
                                "save preference",
                            )
                        ):
                            filtered.append(item)
                except Exception as e:
                    log.warning(f"History filtering failed: {e}")

                if filtered:
                    log.info(f"Consolidating {len(filtered)} memory items.")
                    try:
                        await asyncio.wait_for(
                            asyncio.to_thread(mem.run, filtered),
                            timeout=5.0,
                        )
                    except asyncio.TimeoutError:
                        log.error("⏱️ Memory save timed out.")
                    except Exception as e:
                        log.warning(f"MemoryExtractor.run failed: {e}")
                else:
                    log.info("No relevant memory items found.")
            else:
                log.info("MemoryExtractor not available.")
        except Exception as e:
            log.exception(f"Memory consolidation failed: {e}")

        try:
            await agent.close()
        except Exception:
            pass
        try:
            await session.close()
        except Exception:
            pass

        log.info("✅ Shutdown complete.")


# ============================================================================
# CLI RUNNER
# ============================================================================

if __name__ == "__main__":
    agents.cli.run_app(
        agents.WorkerOptions(
            entrypoint_fnc=entrypoint,
        )
    )
