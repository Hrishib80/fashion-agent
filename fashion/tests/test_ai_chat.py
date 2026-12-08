from fashion_agent.ai_chat import FashionChatModel


def test_ai_chat_falls_back_when_server_is_unavailable():
    reply,generated,note=FashionChatModel("http://127.0.0.1:1","test",.01).complete(
        [{"role":"user","content":"party outfit"},{"role":"assistant","content":"draft"}],
        {"occasion":"party"},None,"draft"
    )
    assert reply == "draft"
    assert generated is False
    assert note.startswith("AI fallback:")


def test_ai_chat_removes_repeated_sentences():
    cleaned=FashionChatModel.clean("This outfit is too casual. This outfit is too casual. Add a blazer.")
    assert cleaned == "This outfit is too casual.\nAdd a blazer."


def test_extracts_structured_context_json_from_model_output():
    parsed=FashionChatModel.extract_context_json("```json\n{\"culture\":\"Indian\",\"style_preferences\":[\"ethnic\"]}\n```")
    assert parsed == {"culture":"Indian","style_preferences":["ethnic"]}
    assert FashionChatModel.extract_context_json("not json") == {}
    normalized=FashionChatModel.extract_context_json('{"venues":"beach, roofless venue","colors":"red, gold","style_preferences":"traditional, formal"}')
    assert normalized["venues"] == ["beach","roofless venue"]
    assert normalized["colors"] == ["red","gold"]
    assert normalized["style_preferences"] == ["traditional","formal"]


def test_ai_chat_requires_exactly_two_ranked_recommendations():
    valid="1. Keep the jacket.\n2. Add polished shoes."
    assert FashionChatModel.has_exactly_two_priorities(valid)
    assert not FashionChatModel.has_exactly_two_priorities("Add a jacket and polished shoes.")
    assert not FashionChatModel.has_exactly_two_priorities(valid+"\n3. Add a watch.")
    assert not FashionChatModel.has_exactly_two_priorities("- 1. Keep the jacket.\n- 2. Add polished shoes.")
