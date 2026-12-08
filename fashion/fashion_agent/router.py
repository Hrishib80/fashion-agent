from .state import OccasionState, PersonState, SceneState

class FashionRouter:
    def route(self, scene: SceneState, occasion: OccasionState, person: PersonState | None) -> list[str]:
        routes = ["OccasionAgent", "StyleAgent"]
        if person and person.clothing_context: routes.append("CurrentOutfitAgent")
        if person and person.face_context: routes.append("FaceStyleAgent")
        colors = (person.clothing_context or {}).get("dominant_colors", []) if person else []
        if colors or scene.dominant_colors: routes.append("ColorHarmonyAgent")
        if scene.environment == "outdoor" or scene.weather_visual_cues != "unknown": routes.append("EnvironmentAgent")
        if occasion.formality in {"business","formal"} or any(x in scene.weather_visual_cues.lower() for x in ("cold","cool","rain")): routes.append("LayeringAgent")
        if person and person.face_context and person.face_context.visible_accessories: routes.append("AccessoryAgent")
        return routes
