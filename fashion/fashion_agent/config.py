from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import yaml

@dataclass(frozen=True)
class Settings:
    detector_model:str; face_model:str; labels:str; insight_host:str; video_port:int; metadata_port:int; vlm_url:str; vlm_model:str; speech_voice:str; speech_timeout:float

def load_settings(path: Path) -> Settings:
    raw=yaml.safe_load(path.read_text()) or {}
    models=raw["models"]
    vlm=raw["vlm"]
    insight=raw.get("stream") or raw.get("output",{}).get("insight",{})
    host=insight.get("insight_host",insight.get("host"))
    speech=raw.get("speechmatics",{})
    return Settings(models["detector"],models["face"],models["labels"],host,
                    int(insight["video_port"]),int(insight["metadata_port"]),vlm["url"],vlm["model"],
                    speech.get("voice","megan"),float(speech.get("timeout_seconds",25)))
