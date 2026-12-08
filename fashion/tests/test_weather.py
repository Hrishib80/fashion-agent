from fashion_agent.weather import WeatherResolver


def test_extracts_location_from_natural_request():
    resolver=WeatherResolver()
    assert resolver._location("I am in San Jose, heading to a rooftop party") == "San Jose"


def test_weather_lookup_requires_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("FASHION_AGENT_ALLOW_LOCATION_WEATHER",raising=False)
    result=WeatherResolver().resolve("I am in San Jose, heading to a rooftop party")
    assert result["permission_required"] is True


def test_rooftop_and_typo_tonight_are_understood():
    from fashion_agent.context_parser import parse_outfit_request
    occasion,context=parse_outfit_request("party later toniggh on a roof top")
    assert occasion.occasion == "party"
    assert context["venue"] == "rooftop"
    assert context["time_of_day"] == "tonight"
