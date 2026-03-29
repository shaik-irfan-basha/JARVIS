from __future__ import annotations
import os
import time
import json
import logging
import requests
from pathlib import Path
from typing import Optional, Dict, Any
from dotenv import load_dotenv
from tqdm import tqdm
import asyncio

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger("video_generator")
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    ch.setFormatter(formatter)
    logger.addHandler(ch)

# Output directory - use project output folder
PROJECT_ROOT = Path(__file__).parent.parent.parent.resolve()
OUTPUT_DIR = PROJECT_ROOT / "output" / "videos"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Provider config from env (defaults where sensible)
PROVIDERS = {
    "mochi": {
        "api_key": os.getenv("MOCHI_API_KEY", ""),  # often not required for public endpoints
        "endpoint": os.getenv("MOCHI_API_ENDPOINT", "https://api.mochi1ai.com/generate"),
    },
    "veo3": {
        "api_key": os.getenv("VEO3_API_KEY", ""),
        "endpoint": os.getenv("VEO3_API_ENDPOINT", ""),
    },
    "vidu": {
        "api_key": os.getenv("VIDU_API_KEY", ""),
        "endpoint": os.getenv("VIDU_API_ENDPOINT", "https://api.vidu.studio/v1/video/generate"),
    },
    "runway": {
        "api_key": os.getenv("RUNWAY_API_KEY", ""),
        "endpoint": os.getenv("RUNWAY_API_ENDPOINT", ""),
    },
    "pika": {
        "api_key": os.getenv("PIKA_API_KEY", ""),
        "endpoint": os.getenv("PIKA_API_ENDPOINT", ""),
    },
}

# Timeouts & retries
DEFAULT_POLL_TIMEOUT = int(os.getenv("VIDEO_POLL_TIMEOUT", 300))  # seconds
DEFAULT_POLL_INTERVAL = float(os.getenv("VIDEO_POLL_INTERVAL", 2.0))  # seconds
HTTP_RETRIES = int(os.getenv("VIDEO_HTTP_RETRIES", 3))


class VideoGeneratorError(RuntimeError):
    pass


class VideoGenerator:
    def __init__(self, default_provider: str = "mochi"):
        # Auto-switch to vidu if mochi is default but VIDU_API_KEY is present
        if default_provider == "mochi" and os.getenv("VIDU_API_KEY"):
            logger.info("Auto-switching default video provider to 'vidu' (API key found)")
            default_provider = "vidu"
            
        self.default_provider = default_provider.lower()

    def generate_text2video(
        self,
        prompt: str,
        provider: Optional[str] = None,
        duration: int = 6,
        style: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        timeout: int = DEFAULT_POLL_TIMEOUT,
    ) -> str:
        """
        Generate a short video from text prompt. Returns local file path to downloaded MP4.
        """
        provider = (provider or self.default_provider).lower()
        logger.info("generate_text2video: provider=%s duration=%s", provider, duration)
        if provider not in PROVIDERS:
            raise VideoGeneratorError(f"Unsupported provider: {provider}")

        cfg = PROVIDERS[provider]
        endpoint = cfg.get("endpoint")
        api_key = cfg.get("api_key")

        if not endpoint:
            raise VideoGeneratorError(f"Provider {provider} is not configured (endpoint missing).")

        # Route to provider-specific implementation
        if provider == "mochi":
            return self._generate_mochi(prompt, endpoint, duration, style, extra, timeout)
        if provider == "veo3":
            return self._generate_generic_job(provider, prompt, endpoint, api_key, duration, style, extra, timeout)
        if provider == "vidu":
            return self._generate_generic_job(provider, prompt, endpoint, api_key, duration, style, extra, timeout)
        if provider == "runway":
            return self._generate_generic_job(provider, prompt, endpoint, api_key, duration, style, extra, timeout)
        if provider == "pika":
            return self._generate_generic_job(provider, prompt, endpoint, api_key, duration, style, extra, timeout)

        raise VideoGeneratorError("Provider handler not implemented")

    # -------------------------
    # Mochi-specific (public/free) flow
    # -------------------------
    def _generate_mochi(self, prompt, endpoint, duration, style, extra, timeout):
        payload = {"prompt": prompt, "seconds": duration}
        if style:
            payload["style"] = style
        if extra:
            payload.update(extra)

        headers = {"Content-Type": "application/json"}
        # Mochi public endpoints may not require API keys; if provided, add auth header
        key = PROVIDERS["mochi"].get("api_key")
        if key:
            headers["Authorization"] = f"Bearer {key}"

        logger.info("POST %s (mochi) payload: %s", endpoint, {k: payload[k] for k in ("prompt", "seconds") if k in payload})
        resp = self._safe_post(endpoint, json=payload, headers=headers)
        j = resp.json()
        # Common response patterns: direct 'video_url' or 'result' with 'video_url'
        video_url = j.get("video_url") or j.get("result", {}).get("video_url")
        if video_url:
            logger.info("Mochi returned video URL directly.")
            return self._download_video(video_url)
        # Some endpoints return job id
        job_id = j.get("id") or j.get("job_id")
        if not job_id:
            # fallback: try to inspect nested fields
            if isinstance(j.get("data"), dict):
                video_url = j["data"].get("video_url")
                if video_url:
                    return self._download_video(video_url)
            raise VideoGeneratorError("Mochi response missing video_url and job id: " + json.dumps(j)[:1000])
        # Poll status
        status_url = endpoint.rstrip("/") + f"/{job_id}/status"
        return self._poll_and_download(status_url, headers, timeout)

    # -------------------------
    # Generic job-based providers (veo3, vidu, runway, pika)
    # -------------------------
    def _generate_generic_job(self, provider_name, prompt, endpoint, api_key, duration, style, extra, timeout):
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload = {"prompt": prompt, "duration": duration}
        if style:
            payload["style"] = style
        if extra:
            payload.update(extra)

        logger.info("Submitting job to %s endpoint %s", provider_name, endpoint)
        resp = self._safe_post(endpoint, json=payload, headers=headers)
        j = resp.json()
        # Accept several response shapes
        # 1) direct video_url
        video_url = j.get("video_url") or j.get("result", {}).get("video_url") or j.get("output_url")
        if video_url:
            logger.info("%s returned direct video_url", provider_name)
            return self._download_video(video_url)
        # 2) job id
        job_id = j.get("id") or j.get("job_id") or j.get("result", {}).get("job_id")
        if not job_id:
            # try to find an embedded status/url
            possible = j.get("data") or j.get("result")
            if isinstance(possible, dict):
                video_url = possible.get("video_url") or possible.get("output_url")
                if video_url:
                    return self._download_video(video_url)
            raise VideoGeneratorError(f"{provider_name} returned no job id or video url: {json.dumps(j)[:800]}")
        # Construct a status URL if possible
        status_url = endpoint.rstrip("/") + f"/{job_id}/status"
        return self._poll_and_download(status_url, headers, timeout)

    # -------------------------
    # Polling helper
    # -------------------------
    def _poll_and_download(self, status_url: str, headers: dict, timeout: int) -> str:
        logger.info("Polling status at %s", status_url)
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                r = requests.get(status_url, headers=headers, timeout=30)
                if r.status_code not in (200, 201, 202):
                    logger.debug("Status HTTP %s", r.status_code)
                    time.sleep(DEFAULT_POLL_INTERVAL)
                    continue
                data = r.json()
            except Exception as e:
                logger.warning("Poll error: %s (retrying)", e)
                time.sleep(DEFAULT_POLL_INTERVAL)
                continue
            status = (data.get("status") or data.get("state") or "").lower()
            logger.debug("Polled status: %s", status)
            if status in ("succeeded", "completed", "finished", "done"):
                # try a few locations for video_url
                video_url = data.get("video_url") or (data.get("result", {}).get("video_url") if isinstance(data.get("result"), dict) else None)
                video_url = video_url or data.get("output_url") or (data.get("result", {}).get("output_url") if isinstance(data.get("result"), dict) else video_url)
                if video_url:
                    return self._download_video(video_url)
                # some providers return list of outputs
                if isinstance(data.get("outputs"), list) and data["outputs"]:
                    candidate = data["outputs"][0].get("url") or data["outputs"][0].get("video_url")
                    if candidate:
                        return self._download_video(candidate)
                raise VideoGeneratorError("Job completed but no video URL available in response: " + json.dumps(data)[:1000])
            if status in ("failed", "error", "cancelled"):
                raise VideoGeneratorError("Generation failed: " + json.dumps(data)[:800])
            # not finished yet
            time.sleep(DEFAULT_POLL_INTERVAL)
        raise VideoGeneratorError("Timed out waiting for job to complete (timeout seconds)")

    # -------------------------
    # Download helper with progress and retries
    # -------------------------
    def _download_video(self, url: str) -> str:
        logger.info("Downloading video from URL: %s", url)
        for attempt in range(1, HTTP_RETRIES + 1):
            try:
                r = requests.get(url, stream=True, timeout=120)
                r.raise_for_status()
                total = int(r.headers.get("content-length") or 0)
                ts = int(time.time())
                filename = OUTPUT_DIR / f"video_{ts}.mp4"
                tmp = filename.with_suffix(".tmp")
                with open(tmp, "wb") as fh:
                    if total and total > 0:
                        with tqdm(total=total, unit="B", unit_scale=True, desc=str(filename.name)) as pbar:
                            for chunk in r.iter_content(chunk_size=8192):
                                if chunk:
                                    fh.write(chunk)
                                    pbar.update(len(chunk))
                    else:
                        # no content-length
                        for chunk in r.iter_content(chunk_size=8192):
                            if chunk:
                                fh.write(chunk)
                # move tmp -> final
                tmp.replace(filename)
                logger.info("Downloaded video saved to %s", filename)
                return str(filename)
            except Exception as e:
                logger.warning("Download attempt %d failed: %s", attempt, e)
                time.sleep(2 ** attempt)
        raise VideoGeneratorError(f"Failed to download video after {HTTP_RETRIES} attempts")

    # -------------------------
    # HTTP safe helpers
    # -------------------------
    def _safe_post(self, url, **kwargs):
        for attempt in range(1, HTTP_RETRIES + 1):
            try:
                r = requests.post(url, timeout=60, **kwargs)
                r.raise_for_status()
                return r
            except requests.HTTPError as he:
                # 4xx likely unrecoverable: raise immediately
                if 400 <= getattr(he.response, "status_code", 500) < 500:
                    logger.error("HTTP error (client): %s %s", he, he.response.text if he.response is not None else "")
                    raise
                logger.warning("HTTP error (server) on attempt %d: %s", attempt, he)
            except Exception as e:
                logger.warning("Post error on attempt %d: %s", attempt, e)
            time.sleep(2 ** attempt)
        raise VideoGeneratorError("POST request failed after retries")


# Convenience function (keeps original name)
def generate_text2video(prompt: str, provider: Optional[str] = None, duration: int = 6, style: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> str:
    vg = VideoGenerator(default_provider=(provider or "mochi"))
    return vg.generate_text2video(prompt, provider=provider, duration=duration, style=style, extra=extra)


# ---------------------------------------------------------------------
# Compatibility wrappers expected by JARVIS / other modules
# ---------------------------------------------------------------------
def generate_video(prompt: str, provider: Optional[str] = None, duration: int = 6, style: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> str:
    """
    Synchronous wrapper that other parts of the system may import as `generate_video`.
    Delegates to generate_text2video().
    """
    return generate_text2video(prompt, provider=provider, duration=duration, style=style, extra=extra)


async def generate_video_async(prompt: str, provider: Optional[str] = None, duration: int = 6, style: Optional[str] = None, extra: Optional[Dict[str, Any]] = None, timeout: int = DEFAULT_POLL_TIMEOUT) -> str:
    """
    Async wrapper that runs heavy blocking work in a thread so it can be awaited inside an event loop.
    """
    # run blocking generate_text2video in a thread
    return await asyncio.to_thread(generate_text2video, prompt, provider, duration, style, extra)


# ---------------------------------------------------------------------
# Compatibility wrappers for image->video generation
# ---------------------------------------------------------------------
def generate_from_image(image_path: str, prompt: str = "", provider: Optional[str] = None,
                        duration: int = 6, style: Optional[str] = None, extra: Optional[Dict[str, Any]] = None) -> str:
    """
    Compatibility wrapper expected by JARVIS: generate a video guided by an input image.
    This delegates to generate_text2video() and places image_path in the 'extra' dict so
    provider-specific handlers can use it if they support image-based generation.
    Returns local mp4 path or raises VideoGeneratorError.
    """
    extra = dict(extra or {})
    extra.setdefault("image_path", image_path)
    extra.setdefault("image", image_path)
    return generate_text2video(prompt=prompt, provider=provider, duration=duration, style=style, extra=extra)


async def generate_from_image_async(image_path: str, prompt: str = "", provider: Optional[str] = None,
                                    duration: int = 6, style: Optional[str] = None, extra: Optional[Dict[str, Any]] = None,
                                    timeout: int = DEFAULT_POLL_TIMEOUT) -> str:
    """
    Async variant that runs the blocking call in a thread.
    """
    extra = dict(extra or {})
    extra.setdefault("image_path", image_path)
    extra.setdefault("image", image_path)
    return await asyncio.to_thread(generate_text2video, prompt, provider, duration, style, extra)


# Explicit exports
__all__ = [
    "VideoGenerator",
    "generate_text2video",
    "generate_video",
    "generate_video_async",
    "generate_from_image",
    "generate_from_image_async",
    "VideoGeneratorError",
]