import pytest

from core.kitchen_vision_geometry import align_fridge_door, authored_spec, l_counter_gap, normalize_layout_label, reference_match


OPTIONS = [{"wall_id": "w0", "length_mm": 6300, "ranges_mm": [[200, 5000], [5200, 5900]]}]


def build(proposal):
    return authored_spec(proposal, required_roles=["tall", "sink", "dishwasher", "cooktop"],
                         wall_options=OPTIONS, base_spec={"scope": "kitchen", "conditions_revision": "live"})


def test_wall_inset_is_relative_to_selected_kitchen_wall_run():
    spec = build({"layout": "straight", "walls": [{"wall_id": "w0", "inset_start_mm": 150, "inset_end_mm": 200,
                                                   "roles": ["sink", "cooktop", "dishwasher", "tall"]}]})
    wall = spec["walls"][0]
    assert wall["span_mm"] == [350, 4800]
    assert wall["tall_side"] == "r"
    assert wall["base_order"] == ["sink", "cooktop", "dishwasher"]


def test_island_keeps_program_and_exact_center():
    spec = build({"layout": "island", "walls": [{"wall_id": "w0", "roles": ["tall", "sink", "dishwasher"]}],
                  "island_function": "cooktop", "island_center_m": [1.914, -0.24], "island_size_mm": [2200, 900],
                  "island_shape": "rectangle", "island_alignment": "parallel"})
    assert spec["island_center_m"] == [1.914, -0.24]
    assert spec["island_function"] == "cooktop"
    assert spec["movement_priority"] == "advisory"


def test_model_cannot_duplicate_a_selected_function():
    with pytest.raises(ValueError, match="정확히 한 번"):
        build({"layout": "island",
               "walls": [{"wall_id": "w0", "roles": ["tall", "sink", "dishwasher", "cooktop"]}],
               "island_function": "cooktop"})


def test_l_match_measures_built_counters_not_whole_walls():
    from math import pi

    def run(wall, center, angle):
        box = {"center_xz": center, "size_m": [2, .03, .6], "yaw_rad": angle}
        return {"wall_id": wall, "finishes": {"countertops": [{"box": box}]}}

    scene = {"kitchen_assembly": {"runs": [run("a", [0, 0], pi/2), run("b", [1.3, 1.3], 0)]}}
    assert l_counter_gap(scene, {"a", "b"}) < .001
    scene["kitchen_assembly"]["runs"][1] = run("b", [1.3, 2.3], 0)
    assert l_counter_gap(scene, {"a", "b"}) > .9
    scene["kitchen_assembly"]["runs"][1] = run("b", [1.3, 1.3], pi/2)
    assert l_counter_gap(scene, {"a", "b"}) is None


def test_facing_island_uses_the_model_geometry_when_label_says_galley():
    from core.kitchen_design import island_program

    proposal = {"layout": "galley", "walls": [{"wall_id": "w0", "roles": ["tall"]}],
                "island_function": "mixed", "island_center_m": [1.914, -0.24], "island_size_mm": [2200, 900],
                "island_shape": "rectangle", "island_alignment": "parallel", "island_order": "cooktop_then_sink"}
    spec = build(normalize_layout_label(proposal))
    assert spec["layout"] == "island" and spec["island_center_m"] == proposal["island_center_m"]
    assert normalize_layout_label({**proposal, "layout": "straight"})["layout"] == "island"
    match = reference_match({"shape": "island", "sink": "island", "cooktop": "island",
                             "island_direction": "parallel", "island_top_id": "steel_brushed",
                             "island_order": "cooktop_then_sink"},
                            {**spec, "island_top_id": "steel_brushed"})
    assert match["matched"] == 6 and match["score"] == 1
    items = {role: {"w": width, "d": 600} for role, width in (("sink", 800), ("dishwasher", 600), ("cooktop", 600))}
    program = island_program("mixed", items, role_order=spec["island_order"])
    assert [m["role"] for m in program["modules"] if m["role"] in items] == ["cooktop", "dishwasher", "sink"]


def test_measured_door_correction_keeps_wall_order_and_island_geometry():
    roles = ["sink", "dishwasher", "tall"]
    proposal = {"layout": "island", "walls": [{"wall_id": "w0", "roles": roles, "inset_end_mm": 150}],
                "island_function": "cooktop", "island_center_m": [2.5, 2.2]}
    apps = {"fridges": [{"sku": "G646GBB341"}]}
    issue = {"code": "appliance_motion_wall", "sku": "G646GBB341", "direction": "right", "trial_shift_mm": 46}
    adjusted = align_fridge_door(proposal, [issue], apps)
    assert adjusted["walls"] == [{"wall_id": "w0", "roles": roles, "inset_end_mm": 201}]
    assert adjusted["island_center_m"] == proposal["island_center_m"]
    assert proposal["walls"][0]["inset_end_mm"] == 150
    assert align_fridge_door(proposal, [{**issue, "trial_shift_mm": 150}], apps) is None
    assert align_fridge_door(proposal, [{**issue, "direction": "left"}], apps) is None
