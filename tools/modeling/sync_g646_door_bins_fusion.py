"""Incremental CAD patch of saved r3 profiles: correct exposed door-bin fronts.
Preserves all 68 existing editable profile extrusions, then adds move features
and 24 clear-rim solids. One-off patch of a preserved local draft; fresh clones
should use sync_g646_refined_fusion.py to rebuild from the shared specification.
"""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib,math,hashlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR'
 sys.path.insert(0,str(r/'tools/modeling'));importlib.invalidate_caches()
 import g646_detail_specs,g646_parts
 importlib.reload(g646_detail_specs);parts=importlib.reload(g646_parts).PARTS
 assert len(parts)==345
 draft=r/'tmp/cad-sync-timeout-20261130/G646GBB341-v2.f3d'
 assert draft.exists(),'Local r3 draft missing; use sync_g646_refined_fusion.py instead'
 assert hashlib.sha256(draft.read_bytes()).hexdigest()=='824dea2a9ed3c049483b57f6717ecfaadf4e76d51220a471c224b0e3c9dd9149'
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(draft)))
 d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;groups={o.component.name:o.component for o in root.allOccurrences}
 assert sum(c.bRepBodies.count for c in groups.values())==344
 def move(comp,bodies,mat,name):
  collection=adsk.core.ObjectCollection.create()
  for b in bodies:collection.add(b)
  inp=comp.features.moveFeatures.createInput2(collection);assert inp.defineAsFreeMove(mat)
  feature=comp.features.moveFeatures.add(inp);feature.name=name
 tm=adsk.fusion.TemporaryBRepManager.get();added=0;moves=0
 for group in ['door_upper_left','door_upper_right']:
  comp=groups[group];bodies={b.name:b for b in comp.bRepBodies}
  for sign,suffixes in [(1,('_front','_rim','_front_lower_bead')),(-1,('_back','_back_mount_l','_back_mount_r'))]:
   selected=[b for name,b in bodies.items() if name.startswith('basket_') and name.endswith(suffixes)]
   assert len(selected)==9
   mat=adsk.core.Matrix3D.create();mat.translation=adsk.core.Vector3D.create(0,10*sign,0)
   move(comp,selected,mat,'r4_bin_front_shift' if sign==1 else 'r4_bin_back_mount_shift');moves+=1
  for name,b in list(bodies.items()):
   if name.startswith('basket_') and name.endswith(('_left','_right')):
    box=b.boundingBox;center=adsk.core.Point3D.create((box.minPoint.x+box.maxPoint.x)/2,(box.minPoint.y+box.maxPoint.y)/2,(box.minPoint.z+box.maxPoint.z)/2)
    mat=adsk.core.Matrix3D.create();assert mat.setToRotation(math.pi,adsk.core.Vector3D.create(0,0,1),center)
    move(comp,[b],mat,'r4_'+name+'_front_profile');moves+=1
  extra=[p for p in parts if p['parent']==group and ('_front_edge_' in p['id'] or '_front_side_lip_' in p['id'])]
  assert len(extra)==12
  bf=comp.features.baseFeatures.add();bf.name='r4_'+group+'_edge_editable_solids';assert bf.startEdit()
  for p in extra:
   lo,hi=p['lo'],p['hi'];center=adsk.core.Point3D.create(*[(a+b)/20 for a,b in zip(lo,hi)])
   ob=adsk.core.OrientedBoundingBox3D.create(center,adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)])
   b=comp.bRepBodies.add(tm.createBox(ob),bf);b.name=p['id'];added+=1
  assert bf.finishEdit()
 current={b.name:b for c in groups.values() for b in c.bRepBodies}
 errors=[]
 for p in parts:
  assert p['id'] in current,p['id'];b=current[p['id']];bb=b.boundingBox
  actual=[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10,bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10]
  error=max(abs(a-v) for a,v in zip(actual,p['lo']+p['hi']))
  if error>.05:errors.append({'id':p['id'],'error_mm':error,'actual':actual,'expected':p['lo']+p['hi']})
  attr=b.attributes.itemByName('LG_HouseTwin','photo_profile')
  if attr:attr.value=json.dumps(p)
  else:b.attributes.add('LG_HouseTwin','photo_profile',json.dumps(p))
 assert not errors,json.dumps(errors[:8])
 root.attributes.itemByName('LG_HouseTwin','detail_revision').value='photo-profile-r4'
 ex=d.exportManager
 assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/G646GBB341-v2.f3d')))
 assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/G646GBB341-v2.step')))
 result={'shared_parts':len(parts),'profile_extrusions_retained':68,'new_edge_solids':added,'move_features':moves,'total_CAD_bodies':len(current),'all_shared_envelopes_within_mm':.05,'graphics_only_in_blender':['uv_filter_mark','fresh_mark_left','fresh_mark_right'],'status':'Saved F3D/STEP; reopen validation next','bevel_limit':'Small Blender edge bevels and graphic lettering are visual finishing differences'}
 (m/'qa/fusion-profile-sync.json').write_text(json.dumps(result,indent=2)+'\n','utf-8');print(json.dumps(result))
