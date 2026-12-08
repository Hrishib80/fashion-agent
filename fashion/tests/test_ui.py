from fashion_agent.ui import HTML


def test_visible_style_panel_exposes_clothing_fields():
    assert 'id="styleDetails"' in HTML
    for field in ("current_style", "garment_fit", "silhouette", "dominant_colors", "patterns", "layers"):
        assert f"c.{field}" in HTML
