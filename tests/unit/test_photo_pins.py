from io import BytesIO

from PIL import Image

from core import ai_reference


def test_color_is_sampled_from_each_surface_and_small_highlights_are_ignored(monkeypatch):
    from types import SimpleNamespace
    import json

    image = Image.new("RGB", (100, 100), "#b1845c")
    image.paste("#e9e3d5", (50, 0, 100, 100))
    image.putpixel((25, 50), (255, 255, 255))
    exported = BytesIO()
    image.save(exported, format="PNG")
    sent = {}

    def parse(**kwargs):
        sent.update(kwargs)
        content = json.dumps({"space": "kitchen", "layout": "island", "pins": [
            {"surface": "island", "x": 250, "y": 500, "kind": "wood"},
            {"surface": "island_counter", "x": 750, "y": 500, "kind": "stone"},
        ]})
        return SimpleNamespace(model="vision", choices=[SimpleNamespace(message=SimpleNamespace(content=content))])

    monkeypatch.setattr(ai_reference, "provider", lambda: "gemini")
    monkeypatch.setattr(ai_reference, "chat_client", lambda *a, **kw:
                        SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse))))
    ref = ai_reference.analyze_pins(exported.getvalue(), "image/png", "upload")
    assert ref.photoSpace == "kitchen"
    assert ref.materialPreferences.island == "#b1845c"
    assert ref.materialPreferences.island_counter == "#e9e3d5"
    assert not ref.materialPreferences.island_side
    assert [pin.hex for pin in ref.photoPins] == ["#b1845c", "#e9e3d5"]
    assert "materialPreferences" not in sent["response_format"]["json_schema"]["schema"]["properties"]
