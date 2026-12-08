from fashion_agent.conversation import Conversation
from fashion_agent.recommendation import RecommendationEngine
from fashion_agent.state import PersonState, SceneState


def person():
    return PersonState(1, (0, 0, 100, 200), .9, 1, clothing_context={"current_style": "casual", "dominant_colors": ["blue"]})


def test_conversation_remembers_and_refines_context():
    chat = Conversation()
    first = chat.respond("What should I wear for a cool rooftop dinner?", SceneState(), person(), RecommendationEngine())
    second = chat.respond("Make it more formal and avoid red", SceneState(), person(), RecommendationEngine())
    assert first["priorities"]
    assert chat.context["weather"] == "cool"
    assert chat.occasion.occasion == "dinner"
    assert chat.occasion.formality == "formal"
    assert "red" in " ".join(chat.context["avoid"])
    assert second["reply"].endswith("version?")


def test_explicit_culture_change_replaces_prior_llm_context():
    chat=Conversation(); engine=RecommendationEngine(); selected=person(); scene=SceneState()
    chat.respond("Indian wedding",scene,selected,engine,external_context={"culture":"Indian wedding","dress_code":"traditional Indian attire","style_preferences":["traditional","formal"],"colors":["red","gold"]})
    result=chat.respond("African wedding in European summer",scene,selected,engine,external_context={"culture":"African wedding","dress_code":"African formalwear","style_preferences":["vibrant","summer"],"colors":["blue","gold"]})
    assert chat.context["culture"] == "African wedding"
    assert chat.context["dress_code"] == "African formalwear"
    assert chat.context["style_preferences"] == ["vibrant","summer"]
    assert chat.context["colors"] == ["blue","gold"]
    assert "Indian" not in result["reply"]


def test_conversation_redirects_non_fashion_question():
    result = Conversation().respond("What is the capital of France?", SceneState(), person(), RecommendationEngine())
    assert "focused on fashion" in result["reply"]
