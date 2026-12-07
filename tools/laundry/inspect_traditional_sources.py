from pathlib import Path
import bpy,json,hashlib
R=Path(__file__).resolve().parents[2];B=R.parent/'LG-Official-Appliances-20261122/handoffs';rows=[]
for batch,g in [('LG-CONTINUATION-20261125-b64','F24-D-glass'),('LG-CONTINUATION-20261125-b63','F19-21-D-glass'),('LG-CONTINUATION-20261125-b63','F19-WDW-round'),('LG-CONTINUATION-20261125-b63','F17-TPR')]:
 root=B/batch/'freestanding'/g;p=root/'blender'/(g+'.blend');before=hashlib.sha256(p.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(p));assert hashlib.sha256(p.read_bytes()).hexdigest()==before
 obj=[{'name':o.name,'type':o.type,'dimensions_m':list(o.dimensions),'parent':o.parent.name if o.parent else None} for o in bpy.data.objects];materials=[m.name for m in bpy.data.materials]
 native=root/'cad'/(g+'.f3d');step=root/'cad'/(g+'.step')
 rows.append({'family':g,'source_blend':str(p),'source_blend_sha256':before,'source_f3d':str(native),'source_f3d_sha256':hashlib.sha256(native.read_bytes()).hexdigest(),'source_step':str(step),'source_step_sha256':hashlib.sha256(step.read_bytes()).hexdigest(),'source_unchanged':True,'door_hinge_node_present':bpy.data.objects.get('DoorHinge') is not None,'animation_count':len(bpy.data.actions),'objects':obj,'materials':materials,'reuse_decision':'Reuse edited native exterior family as baseline. Separate moving door, hollow body/drum, latch and photo-specific materials need new review; original closed assets are not release-ready.'})
q=R/'docs/laundry/expansion-60/batch-05';q.mkdir(parents=True,exist_ok=True);(q/'source-inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')
print('FOUR_PRIOR_SOURCE_FAMILIES_INSPECTED_READ_ONLY',[(r['family'],len(r['objects']),r['door_hinge_node_present']) for r in rows])
