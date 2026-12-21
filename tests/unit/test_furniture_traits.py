"""상세 가구(furniture2) 모델 특징: 재질·톤·색 계열·형태·스타일 태그 (docs/hauni-furniture-style/PLAN.md).

입력은 GLB에서 잰 값(재질 이름·겉넓이·평균색)과 부품 이름·카탈로그 이름뿐이다. 스타일 태그는 이 특징에서 규칙으로만 나온다.
값은 실제 모델에서 잰 것을 그대로 옮겼다 (tools/furniture/style_traits.py).
"""
import pytest

from recommender import furniture_traits as ft


@pytest.mark.parametrize("slot,lum,want", [
    ("fabric", .81, "fabric"), ("fabric.001", .79, "fabric"), ("fabric_grey", .46, "fabric"),
    ("boucle_white", .83, "boucle"), ("velvet_sand", .50, "velvet"),
    ("leather", .02, "leather"), ("leather.001", .24, "leather"), ("leather_cognac", .37, "leather"),
    ("wood", .46, "oak"), ("wood.001", .67, "oak"), ("oak_natural", .41, "oak"),
    ("wood", .15, "walnut"), ("walnut_mid", .28, "walnut"), ("walnut_warm", .31, "walnut"),
    ("dark_wood", .05, "dark_wood"),
    ("stone", .63, "stone"), ("stone.001", .54, "stone"), ("travertine_grey", .47, "stone"),
    ("microcement_cream", .72, "stone"), ("marble", .82, "marble"),
    ("glass", .97, "glass"), ("chrome", .83, "metal"), ("legs", .14, "metal"), ("leg_metal", .52, "metal"),
    ("metal_black", .14, "metal"),
    ("finish", .92, "painted"), ("finish.001", .78, "painted"), ("powder_beige", .74, "painted"),
    ("lacquer_brown", .31, "lacquer"),
    ("seam", .83, None), ("interior", .80, None), ("light", .88, None),
])
def test_slot_material_reads_slot_name_and_measured_brightness(slot, lum, want):
    assert ft.slot_material(slot, lum) == want


@pytest.mark.parametrize("lum,want", [(.92, "light"), (.65, "light"), (.64, "mid"), (.35, "mid"), (.34, "dark"), (.02, "dark")])
def test_tone_from_measured_brightness(lum, want):
    assert ft.tone(lum) == want


@pytest.mark.parametrize("hex_,material,want", [
    ("#EEEBE5", "painted", "white"), ("#D7D4CE", "boucle", "white"),
    ("#D3CEBF", "fabric", "cream"), ("#C9BFA8", "fabric", "cream"), ("#BEB7A8", "stone", "cream"),
    ("#937E62", "velvet", "beige"), ("#A08763", "stone", "beige"),
    ("#7C756D", "fabric", "grey"),
    ("#050606", "leather", "black"), ("#222426", "metal", "black"), ("#0E0B09", "dark_wood", "black"),
    ("#8C5536", "leather", "cognac"), ("#5B381E", "leather", "cognac"), ("#724C0E", "boucle", "mustard"),
    ("#471A08", "leather", "brown"), ("#483832", "boucle", "brown"), ("#5E4D43", "lacquer", "brown"),
    ("#9E6D3F", "oak", "oak"), ("#BCA887", "oak", "oak"), ("#62422F", "walnut", "walnut"),
    ("#F3FAFA", "glass", "clear"),
])
def test_color_family_from_measured_color(hex_, material, want):
    assert ft.color_family(hex_, material) == want


def test_forms_from_part_names_and_catalog_label():
    sofa = ft.forms("sofa", ["Back_shell", "Chaise_extension_base", "Chaise_foot", "Rounded_arm", "Sofa_foot"],
                    "블랙 가죽 카우치 · 좌")
    assert {"chaise", "chaise_left", "rounded_arm", "legs_visible", "straight"} <= sofa
    quilted = ft.forms("sofa", ["Individual_module_base", "Quilt_back_channel", "Quilt_seat_channel"], "아이보리 퀼팅 카우치 · 우")
    assert {"quilted", "modular", "chaise", "chaise_right"} <= quilted
    curved = ft.forms("sofa", ["Curved_back", "Curved_module_base", "Curved_seat", "Curved_wrap_arm"], "크림 부클레 곡선 소파")
    assert "curved" in curved and "straight" not in curved
    crescent = ft.forms("sofa", ["Body_fabric"], "베이지 초승달 곡선 소파")
    assert "curved" in crescent
    island = ft.forms("island", ["Cabinet_body", "Drawer_0_0", "Finger_pull_reveal", "Recessed_toe_kick", "Waterfall_end"],
                      "마블 워터폴 아일랜드")
    assert {"waterfall", "drawers", "handleless", "plinth"} <= island
    table = ft.forms("dining_table", ["Sculpted_walnut_pedestal", "Thin_rounded_top"], "타원 식탁 · 월넛 조형 다리")
    assert {"oval", "pedestal", "sculpted"} <= table and "round" not in table
    storage = ft.forms("storage", ["Body_vertical", "Door_00", "Door_00_panel"], "월넛 테두리 2도어 장")
    assert {"doors", "framed"} <= storage


def _variant(materials, forms, family, tone):
    """materials: [(재질, 겉넓이 비율)] 큰 것부터."""
    return {"materials": [m for m, _ in materials], "material_share": dict(materials),
            "forms": sorted(forms), "color": {"family": family, "tone": tone}}


SLIM_CREAM = _variant([("fabric", .98), ("metal", .01)], {"straight", "rounded_arm", "legs_visible"}, "cream", "light")
QUILTED = _variant([("fabric", 1.0)], {"quilted", "chaise", "chaise_left", "modular"}, "cream", "light")
CRESCENT = _variant([("velvet", 1.0)], {"curved"}, "beige", "mid")
OVAL_WALNUT = _variant([("walnut", .55), ("stone", .45)], {"oval", "pedestal", "sculpted"}, "walnut", "dark")
WISHBONE = _variant([("oak", .52), ("fabric", .48)], {"wishbone", "legs_visible"}, "oak", "dark")
GLASS_CHROME = _variant([("glass", .84), ("metal", .16)], {"rectangular"}, "clear", "light")
TALL_OAK = _variant([("oak", .78)], {"doors", "plinth", "straight"}, "oak", "mid")
FRAMED_WALNUT = _variant([("walnut", 1.0)], {"doors", "framed", "straight"}, "walnut", "dark")


def test_style_tags_follow_rules_not_photo_mood():
    assert "nordic" in ft.style_tags(SLIM_CREAM) and "french_classic" not in ft.style_tags(SLIM_CREAM)
    assert "french_classic" in ft.style_tags(QUILTED) and "nordic" not in ft.style_tags(QUILTED)
    assert "french_classic" in ft.style_tags(CRESCENT)
    assert "french_classic" in ft.style_tags(OVAL_WALNUT) and "nordic" not in ft.style_tags(OVAL_WALNUT)
    assert "nordic" in ft.style_tags(WISHBONE)
    assert "modern" in ft.style_tags(GLASS_CHROME)
    assert not {"nordic", "french_classic"} & set(ft.style_tags(GLASS_CHROME))
    assert "nordic" in ft.style_tags(TALL_OAK)
    assert "french_classic" in ft.style_tags(FRAMED_WALNUT)


def test_style_scores_explain_each_feature():
    why = ft.style_why(QUILTED, "french_classic")
    assert "quilted" in why and why["quilted"] > 0


def test_secondary_material_below_share_does_not_count():
    """다리 1%짜리 크롬은 소파의 재질로 치지 않는다."""
    assert ft.features(SLIM_CREAM) >= {"fabric", "cream", "light", "straight"}
    assert "metal" not in ft.features(SLIM_CREAM)
