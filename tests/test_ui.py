from pitwall.ui.store import team_key
from pitwall.ui.theme import driver_card, safe_colour, safe_url


def test_team_names_match_across_sources():
    assert team_key("Red Bull") == team_key("Red Bull Racing")
    assert team_key("RB F1 Team") == team_key("Racing Bulls")
    assert team_key("Haas F1 Team") == team_key("Haas")
    assert team_key("Alpine F1 Team") == team_key("Alpine")
    assert team_key("Red Bull") != team_key("Racing Bulls")


def test_card_escapes_text_and_rejects_bad_values():
    html = driver_card({"first": "<b>", "last": "X", "colour": "red;}", "headshot": "javascript:alert(1)"})
    assert "<b>" not in html and "&lt;b&gt;" in html
    assert "javascript" not in html
    assert safe_colour("#12ABef") == "#12ABef" and safe_colour("red") == "#888888"
    assert safe_url("https://a/b.png") == "https://a/b.png" and safe_url("http://a") == ""
