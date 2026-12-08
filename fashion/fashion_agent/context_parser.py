from __future__ import annotations

import re

from .occasion import FORMALITY, make_occasion


OCCASION_PHRASES = [
    ("business interview", "business-interview"), ("job interview", "business-interview"),
    ("interview", "interview"), ("wedding", "wedding"), ("conference", "conference"),
    ("date night", "date-night"), ("date", "date-night"), ("restaurant", "restaurant"),
    ("dinner", "dinner"), ("party", "party"), ("gym", "gym"), ("travel", "travel"),
    ("office", "business-casual"), ("work", "business"), ("outdoor", "outdoors"),
    ("formal", "formal"), ("casual", "casual"),
]


def _first(text: str, values: list[str]) -> str | None:
    return next((value for value in values if re.search(rf"\b{re.escape(value)}\b", text)), None)


def parse_outfit_request(message: str):
    text = " ".join(message.lower().replace("_", "-").replace("roof top","rooftop").replace("open roof","rooftop").replace("ethinic","ethnic").replace("weeding","wedding").split())
    occasion = next((value for phrase, value in OCCASION_PHRASES if phrase in text), "custom")
    venue_words = ["office", "restaurant", "cafe", "rooftop", "beach", "park", "hotel", "street", "store", "club", "church"]
    venues = sorted((value for value in venue_words if re.search(rf"\b{value}\b", text)), key=text.index)
    venue = venues[0] if venues else None
    time_of_day = "tonight" if "tonig" in text else _first(text, ["morning", "afternoon", "evening", "night", "daytime"])
    weather = _first(text, ["rainy", "rain", "cold", "cool", "hot", "warm", "windy", "sunny", "humid", "snowy"])
    avoid = [match.group(1) for match in re.finditer(r"(?:avoid|no|without) ([^.?!,]+)", text)]
    avoided_text = " ".join(avoid)
    colors = [color for color in ["black", "white", "navy", "blue", "red", "green", "beige", "brown", "grey", "gray", "pink", "purple", "orange", "yellow"] if re.search(rf"\b{color}\b", text) and not re.search(rf"\b{color}\b", avoided_text)]
    formality = next((level for phrase, level in [("black tie", "formal"), ("formal", "formal"), ("business casual", "business-casual"), ("professional", "business"), ("smart casual", "smart-casual"), ("casual", "casual")] if phrase in text), FORMALITY.get(occasion, "smart-casual"))
    preferences = []
    for pattern in [r"(?:prefer|like|want|love) ([^.?!,]+)", r"(?:comfortable|modest|minimal|colorful|classic|trendy|relaxed|elegant|ethnic|traditional)"]:
        preferences.extend(match.group(1) if match.lastindex else match.group(0) for match in re.finditer(pattern, text))
    context = {key: value for key, value in {
        "venue": venue, "venues": venues, "time_of_day": time_of_day, "weather": weather,
        "colors": colors, "preferences": preferences[:3], "avoid": avoid[:3],
        "original_request": message.strip(),
    }.items() if value}
    description_parts = [occasion.replace("-", " "), venue, time_of_day, weather]
    description = ", ".join(part for part in description_parts if part and part != "custom") or message.strip()
    state = make_occasion(occasion, message.strip()) if occasion == "custom" else make_occasion(occasion)
    state.formality = formality
    state.description = description
    state.context = context
    return state, context
