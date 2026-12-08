from __future__ import annotations
import ipaddress
from pathlib import Path

def camera_to_rtsp(camera: str, bridge_url: str | None) -> str:
    if camera.startswith(("rtsp://","http://","https://")): return camera
    if not camera.startswith("/dev/video"): raise ValueError("--camera must be /dev/videoN or rtsp://...")
    if not bridge_url: raise ValueError("A host /dev/video device is not visible on Modalix. Start scripts/start_camera_bridge.sh and pass --bridge-url.")
    return bridge_url

def validate_live_source(source: str) -> None:
    if not source.startswith(("rtsp://","http://","https://")): raise ValueError("Only live RTSP or HTTP MJPEG input is accepted by the DevKit graph")
    if any(x in source for x in ("CAMERA_HOST","<",">")): raise ValueError("Replace the RTSP placeholder with the host IP reachable from the DevKit")

def neat_source_transport(source: str) -> tuple[str, str]:
    """Return the source/codec pair used by the supported Neat input groups."""
    if source.startswith(("http://", "https://")):
        return "http", "mjpeg"
    if source.startswith("rtsp://"):
        return "rtsp", "h264"
    raise ValueError(f"Unsupported live source: {source}")
