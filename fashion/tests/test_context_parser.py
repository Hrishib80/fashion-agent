from fashion_agent.context_parser import parse_outfit_request


def test_extracts_rich_outfit_context():
    occasion, context = parse_outfit_request(
        "I need something professional for a rooftop restaurant dinner tonight. "
        "It will be cool, I prefer navy, and avoid bright red."
    )
    assert occasion.occasion in {"restaurant", "dinner"}
    assert occasion.formality == "business"
    assert context["venue"] == "rooftop"
    assert context["venues"] == ["rooftop", "restaurant"]
    assert context["weather"] == "cool"
    assert "navy" in context["colors"]
    assert "red" not in context["colors"]
    assert context["avoid"]


def test_extracts_indian_wedding_ethnic_rooftop_beach_context():
    occasion, context = parse_outfit_request("Indian wedding on an open roof by the beach; recommend ethinic wear")
    assert occasion.occasion == "wedding"
    assert context["venues"] == ["rooftop", "beach"]
    assert "ethnic" in context["preferences"]
