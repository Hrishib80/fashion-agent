from fashion_agent.router import FashionRouter
from fashion_agent.state import OccasionState,PersonState,SceneState

def test_router_uses_visible_inputs():
    p=PersonState(1,(0,0,10,10),.9,0,clothing_context={'dominant_colors':['blue']})
    routes=FashionRouter().route(SceneState(environment='outdoor'),OccasionState('interview','business'),p)
    assert {'OccasionAgent','CurrentOutfitAgent','ColorHarmonyAgent','EnvironmentAgent','LayeringAgent'} <= set(routes)
