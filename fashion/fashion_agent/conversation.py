from __future__ import annotations

from dataclasses import dataclass, field

from .context_parser import OCCASION_PHRASES, parse_outfit_request
from .state import OccasionState, PersonState, RecommendationState, SceneState


FASHION_TERMS = {
    "wear", "wore", "outfit", "fashion", "style", "shirt", "trousers", "pants",
    "dress", "suit", "blazer", "jacket", "shoes", "color", "colour", "formal",
    "casual", "occasion", "look", "clothes", "clothing", "garment", "accessory",
    "weather", "wedding", "interview", "party", "dinner", "office", "date",
}


@dataclass
class Conversation:
    context: dict = field(default_factory=dict)
    occasion: OccasionState | None = None
    history: list[dict[str, str]] = field(default_factory=list)
    last_recommendation: RecommendationState | None = None
    track_id: int | None = None

    def reset_for_track(self, track_id: int) -> None:
        if track_id != self.track_id:
            self.context = {}
            self.occasion = None
            self.history = []
            self.last_recommendation = None
            self.track_id = track_id

    def respond(self, message, scene, person, recommender, external_context=None):
        text = " ".join(message.strip().split())
        lower = text.lower()
        self.reset_for_track(person.track_id)
        self.history.append({"role": "user", "content": text})

        if lower in {"reset", "start over", "new conversation"}:
            track_id = person.track_id
            self.reset_for_track(-1)
            self.reset_for_track(track_id)
            return self._answer("Okay—let’s start over. What situation or occasion are you dressing for?", [], False)

        if not self._is_fashion_request(lower):
            return self._answer(
                "I’m focused on fashion advice for the selected person. Tell me the occasion, venue, weather, or style you want.",
                [], False,
            )

        if lower in {"more", "more details", "tell me more", "yes", "yes please"}:
            if not self.last_recommendation:
                return self._answer("Tell me the situation first, and I’ll build the outfit.", [], False)
            remaining = self.last_recommendation.priorities[2:]
            next_two = remaining[:2]
            reply = self._format_reply(next_two, "Here are the next priorities")
            return self._answer(reply, next_two, len(remaining) > 2)

        parsed, updates = parse_outfit_request(text)
        situation_phrases = [(phrase, value) for phrase, value in OCCASION_PHRASES if value not in {"formal", "casual"}]
        explicit_occasion = any(phrase in lower for phrase, _ in situation_phrases)
        if self.occasion is None:
            explicit_occasion = explicit_occasion or any(phrase in lower for phrase, value in OCCASION_PHRASES if value in {"formal", "casual"})
        if self.occasion and not explicit_occasion:
            parsed.occasion = self.occasion.occasion
            parsed.description = self.occasion.description
            if not any(word in lower for word in ("formal", "professional", "business casual", "smart casual", "casual")):
                parsed.formality = self.occasion.formality

        external = external_context or {}
        previous_culture = str(self.context.get("culture", "")).strip().casefold()
        incoming_culture = str(external.get("culture", "")).strip().casefold()
        if previous_culture and incoming_culture and previous_culture != incoming_culture:
            self.context = {}
            self.last_recommendation = None
        self.context = self._merge(self.context, updates)
        for key, value in external.items():
            if value not in (None, "", []): self.context[key] = value
        if "more formal" in lower:
            parsed.formality = "formal"
        elif "more casual" in lower:
            parsed.formality = "casual"
        if "another color" in lower or "different color" in lower:
            current = self.context.get("colors", [])
            self.context["colors"] = ["forest green"] if "forest green" not in current else ["burgundy"]
        parsed.context = self.context
        parsed.description = self._description(parsed)
        self.occasion = parsed

        if not explicit_occasion and not self.context.get("venue") and len(self.history) == 1:
            return self._answer(
                "I can tailor this to the selected person. What situation are they dressing for—for example an interview, dinner, wedding, office, or casual day?",
                [], False,
            )

        recommendation = recommender.generate(scene, parsed, person, force=True)
        self.last_recommendation = recommendation
        top = recommendation.priorities[:2]
        acknowledged = self._context_summary()
        current=person.clothing_context or {}
        visible=current.get("current_style")
        fit=current.get("garment_fit")
        observed=", ".join(x for x in (visible, f"{fit} fit" if fit and fit!="unknown" else None) if x and x!="unknown")
        verdict=f"The selected clothing appears {observed}. " if observed else "I could not confidently read the clothing style yet. "
        reply = verdict+self._format_reply(top, f"For {acknowledged}, I’d recommend")
        reply += "\n\nWould you like more detail, a different color, or a more formal/casual version?"
        return self._answer(reply, top, len(recommendation.priorities) > 2)

    def _is_fashion_request(self, text):
        return any(term in text for term in FASHION_TERMS) or any(phrase in text for phrase, _ in OCCASION_PHRASES) or (self.occasion is not None and len(text.split()) <= 12)

    @staticmethod
    def _merge(previous, updates):
        merged = dict(previous)
        for key, value in updates.items():
            if key == "original_request":
                continue
            if isinstance(value, list):
                merged[key] = list(dict.fromkeys([*merged.get(key, []), *value]))
            elif value:
                merged[key] = value
        return merged

    def _description(self, occasion):
        parts = [occasion.occasion.replace("-", " "), self.context.get("venue"), self.context.get("time_of_day"), self.context.get("weather")]
        return ", ".join(part for part in parts if part)

    def _context_summary(self):
        parts = [self.occasion.occasion.replace("-", " ")]
        parts.extend(self.context.get(key) for key in ("venue", "time_of_day", "weather"))
        weather=self.context.get("weather_details") or {}
        if weather.get("available"):parts.append(f'{weather.get("period")} in {weather.get("location")}: {weather.get("condition")}, feels like {weather.get("feels_like_f")}°F, wind {weather.get("wind_mph")} mph')
        return ", ".join(str(part) for part in parts if part)

    @staticmethod
    def _format_reply(items, lead):
        if not items:
            return lead + ": there are no additional priorities."
        return lead + ":\n\n" + "\n".join(f"{index}. {item}" for index, item in enumerate(items, 1))

    def _answer(self, reply, priorities, has_more):
        self.history.append({"role": "assistant", "content": reply})
        self.history = self.history[-16:]
        return {"reply": reply, "priorities": priorities, "has_more": has_more, "context": self.context, "history": self.history}
