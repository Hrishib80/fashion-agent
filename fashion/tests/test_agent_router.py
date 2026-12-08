from fashion_agent.agent_router import TextAgentRouter


def test_fashion_text_routes_to_only_registered_agent():
    router = TextAgentRouter()
    route = router.route("Is this outfit right for a rooftop party?")
    assert router.registered_agents == ("FashionAgent",)
    assert route.active_agent == "FashionAgent"
    assert route.routing_source == "user_text"
    assert route.supported


def test_active_fashion_conversation_routes_short_follow_up():
    route = TextAgentRouter().route("Make it warmer", fashion_conversation_active=True)
    assert route.active_agent == "FashionAgent"
    assert route.intent == "fashion_follow_up"


def test_unrelated_text_does_not_route_from_video_context():
    route = TextAgentRouter().route("What is the capital of France?")
    assert route.active_agent is None
    assert not route.supported
    assert route.routing_source == "user_text"


def test_mood_question_does_not_inherit_previous_fashion_context():
    route = TextAgentRouter().route(
        "whats up what mood is he in?", fashion_conversation_active=True
    )
    assert route.active_agent is None
    assert route.intent == "visual_emotion_inference"
    assert not route.supported
