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
    from recommender.island_finish import plan_rear_finish
    from recommender.runs import preset_cfg
    from worker.glb import boxes_for_room,write_glb
    points = [[0,0],[8,0],[8,6],[0,6]]
    room = Room.model_validate({"walls":[{"wall_id":f"w{i}","start":a,"end":b,"thickness_m":.1,
                               "scanned":{"height_m":2.6,"length_m":8 if i%2==0 else 6}}
                              for i,(a,b) in enumerate(zip(points,points[1:]+points[:1]))],"floor":points})
    cab = normalize({"kind":"hood_cab"})
    cab["ceiling_finish"] = plan_finish(cab,{"mm":2800,"ok":True,"confirmed":True,"origin":"reported"})
    island = normalize({"kind":"cooktop_base","parts":{"island":True},"worktop_extension_parts":[
                        {"name":"seat_rear_top","box":[-400,880,-600,400,910,-300]}]})
    island["rear_finish"] = plan_rear_finish(island,seating_overhang_mm=300)
    dishwasher = normalize({"kind":"dishwasher","outer_mm":{"w":636,"h":910,"d":600},"parts":{"island":True,"toe_kick":80}})
    dishwasher["rear_finish"] = plan_rear_finish(dishwasher,appliance_rear_z_mm=-300)
    glass = normalize(preset_cfg("wall_glass"))
    pantry = normalize(preset_cfg("tall_pullout"))
    drawers = normalize(preset_cfg("base_drawer3"))
    state = {"kitchen":{"ceiling_mm":2800}, "kitchen_assembly":{"zone_id":"chosen","zone_polygon_m":[[1,1],[5,1],[5,2],[3,2],[3,4],[1,4]]},
             "placements":[{"placement_id":"hood","sku":"decor:cab_hood_cab","cab":cab,"size_m":[.6,.4,.35],
                            "center_xz":[2,.3],"yaw_rad":1.5707963267948966,"base_m":1.6},
                           {"placement_id":"island","sku":"decor:cab_cooktop_base","cab":island,"size_m":[.8,.91,.6],
                            "center_xz":[3,3],"yaw_rad":1.5707963267948966,"base_m":0},
                           {"placement_id":"dw_host","sku":"decor:cab_dishwasher","cab":dishwasher,"size_m":[.636,.91,.6],
                            "center_xz":[5,3],"yaw_rad":1.5707963267948966,"base_m":0},
                           {"placement_id":"dw","sku":"SELECTED_DW_TEST","in_cab":"dw_host","size_m":[.598,.815,.6],
                            "center_xz":[5,3],"yaw_rad":1.5707963267948966,"base_m":.06},
                           {"placement_id":"glass","sku":"decor:cab_glass_wall","cab":glass,"size_m":[.6,.6,.37],
                            "center_xz":[6.8,.5],"yaw_rad":1.5707963267948966,"base_m":1.5},
                           {"placement_id":"pantry","sku":"decor:cab_tall","cab":pantry,"size_m":[.4,2.28,.6],
                            "center_xz":[7.2,4.8],"yaw_rad":1.5707963267948966,"base_m":0},
                           {"placement_id":"drawers","sku":"decor:cab_base","cab":drawers,"size_m":[.6,.91,.6],
                            "center_xz":[6.8,2],"yaw_rad":1.5707963267948966,"base_m":0}]}
    (scratch/"state.json").write_text(json.dumps(state),encoding="utf-8")
    job = {"boxes":boxes_for_room(room,state),"state":str(scratch/"state.json")}
    glb = write_glb(job["boxes"],scratch/"probe.glb").read_bytes()
    import struct
    doc = json.loads(glb[20:20+struct.unpack("<I",glb[12:16])[0]])
    counts = {pid:len([n for n in doc["nodes"] if n["name"].startswith(f"cabinet:{pid}:")])
              for pid in ("glass","pantry","drawers")}
    assert all(n>8 for n in counts.values())
    glass_node = next(n for n in doc["nodes"] if n["name"]=="cabinet:glass:door1_glass")
    primitive = doc["meshes"][glass_node["mesh"]]["primitives"][0]
    material = doc["materials"][primitive["material"]]
    assert material["alphaMode"]=="BLEND" and material["pbrMetallicRoughness"]["baseColorFactor"][3]==.12
    assert glass_node["scale"]==[.552,.552,.004]
    assert not any(n["name"] in {"product:decor:cab_glass_wall","product:decor:cab_tall"} for n in doc["nodes"])
    print("GLB BODY PASS (separate mesh parts):",counts,"glass alpha=.12 thickness=4mm")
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
    center,floor,ceiling_h,inside = build_scene.build(job)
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
    expected=[b for b in job["boxes"] if b.get("part")=="ceiling_finish" or b.get("extras",{}).get("worktop_extension") or b.get("extras",{}).get("rear_finish")]
    assert expected
    for part in expected:
        o = bpy.data.objects[part["name"]]
        assert all(abs(a-b)<1e-5 for a,b in zip(o.dimensions,(part["size"][0],part["size"][2],part["size"][1])))
        assert all(abs(a-b)<1e-5 for a,b in zip(o.location,(part["center"][0],-part["center"][2],part["center"][1])))
    rear = bpy.data.objects["worktop:island:seat_rear_top"]
    assert abs(rear.location.z-.895)<1e-5 and abs(rear.location.y+2.55)<1e-5
    assert "rear:dw_host:rear_counter" in bpy.data.objects
    assert "rear:island:rear_counter" not in bpy.data.objects  # 300mm 좌석 상판과 중복하지 않는다.
    dw = bpy.data.objects["product_SELECTED_DW_TEST"]
    assert all(abs(a-b)<1e-5 for a,b in zip(dw.dimensions,(.598,.6,.815)))
    bodies = [b for b in job["boxes"] if b["name"].startswith(("cabinet:","assembly:"))]
    for part in bodies:
        obj = bpy.data.objects[part["name"]]
        assert all(abs(a-b)<1e-5 for a,b in zip(obj.dimensions,(part["size"][0],part["size"][2],part["size"][1])))
        assert all(abs(a-b)<1e-5 for a,b in zip(obj.location,(part["center"][0],-part["center"][2],part["center"][1])))
    assert "product_decor:cab_glass_wall" not in bpy.data.objects and "product_decor:cab_tall" not in bpy.data.objects
    glass = bpy.data.objects["cabinet:glass:door1_glass"]
    shader = glass.data.materials[0].node_tree.nodes["Principled BSDF"]
    assert abs(shader.inputs["Alpha"].default_value-.12)<1e-6
    assert abs(shader.inputs["Transmission Weight"].default_value-.88)<1e-6
    assert "cabinet:glass:shelf1" in bpy.data.objects
    assert all(f"cabinet:pantry:shelf{i}" in bpy.data.objects for i in range(1,6))
    assert all(f"cabinet:drawers:drawer{i}" in bpy.data.objects for i in range(1,4))
    print(f"BLENDER BODY PASS: {len(bodies)} exact body parts; transparent glass/frame/shelves; pantry pullout; three drawers")
    print(f"BLENDER CEILING PASS: polygon area={patch_area}; selected hole open; outside roof preserved; {len(expected)} exact finish parts")
    # Real render smoke check, isolated output. Installation state is not inferred from geometry.
    build_scene.light_and_camera(center,floor,ceiling_h,None,{"pos":[7.8,2,2.8],"target":[6.8,1.7,.5],"fov":50},inside)
    build_scene.render_settings("CYCLES")
    scene = bpy.context.scene
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.render.resolution_x,scene.render.resolution_y = 480,320
    scene.render.filepath = str(scratch/"cabinet-probe.png")
    bpy.ops.render.render(write_still=True)
    assert (scratch/"cabinet-probe.png").stat().st_size>5000
    print("BLENDER PNG PASS: 480x320 actual Cycles render")
