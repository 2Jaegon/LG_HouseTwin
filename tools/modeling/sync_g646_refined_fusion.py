"""Replace the prior interior base-feature solids with shared r3 profiles.
Always imports the saved working archive into a new document. Input handoff is
untouched. Exterior b36 parametric features and assembly IDs are retained.
"""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib

def run(_context: str):
 repo=Path(__file__).resolve().parents[2];sys.path.insert(0,str(repo/'tools/modeling'))
 importlib.invalidate_caches()
 import g646_detail_specs,g646_parts
 importlib.reload(g646_detail_specs);PARTS=importlib.reload(g646_parts).PARTS
 assert len(PARTS)>300 and any(p.get('shape') for p in PARTS)
 m=repo/'models/lg/refrigerators/G646GBB341.AKOR';path=m/'source/v2/G646GBB341-v2.f3d'
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(path)))
 d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 groups={o.component.name:o.component for o in root.allOccurrences}
 used={p['parent'] or 'interior_fixed' for p in PARTS};tm=adsk.fusion.TemporaryBRepManager.get();profile_count=0
 for group in sorted(used):
  comp=groups[group]
  for feature in reversed(list(comp.features.moveFeatures)):
   if feature.name.startswith('r4_'):assert feature.deleteMe()
  for feature in reversed(list(comp.features.extrudeFeatures)):
   if feature.name.startswith(('r3_','r4_')):assert feature.deleteMe()
  for sk in reversed(list(comp.sketches)):
   if sk.name.startswith(('r3_','r4_')):assert sk.deleteMe()
  for plane in reversed(list(comp.constructionPlanes)):
   if plane.name.startswith(('r3_','r4_')):assert plane.deleteMe()
  for bf in list(comp.features.baseFeatures):
   if bf.name.startswith(('v2_','r3_','r4_')) and bf.name.endswith('_editable_solids'):assert bf.deleteMe()
  parts=[p for p in PARTS if (p['parent'] or 'interior_fixed')==group]
  boxes=[p for p in parts if not p.get('shape')]
  if boxes:
   bf=comp.features.baseFeatures.add();bf.name='r3_'+group+'_editable_solids';assert bf.startEdit()
   for p in boxes:
    lo,hi=p['lo'],p['hi'];center=adsk.core.Point3D.create(*[(a+b)/20 for a,b in zip(lo,hi)])
    ob=adsk.core.OrientedBoundingBox3D.create(center,adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)])
    b=comp.bRepBodies.add(tm.createBox(ob),bf);b.name=p['id'];b.attributes.add('LG_HouseTwin','photo_profile',json.dumps(p))
   assert bf.finishEdit()
  for p in [x for x in parts if x.get('shape')]:
   lo,hi=p['lo'],p['hi'];shape=p['shape']
   axis=1 if shape=='profile_xz' else 0 if shape=='profile_yz' else 2
   base=comp.xZConstructionPlane if axis==1 else comp.yZConstructionPlane if axis==0 else comp.xYConstructionPlane
   sign=getattr(base.geometry.normal,['x','y','z'][axis])
   pin=comp.constructionPlanes.createInput();pin.setByOffset(base,adsk.core.ValueInput.createByReal(lo[axis]/10/sign));plane=comp.constructionPlanes.add(pin);plane.name='r3_'+p['id']+'_plane'
   sk=comp.sketches.add(plane);sk.name='r3_'+p['id']+'_profile';sk.isComputeDeferred=True
   points=[]
   for a,b in p['profile_mm']:
    xyz=[a,lo[1],b] if axis==1 else [lo[0],a,b] if axis==0 else [a,b,lo[2]]
    points.append(sk.modelToSketchSpace(adsk.core.Point3D.create(*[v/10 for v in xyz])))
   for a,b in zip(points,points[1:]+points[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(a,b)
   sk.isComputeDeferred=False
   feature=comp.features.extrudeFeatures.addSimple(sk.profiles.item(0),adsk.core.ValueInput.createByReal((hi[axis]-lo[axis])/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
   feature.name='r3_'+p['id'];feature.bodies.item(0).name=p['id'];feature.bodies.item(0).attributes.add('LG_HouseTwin','photo_profile',json.dumps(p));plane.isLightBulbOn=False;sk.isVisible=False;profile_count+=1
 marker=root.attributes.itemByName('LG_HouseTwin','detail_revision')
 if marker:marker.value='photo-profile-r4'
 else:root.attributes.add('LG_HouseTwin','detail_revision','photo-profile-r4')
 out=m/'source/v2';ex=d.exportManager
 assert ex.execute(ex.createFusionArchiveExportOptions(str(out/'G646GBB341-v2.f3d')))
 assert ex.execute(ex.createSTEPExportOptions(str(out/'G646GBB341-v2.step')))
 result={'shared_parts':len(PARTS),'profile_extrusions':profile_count,'boxes':len(PARTS)-profile_count,'exterior_parametric_features_retained':True,'graphics_only_in_blender':['uv_filter_mark','fresh_mark_left','fresh_mark_right'],'bevels':'Small Blender edge bevels remain a visual finishing approximation; CAD uses the same main profiles and envelopes','status':'Saved editable F3D and STEP; reopen QA follows'}
 (m/'qa/fusion-profile-sync.json').write_text(json.dumps(result,indent=2)+'\n','utf-8');print(json.dumps(result))
