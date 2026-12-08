from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

BBox = tuple[int, int, int, int]

@dataclass
class Detection:
    bbox: BBox
    confidence: float
    class_id: int = 0

@dataclass
class FaceStyleContext:
    face_detected: bool = False
    head_pose: str | None = None
    glasses_visible: bool | None = None
    facial_hair_visible: bool | None = None
    hairstyle_context: str | None = None
    hair_color_context: str | None = None
    visible_accessories: list[str] = field(default_factory=list)
    dominant_visible_colors: list[str] = field(default_factory=list)
    confidence: float = 0.0

@dataclass
class SceneState:
    environment: str = "unknown"
    venue: str = "unknown"
    lighting: str = "unknown"
    weather_visual_cues: str = "unknown"
    dominant_colors: list[str] = field(default_factory=list)
    style_context: list[str] = field(default_factory=list)
    confidence: float = 0.0
    timestamp: float = 0.0

@dataclass
class OccasionState:
    occasion: str = "smart-casual"
    formality: str = "smart-casual"
    description: str | None = None
    context: dict[str, Any] = field(default_factory=dict)

@dataclass
class PersonState:
    track_id: int
    bbox: BBox
    confidence: float
    last_seen: float
    selected: bool = False
    in_focus_zone: bool = False
    face_bbox: BBox | None = None
    face_landmarks: dict[str, tuple[int, int]] | None = None
    face_context: FaceStyleContext | None = None
    visible_features: dict[str, Any] | None = None
    clothing_context: dict[str, Any] | None = None
    last_analysis: float | None = None
    fashion_context: dict[str, Any] | None = None
    analysis_pending: bool = False
    recommendation: RecommendationState | None = None

@dataclass
class RecommendationState:
    text: str = "Waiting for a selected person"
    routes: list[str] = field(default_factory=list)
    timestamp: float = 0.0
    signature: str = ""
    priorities: list[str] = field(default_factory=list)
