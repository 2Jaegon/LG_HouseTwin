"""한 번의 실제 GLB/Blender 부재 검증. 이 checkout의 work/에만 출력한다."""
import json
from pathlib import Path
import sys

repo=Path(__file__).resolve().parents[2]
scratch=repo/"work/kitchen-v2-cabinets"
scratch.mkdir(parents=True,exist_ok=True)
try:
    import bpy
except ImportError:
    sys.path[:0]=[str(repo/"services"/p) for p in ("core","recommender","blender-worker")]
    from core.models import Room
    from recommender.cabinet import normalize
    from recommender.runs import preset_cfg
    from recommender.ceiling_finish import plan_finish
    from worker.glb import boxes_for_room,write_glb
    points=[[0,0],[6,0],[6,4],[0,4]]
    room=Room.model_validate({"walls":[{"wall_id":f"w{i}","start":a,"end":b,"thickness_m":.1,
                            "scanned":{"height_m":2.85,"length_m":6 if i%2==0 else 4}}
                            for i,(a,b) in enumerate(zip(points,points[1:]+points[:1]))],"floor":points})
    placements=[]
    for pid,preset,center in (("display","display_tall",[1.1,.3]),("upper","wall_door",[2.3,.3]),
                              ("fridge","bay_fridge",[3.5,.42]),("chimney","hood_chimney",[4.6,.3]),("hidden","bay_hood",[5.35,.3])):
        cfg=preset_cfg(preset)
        cfg["finish"]={"handle":"push"}
        cab=normalize(cfg)
        cab["ceiling_finish"]=plan_finish(cab,{"mm":2850,"ok":True,"confirmed":False,"origin":"scan"})
        placements.append({"placement_id":pid,"sku":"decor:cab_"+cab["kind"],"cab":cab,
                            "center_xz":center,"base_m":cab.get("base_mm",0)/1000,"yaw_rad":1.5707963267948966,
                            "size_m":[cab["outer_mm"][k]/1000 for k in "whd"]})
    state={"placements":placements}
    (scratch/"state.json").write_text(json.dumps(state),encoding="utf-8")
    job={"boxes":boxes_for_room(room,state),"state":str(scratch/"state.json")}
    write_glb(job["boxes"],scratch/"details.glb")
    (scratch/"job.json").write_text(json.dumps(job),encoding="utf-8")
    print("Prepared actual ceiling storage, frame display and two hood forms")
else:
    import ast
    import types
    sys.path.insert(0,str(repo/"services/blender-worker/worker/bpy_scripts"))
    source=repo/"services/blender-worker/worker/bpy_scripts/build_scene.py"
    tree=ast.parse(source.read_text(encoding="utf-8"))
    tree.body=[n for n in tree.body if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=="main")]
    module=types.ModuleType("kitchen_v2_cabinet_probe")
    module.__file__=str(source)
    exec(compile(tree,str(source),"exec"),module.__dict__)
    job=json.loads((scratch/"job.json").read_text(encoding="utf-8"))
    view={"pos":[3.3,1.9,5.3],"target":[3.3,1.65,.3],"fov":66}
    job["camera"]=view
    center,floor,height,inside=module.build(job)
    expected=[b for b in job["boxes"] if b["name"].startswith(("cabinet:","ceiling:"))]
    for part in expected:
        obj=bpy.data.objects[part["name"]]
        assert all(abs(a-b)<1e-5 for a,b in zip(obj.dimensions,(part["size"][0],part["size"][2],part["size"][1]))),part["name"]
        assert all(abs(a-b)<1e-5 for a,b in zip(obj.location,(part["center"][0],-part["center"][2],part["center"][1]))),part["name"]
        if part.get("material",{}).get("emissive"):
            shader=obj.active_material.node_tree.nodes.get("Principled BSDF")
            assert shader.inputs["Emission Strength"].default_value>0
    assert any(o.name.startswith("ceiling:upper:ceiling_m0_side_l") for o in bpy.data.objects)
    assert "cabinet:display:display_light_l" in bpy.data.objects
    assert "cabinet:chimney:hood_duct_l" in bpy.data.objects
    assert not any(o.name.startswith("cabinet:chimney:door") for o in bpy.data.objects)
    assert "cabinet:hidden:door1" in bpy.data.objects
    print(f"BLENDER DETAIL PASS: {len(expected)} shared-part centers/sizes; storage/frame/glass/light/hoods")
    module.light_and_camera(center,floor,height,None,view,inside)
    module.render_settings("CYCLES")
    scene=bpy.context.scene
    scene.cycles.samples=12
    scene.render.resolution_x,scene.render.resolution_y=800,500
    scene.render.filepath=str(scratch/"details.png")
    bpy.ops.render.render(write_still=True)
    assert (scratch/"details.png").stat().st_size>5000
    print("BLENDER DETAIL PNG PASS")
