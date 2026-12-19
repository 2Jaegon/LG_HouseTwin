"""Blender를 띄우지 않고 실제 장면 생성 분기의 색과 가상 장 전면을 검증한다."""
import ast
from pathlib import Path
from types import SimpleNamespace as NS

import pytest


SCRIPT = Path(__file__).parents[2] / "services/blender-worker/worker/bpy_scripts/build_scene.py"
SOURCE = SCRIPT.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
BUILD = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "build")


class Vector:
    def __init__(self, values=(0, 0, 0)):
        self.x, self.y, self.z = values

    def __add__(self, other):
        return Vector((self.x + other.x, self.y + other.y, self.z + other.z))


class Rotation:
    def __matmul__(self, vector):
        return vector

    def to_matrix(self):
        return self


def render_branch(boxes, state=None, *, openings=False):
    made, materials = {}, {}

    def box(name, center, size, yaw, material, collection):
        made[name] = NS(material=material)
        return made[name]

    def principled(name, color, **kwargs):
        materials[name] = NS(color=color, **kwargs)
        return materials[name]

    context = {"boxes": boxes, "state": state or {}, "Vector": Vector,
        "gl_to_bl": lambda p: Vector((p[0], -p[2], p[1])), "box": box,
        "principled": principled, "bevel": lambda ob, *args: ob,
        "bpy": NS(data=NS(objects=NS(new=lambda name, data: NS()))),
        "coll": NS(objects=NS(link=lambda ob: None)), "furn": {},
        "host_wall": lambda ob: "wall", "front": set(), "FRAME_W": .05,
        "wall_obs": {"wall": NS(modifiers=NS(new=lambda *args: NS()), rotation_euler=Rotation())},
        "M": {"trim": "trim", "glass": "glass", "door": "door"}}
    loop = next(n for n in BUILD.body if isinstance(n, ast.For)
                and ('"opening", "cut"' in ast.get_source_segment(SOURCE, n.iter) if openings
                     else ast.get_source_segment(SOURCE, n.iter).endswith('b["kind"] == "object")')))
    lin = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "lin")
    exec(compile(ast.Module(body=[lin, loop], type_ignores=[]), str(SCRIPT), "exec"), context)
    return made, materials, context["lin"]


def builtin(name="builtin:a"):
    return {"name": name, "kind": "object", "center": [2, 1.2, 1], "size": [1.2, 2.4, .6], "yaw": 0,
        "extras": {"builtin_parts": [
            {"key": "door_1", "size": [1, 2.3, .018], "center": [0, 1.2, .291], "material": "white"},
            {"key": "top_finish", "size": [1, .02, .6], "center": [0, 2.39, 0], "material": "white"},
            {"key": "back", "size": [1, 2.3, .008], "center": [0, 1.2, -.296], "material": "niche"}]}}


def test_saved_builtin_colors_match_web_roles_without_affecting_another_cabinet():
    state = {"object_colors": {"builtin:a": "#2F5D62"},
             "object_part_colors": {"builtin:a": {"niche": "#4A3528", "door": "#ffffff"}}}
    made, materials, lin = render_branch([builtin(), builtin("builtin:b")], state)
    assert materials["builtin:a_white"].color == lin("#2F5D62")
    assert materials["builtin:a_niche"].color == lin("#4A3528")
    assert made["builtin:a:top_finish"].material.color == lin("#2F5D62")
    assert materials["builtin:b_white"].color == lin("#eeeae2")
    assert materials["builtin:b_niche"].color == lin("#ded9cd")


@pytest.mark.parametrize("state", [{}, {"object_colors": None, "object_part_colors": None},
    {"object_colors": {"builtin:a": None}, "object_part_colors": {"builtin:a": {"niche": None, "door": "#123456"}}}])
def test_reset_or_missing_builtin_colors_keep_defaults_and_ignore_secondary_door_key(state):
    _, materials, lin = render_branch([builtin()], state)
    assert materials["builtin:a_white"].color == lin("#eeeae2")
    assert materials["builtin:a_niche"].color == lin("#ded9cd")


def test_chosen_design_paints_doors_handles_and_splits_ribs():
    o = builtin()
    o["extras"]["builtin_design"] = {"front": {"hex": "#6E4C34", "kind": "wood"}, "metal": {"hex": "#B79A63", "kind": "metal"}}
    o["extras"]["builtin_parts"] += [
        {"key": "handle_1", "size": [.012, .8, .012], "center": [0, 1, .3], "material": "metal"},
        {"key": "gap", "size": [1, 2.3, .002], "center": [0, 1.2, .27], "material": "gap"},
        {"key": "rib_1", "size": [.4, 2.3, .007], "center": [0, 1.2, .29], "material": "white", "ribs": 8}]
    made, materials, lin = render_branch([o])
    assert materials["builtin:a_white"].color == lin("#6E4C34")
    assert materials["builtin:a_metal"].color == lin("#B79A63") and materials["builtin:a_metal"].metal > .5
    assert materials["builtin:a_gap"].color != materials["builtin:a_white"].color
    assert len([k for k in made if k.startswith("builtin:a:rib_1")]) == 8


def opening(kind="opening", closet=False):
    return {"name": "front", "kind": kind, "center": [2, 1.2, 1], "size": [1.2, 2.4, .12],
            "yaw": 0, "extras": {"closet": closet}}


def test_virtual_closet_front_keeps_wall_cut_but_has_no_separate_visible_frame():
    made, _, _ = render_branch([opening(closet=True)], openings=True)
    assert set(made) == {"front_cut"}
    assert made["front_cut"].hide_render is True


@pytest.mark.parametrize("kind,closet,extra", [
    ("opening", False, set()), ("door", False, {"front_leaf"}),
    ("door", True, {"front_leaf"}), ("window", False, {"front_glass", "front_sill", "front_mullion"})])
def test_ordinary_opening_door_and_window_geometry_is_preserved(kind, closet, extra):
    made, _, _ = render_branch([opening(kind, closet)], openings=True)
    assert set(made) == {"front_cut", "front_top", "front_l", "front_r"} | extra
