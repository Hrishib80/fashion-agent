from fashion_agent.speechmatics import SpeechmaticsClient, SpeechmaticsError, spoken_top_two


def test_spoken_response_has_only_two_priorities_and_follow_up():
    text = spoken_top_two(["First choice.", "Second choice.", "Do not speak this."])
    assert "Priority 1: First choice." in text
    assert "Priority 2: Second choice." in text
    assert "Do not speak this" not in text
    assert text.endswith("Would you like more details?")


def test_missing_key_fails_without_network(monkeypatch):
    monkeypatch.delenv("SPEECHMATICS_API_KEY", raising=False)
    client = SpeechmaticsClient()
    try:
        client.temporary_realtime_key()
    except SpeechmaticsError as exc:
        assert "SPEECHMATICS_API_KEY" in str(exc)
    else:
        raise AssertionError("missing API key should fail")
