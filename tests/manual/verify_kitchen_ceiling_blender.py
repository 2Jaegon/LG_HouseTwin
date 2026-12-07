"""Reproduce actual mesh checks: python this_file.py; blender -b -P this_file.py.

Writes only work/ceiling-blender inside the checkout. No credentials or render service.
"""
import json
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
scratch = repo / "work" / "ceiling-blender"
scratch.mkdir(parents=True, exist_ok=True)
try:
    import bpy
except ImportError:
    sys.path[:0] = [str(repo / "services" / p) for p in ("core", "recommender", "blender-worker")]
    from core.models import Room
    from recommender.cabinet import normalize
    from recommender.ceiling_finish import plan_finish
    from worker.glb import boxes_for_room
    points = [[0,0],[8,0],[8,6],[0,6]]
    room = Room.model_validate({"walls":[{"wall_id":f"w{i}","start":a,"end":b,"thickness_m":.1,
                               "scanned":{"height_m":2.6,"length_m":8 if i%2==0 else 6}}
                              for i,(a,b) in enumerate(zip(points,points[1:]+points[:1]))],"floor":points})
    cab = normalize({"kind":"hood_cab"})
    cab["ceiling_finish"] = plan_finish(cab,{"mm":2800,"ok":True,"confirmed":True,"origin":"reported"})
    island = normalize({"kind":"cooktop_base","parts":{"island":True},"worktop_extension_parts":[
                        {"name":"seat_rear_top","box":[-400,880,-600,400,910,-300]}]})
    state = {"kitchen":{"ceiling_mm":2800}, "kitchen_assembly":{"zone_id":"chosen","zone_polygon_m":[[1,1],[5,1],[5,2],[3,2],[3,4],[1,4]]},
             "placements":[{"placement_id":"hood","sku":"decor:cab_hood_cab","cab":cab,"size_m":[.6,.4,.35],
                            "center_xz":[2,.3],"yaw_rad":1.5707963267948966,"base_m":1.6},
                           {"placement_id":"island","sku":"decor:cab_cooktop_base","cab":island,"size_m":[.8,.91,.6],
                            "center_xz":[3,3],"yaw_rad":1.5707963267948966,"base_m":0}]}
    (scratch/"state.json").write_text(json.dumps(state),encoding="utf-8")
    job = {"boxes":boxes_for_room(room,state),"state":str(scratch/"state.json")}
    (scratch/"job.json").write_text(json.dumps(job),encoding="utf-8")
    print("Prepared isolated Blender ceiling fixture")
else:
    sys.path.insert(0,str(repo/"services/blender-worker/worker/bpy_scripts"))
    import ast
    import types
    source = repo/"services/blender-worker/worker/bpy_scripts/build_scene.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    tree.body = [n for n in tree.body if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=="main")]
    build_scene = types.ModuleType("ceiling_scene_verification")
    build_scene.__file__ = str(source)
    exec(compile(tree,str(source),"exec"),build_scene.__dict__)
    from mathutils import Vector
    job = json.loads((scratch/"job.json").read_text(encoding="utf-8"))
    job["camera"]={"pos":[2,1.5,3],"target":[2,1.5,1],"fov":70}
    build_scene.build(job)
    patch = bpy.data.objects["kitchen_ceiling"]
    assert all(abs(v.co.z-2.8)<1e-6 for v in patch.data.vertices)
    patch_area = sum(p.area for p in patch.data.polygons)
    assert abs(patch_area-8)<1e-5, patch_area
    roof = bpy.data.objects["ceiling"]
    evaluated = roof.evaluated_get(bpy.context.evaluated_depsgraph_get())
    inv = evaluated.matrix_world.inverted()
    hit_inside = evaluated.ray_cast(inv@Vector((2,-2,2.3)),inv.to_3x3()@Vector((0,0,1)))[0]
    hit_outside = evaluated.ray_cast(inv@Vector((6,-3,2.3)),inv.to_3x3()@Vector((0,0,1)))[0]
    assert not hit_inside and hit_outside, (hit_inside,hit_outside)
    expected=[b for b in job["boxes"] if b.get("part")=="ceiling_finish" or b.get("extras",{}).get("worktop_extension")]
    assert expected
    for part in expected:
        o = bpy.data.objects[part["name"]]
        assert all(abs(a-b)<1e-5 for a,b in zip(o.dimensions,(part["size"][0],part["size"][2],part["size"][1])))
    rear = bpy.data.objects["worktop:island:seat_rear_top"]
    assert abs(rear.location.z-.895)<1e-5 and abs(rear.location.y+2.55)<1e-5
    print(f"BLENDER CEILING PASS: polygon area={patch_area}; selected hole open; outside roof preserved; {len(expected)} exact finish parts")
