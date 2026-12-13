"""Actual shared-part GLB/Blender probe. Writes only this checkout's work folder."""
import json
from pathlib import Path
import sys

repo=Path(__file__).resolve().parents[2]
scratch=repo/"work/reference-niche"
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
                            "scanned":{"height_m":2.6,"length_m":6 if i%2==0 else 4}}
                            for i,(a,b) in enumerate(zip(points,points[1:]+points[:1]))],"floor":points})
    placements=[]
    for pid,preset,center,base in (("upper","wall_niche",[2,.3],1.5),("cafe","tall_cafe",[3.2,.42],0),("base","base_drawer3",[2,.42],0)):
        cfg=preset_cfg(preset)
        cfg["finish"]={"handle":"push"}
        cab=normalize(cfg)
        if pid!="base":
            cab["ceiling_finish"]=plan_finish(cab,{"mm":2600,"ok":True,"confirmed":True,"origin":"reported"})
        placements.append({"placement_id":pid,"sku":"decor:cab_"+cab["kind"],"cab":cab,
                            "center_xz":center,"base_m":base,"yaw_rad":1.5707963267948966,
                            "size_m":[cab["outer_mm"][k]/1000 for k in "whd"]})
    state={"placements":placements}
    (scratch/"state.json").write_text(json.dumps(state),encoding="utf-8")
    job={"boxes":boxes_for_room(room,state),"state":str(scratch/"state.json")}
    write_glb(job["boxes"],scratch/"niche.glb")
    (scratch/"job.json").write_text(json.dumps(job),encoding="utf-8")
    print("Prepared actual upper niche + empty cafe + ceiling fixture")
else:
    import ast
    import types
    sys.path.insert(0,str(repo/"services/blender-worker/worker/bpy_scripts"))
    source=repo/"services/blender-worker/worker/bpy_scripts/build_scene.py"
    tree=ast.parse(source.read_text(encoding="utf-8"))
    tree.body=[n for n in tree.body if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=="main")]
    scene_module=types.ModuleType("reference_niche_probe")
    scene_module.__file__=str(source)
    exec(compile(tree,str(source),"exec"),scene_module.__dict__)
    job=json.loads((scratch/"job.json").read_text(encoding="utf-8"))
    view={"pos":[3,1.7,3],"target":[2.6,1.5,.3],"fov":60}
    job["camera"]=view
    center,floor,height,inside=scene_module.build(job)
    expected=[b for b in job["boxes"] if b["name"].startswith(("cabinet:","ceiling:"))]
    for part in expected:
        obj=bpy.data.objects[part["name"]]
        assert all(abs(a-b)<1e-5 for a,b in zip(obj.dimensions,(part["size"][0],part["size"][2],part["size"][1])))
        assert all(abs(a-b)<1e-5 for a,b in zip(obj.location,(part["center"][0],-part["center"][2],part["center"][1])))
    assert "cabinet:upper:niche_separator" in bpy.data.objects
    assert "cabinet:upper:niche_divider1" in bpy.data.objects
    assert "cabinet:cafe:niche_bottom" in bpy.data.objects and "cabinet:cafe:niche_top" in bpy.data.objects
    assert not any(o.name.startswith("product_decor:cab_") for o in bpy.data.objects)
    doors=[o for o in bpy.data.objects if o.name.startswith("cabinet:upper:upper_door")]
    assert doors and all(o.location.z-o.dimensions.z/2>=1.716 for o in doors)
    assert any(o.name.startswith("ceiling:upper:") for o in bpy.data.objects)
    print(f"BLENDER NICHE PASS: {len(expected)} exact shared parts; open lower niche/divider; empty cafe; ceiling continuous")
    scene_module.light_and_camera(center,floor,height,None,view,inside)
    scene_module.render_settings("CYCLES")
    scene=bpy.context.scene
    scene.cycles.samples=16
    scene.render.resolution_x,scene.render.resolution_y=600,400
    scene.render.filepath=str(scratch/"niche.png")
    bpy.ops.render.render(write_still=True)
    assert (scratch/"niche.png").stat().st_size>5000
    print("BLENDER NICHE PNG PASS")
