"""
JARVIS - Vision Tools
Features: Camera Control, Snapshots, Face Recognition status
Wrapper around app.tools.vision.VisionSystem
"""

from livekit.agents import function_tool
import logging
import asyncio
import json
import cv2
from app.tools.vision import get_vision_system

logger = logging.getLogger(__name__)

@function_tool(description="Start the camera/vision system.")
async def start_camera() -> str:
    """Starts the vision system background thread."""
    try:
        vs = get_vision_system()
        if not vs:
            return "❌ Vision system unavailable (OpenCV missing?)."
        
        if vs.start():
            return "👁️ Camera started. Vision system active."
        else:
            if vs.running:
                return "running" # Already running
            return "❌ Failed to start camera."
    except Exception as e:
        return f"❌ Camera start error: {e}"

@function_tool(description="Stop the camera/vision system.")
async def stop_camera() -> str:
    """Stops the vision system."""
    try:
        vs = get_vision_system()
        if not vs: return "❌ Vision system unavailable."
        
        vs.stop()
        return "👁️ Camera stopped."
    except Exception as e:
        return f"❌ Camera stop error: {e}"

@function_tool(description="Take a photo/snapshot.")
async def take_photo() -> str:
    """Captures a snapshot from the active camera."""
    try:
        vs = get_vision_system()
        if not vs: return "❌ Vision system unavailable."
        
        # Ensure it's running temporarily if not
        was_running = vs.running
        if not was_running:
            if not vs.start():
                return "❌ Could not start camera for snapshot."
            await asyncio.sleep(1) # Warmup
            
        path = await asyncio.to_thread(vs.capture_snapshot)
        
        if not was_running:
            vs.stop()
            
        if path:
            return f"📸 Snapshot saved to: {path}"
        else:
            return "❌ Failed to capture snapshot."
    except Exception as e:
        return f"❌ Snapshot error: {e}"

@function_tool(description="Get detailed vision status (faces, objects).")
async def get_vision_report() -> str:
    """Returns what the camera currently sees (analyzed data)."""
    try:
        vs = get_vision_system()
        if not vs or not vs.running:
            return "⚠️ Camera is not running. Say 'Start camera' first."
            
        # Get frame and analyze report
        # We can peek at the metrics or trigger an analysis
        # For simplicity, we'll ask for the latest stats
        stats = vs.get_stats()
        
        # We can also verify if faces are detected in recent frames if we had access to shared state
        # But stats includes 'known_faces' count.
        
    except Exception as e:
        return f"❌ Status error: {e}"

@function_tool(description="Extract frames from a video file.")
async def extract_frames_from_video(video_path: str, interval: int = 1) -> str:
    """
    Extracts frames from a video file at a given interval (seconds).
    Saves images to a new folder next to the video.
    """
    try:
        from pathlib import Path
        
        path = Path(video_path)
        if not path.is_absolute():
            # Try to resolve relative to Documents if needed, but path usually absolute from other tools
            from app.utils.documents import resolve_path
            path = resolve_path(video_path)
            
        if not path.exists():
            return f"❌ Video file not found: {path}"
            
        output_dir = path.parent / f"{path.stem}_frames"
        output_dir.mkdir(exist_ok=True)
        
        def _extract():
            cap = cv2.VideoCapture(str(path))
            fps = cap.get(cv2.CAP_PROP_FPS)
            if fps == 0: return 0
            
            frame_interval = int(fps * interval)
            count = 0
            saved = 0
            
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret: break
                
                if count % frame_interval == 0:
                    out_name = output_dir / f"frame_{saved:04d}.jpg"
                    cv2.imwrite(str(out_name), frame)
                    saved += 1
                count += 1
                
            cap.release()
            return saved

        count = await asyncio.to_thread(_extract)
        return f"✅ Extracted {count} frames to: {output_dir}"
        
    except Exception as e:
        return f"❌ Extraction error: {e}"
