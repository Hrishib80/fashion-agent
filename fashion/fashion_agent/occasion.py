from .state import OccasionState

OCCASIONS = {"casual","smart-casual","business-casual","business","formal","wedding","party","date-night","dinner","restaurant","conference","interview","business-interview","travel","outdoors","gym","custom"}
FORMALITY = {"casual":"casual","gym":"casual","travel":"casual","outdoors":"casual","smart-casual":"smart-casual","party":"smart-casual","date-night":"smart-casual","dinner":"smart-casual","restaurant":"smart-casual","business-casual":"business-casual","conference":"business-casual","business":"business","interview":"business","business-interview":"business","formal":"formal","wedding":"formal"}

def make_occasion(value: str, description: str | None = None) -> OccasionState:
    if value not in OCCASIONS:
        raise ValueError(f"unsupported occasion: {value}")
    if value == "custom" and not description:
        raise ValueError("custom occasion requires --occasion-description")
    return OccasionState(value, FORMALITY.get(value, "custom"), description)
