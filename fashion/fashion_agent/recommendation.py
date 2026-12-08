from __future__ import annotations
import json, time
from .router import FashionRouter
from .state import OccasionState, PersonState, RecommendationState, SceneState

class RecommendationEngine:
    def __init__(self, ttl: float = 5): self.ttl, self.cached = ttl, {}
    def generate(self, scene: SceneState, occasion: OccasionState, person: PersonState | None, force: bool=False) -> RecommendationState:
        clothes = person.clothing_context if person and person.clothing_context else {}
        cache_key = person.track_id if person else None
        cached = self.cached.get(cache_key)
        sig = json.dumps([cache_key,occasion.__dict__,scene.environment,scene.venue,scene.lighting,scene.weather_visual_cues,scene.dominant_colors,clothes],sort_keys=True,default=str)
        if not force and cached and sig == cached.signature and time.time()-cached.timestamp < self.ttl: return cached
        routes = FashionRouter().route(scene,occasion,person)
        palette = clothes.get("dominant_colors") or scene.dominant_colors or ["navy","charcoal","white"]
        context_data = occasion.context or {}
        requested_colors = context_data.get("colors") or []
        if requested_colors: palette = requested_colors + [color for color in palette if color not in requested_colors]
        palette = list(dict.fromkeys(palette))
        context = occasion.description or occasion.occasion.replace("-"," ")
        current = clothes.get("current_style") or "not yet analyzed"
        garment_fit = clothes.get("garment_fit") or "unknown"
        silhouette = clothes.get("silhouette") or "unknown"
        style_parts = [current]
        if garment_fit != "unknown": style_parts.append(f"{garment_fit} fit")
        if silhouette != "unknown": style_parts.append(f"{silhouette} silhouette")
        visible_style = ", ".join(style_parts)
        culture = context_data.get("culture") or context_data.get("cultural_context")
        dress_code = context_data.get("dress_code") or occasion.formality
        preferences = context_data.get("style_preferences") or context_data.get("preferences") or []
        preference_text = ", ".join(preferences) if isinstance(preferences, list) else str(preferences)
        criteria = [f"the {dress_code} dress level", f"the {context} occasion"]
        if culture: criteria.append(f"the {culture} cultural context")
        if preference_text: criteria.append(f"the requested {preference_text} style")
        text = "Generate attire dynamically from these criteria: " + "; ".join(criteria) + "."
        priorities = [
            f"Occasion criteria: satisfy {'; '.join(criteria)}.",
            f"Visual coordination: work with the visible {visible_style} and palette around {', '.join(palette[:4])}.",
            "Practical criteria: adapt comfort, fabric weight, layering, and footwear to the stated venue and weather.",
        ]
        patterns = clothes.get("patterns") or []
        layers = clothes.get("layers") or []
        if patterns: priorities.append(f"Pattern balance: coordinate with the visible {', '.join(patterns[:2])} pattern.")
        if layers: priorities.append(f"Layering: build on the visible {', '.join(layers[:2])} layers.")
        setting = ", ".join(str(context_data[key]) for key in ("venue","time_of_day","weather") if context_data.get(key))
        if setting: priorities.insert(1, f"Setting criteria: account for {setting} when choosing fabric, layers, and footwear.")
        if context_data.get("preferences"): priorities.append(f"Preference: incorporate {', '.join(context_data['preferences'])}.")
        if context_data.get("avoid"): priorities.append(f"Avoid: {', '.join(context_data['avoid'])}.")
        weather=context_data.get("weather_details") or {}
        if weather.get("available"):
            feels=weather.get("feels_like_f",70);wind=weather.get("wind_mph",0);rain=weather.get("precipitation_probability") or 0
            if feels<65 or wind>=12:priorities.insert(1,"Weather fit: add a lightweight wind-resistant layer for the open-air setting.")
            if rain>=30:priorities.append("Weather protection: choose a water-resistant outer layer and closed shoes.")
        if scene.environment == 'outdoor' or scene.weather_visual_cues != 'unknown':
            priorities.append(f"Environment: account for {scene.weather_visual_cues} with a practical outer layer.")
        recommendation = RecommendationState(text,routes,time.time(),sig,priorities)
        self.cached[cache_key] = recommendation
        return recommendation
