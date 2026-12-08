"""Top-level agent routing driven exclusively by the user's text."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .context_parser import OCCASION_PHRASES
from .conversation import FASHION_TERMS


@dataclass(frozen=True)
class AgentRoute:
    active_agent: str | None
    intent: str
    supported: bool
    routing_source: str = "user_text"

    def as_dict(self) -> dict:
        return asdict(self)


class TextAgentRouter:
    """Select a top-level agent without consulting camera or scene state."""

    registered_agents = ("FashionAgent",)
    _follow_ups = {
        "more", "more details", "tell me more", "yes", "yes please",
        "make it more formal", "make it more casual", "try a different color",
        "another color", "different color", "make it warmer", "make it cooler",
        "reset", "start over", "new conversation",
    }

    def route(self, message: str, fashion_conversation_active: bool = False) -> AgentRoute:
        text = " ".join(message.lower().split())
        words = set(re.findall(r"[a-z]+", text))
        if words.intersection({"mood", "emotion", "emotions", "feeling", "feelings"}):
            return AgentRoute(None, "visual_emotion_inference", False)
        fashion_term = bool(words.intersection(FASHION_TERMS))
        occasion = any(phrase in text for phrase, _ in OCCASION_PHRASES)
        # Conversation state may allow known fashion follow-ups, but it must
        # never turn arbitrary short text into a fashion request.
        follow_up = fashion_conversation_active and text in self._follow_ups
        if fashion_term or occasion or follow_up:
            intent = "fashion_follow_up" if follow_up and not (fashion_term or occasion) else "fashion_advice"
            return AgentRoute("FashionAgent", intent, True)
        return AgentRoute(None, "unsupported", False)
