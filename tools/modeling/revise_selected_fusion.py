"""Retain own G031 CAD history and add matching hollow/individual detail solids."""
from pathlib import Path
import json,sys,importlib,time
R=Path(__file__).resolve().parents[2]
def run(context):
 import adsk.core,adsk.fusion
 sys.path.insert(0,str(Path(__file__).parent));import selected_parts;importlib.reload(selected_parts);S=selected_parts.build(JOB['sku'])
 M=S.M;exterior=JOB.get('exterior',False);parts=[p for p in S.PARTS if not exterior or p.get('scope')=='exterior'];app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(next((M/'source/baseline').glob('*.f3d')))));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 bodies={b.name:b for c in [root,*[o.component for o in root.allOccurrences]] for b in c.bRepBodies};assert set(bodies)==set(S.BASE);history=d.timeline.count
 def state(stage,n=0):(R/'tmp/priority-20261202/selected-cad-state.json').write_text(json.dumps(dict(stage=stage,processed=n,total=len(parts),time=time.time())),'utf8')

 for id,(lo,hi) in S.BASE.items():
  body=bodies[id];c=body.parentComponent;bb=body.boundingBox;a=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z]];b=[v*10 for v in [bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]];ratios=[(hi[i]-lo[i])/(b[i]-a[i]) for i in range(3)];items=adsk.core.ObjectCollection.create();items.add(body)
  if max(abs(v-1) for v in ratios)>1e-7:
   inp=c.features.scaleFeatures.createInput(items,c.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);c.features.scaleFeatures.add(inp).name='G031_inner_back_clearance_'+id
  offset=[(lo[i]-a[i]*ratios[i])/10 for i in range(3)]
  if max(abs(v) for v in offset)>1e-8:
   tr=adsk.core.Matrix3D.create();tr.translation=adsk.core.Vector3D.create(*offset);inp=c.features.moveFeatures.createInput2(items);inp.defineAsFreeMove(tr);c.features.moveFeatures.add(inp).name='G031_back_placement_'+id
 state('cutting original case/door portals')
 def cut(body,id,a,b):
  c=body.parentComponent;inp=c.constructionPlanes.createInput();inp.setByOffset(c.xYConstructionPlane,adsk.core.ValueInput.createByReal(a[2]/10));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(a[0]/10,a[1]/10,0),adsk.core.Point3D.create(b[0]/10,b[1]/10,0));inp=c.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((b[2]-a[2])/10));inp.participantBodies=[body];feat=c.features.extrudeFeatures.add(inp);feat.name=id;plane.isLightBulbOn=False;sk.isVisible=False
 for id,cuts in S.CUTS.items():
  for i,(a,b) in enumerate(cuts):cut(bodies[id],'G031_'+id+'_opening_'+str(i),a,b)
 groups={};tm=adsk.fusion.TemporaryBRepManager.get()
 for parent in sorted({p['parent'] or 'fixed_details' for p in parts}):
  occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=parent;groups[parent]=occ.component
 for parent,c in groups.items():
  ps=[p for p in parts if (p['parent'] or 'fixed_details')==parent and not p.get('shape')]
  if not ps:continue
  bf=c.features.baseFeatures.add();bf.name='G031_editable_'+parent;assert bf.startEdit()
  for p in ps:
   a,b=p['lo'],p['hi'];ob=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(v+w)/20 for v,w in zip(a,b)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(w-v)/10 for v,w in zip(a,b)]);body=c.bRepBodies.add(tm.createBox(ob),bf);body.name=p['id']
  assert bf.finishEdit()
 profile_groups={}
 for p in parts:
  if p.get('shape'):
   axis=1 if p['shape']=='profile_xz' else 0
   profile_groups.setdefault((p['parent'] or 'fixed_details',axis,p['lo'][axis],p['hi'][axis]),[]).append(p)
 for n,((parent,axis,low,high),ps) in enumerate(profile_groups.items()):
  state('grouped profile extrusions',n);c=groups[parent];base=c.xZConstructionPlane if axis==1 else c.yZConstructionPlane;sign=getattr(base.geometry.normal,['x','y','z'][axis]);inp=c.constructionPlanes.createInput();inp.setByOffset(base,adsk.core.ValueInput.createByReal(low/10/sign));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.name='editable_profiles_'+str(n);sk.isComputeDeferred=True
  for p in ps:
   a=p['lo'];vs=[]
   for x,z in p['profile_mm']:
    xyz=[x,a[1],z] if axis==1 else [a[0],x,z];vs.append(sk.modelToSketchSpace(adsk.core.Point3D.create(*[v/10 for v in xyz])))
   for x,y in zip(vs,vs[1:]+vs[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(x,y)
  sk.isComputeDeferred=False;profiles=adsk.core.ObjectCollection.create()
  for prof in sk.profiles:profiles.add(prof)
  feat=c.features.extrudeFeatures.addSimple(profiles,adsk.core.ValueInput.createByReal((high-low)/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation);feat.name='editable_profile_group_'+str(n)
  assert feat.bodies.count==len(ps),(parent,len(ps),feat.bodies.count)
  unmatched=ps.copy()
  for body in feat.bodies:
   bb=body.boundingBox;actual=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z,bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]];matches=[p for p in unmatched if max(abs(v-w) for v,w in zip(actual,p['lo']+p['hi']))<.05];assert len(matches)==1,(actual,[p['id'] for p in ps]);body.name=matches[0]['id'];unmatched.remove(matches[0])
  plane.isLightBulbOn=False;sk.isVisible=False
 state('exporting');ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(M/'source/v2'/f'{S.MODEL}-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(M/'source/v2'/f'{S.MODEL}-v2.step')))
 (M/'qa/cad-revision.json').write_text(json.dumps(dict(saved=True,stage='closed_exterior_WIP' if exterior else 'exact_source_revision',retained_original_bodies=len(S.BASE),retained_original_history=history,total_bodies=len(S.BASE)+len(parts),profile_count=sum(bool(p.get('shape')) for p in parts),added_details_fully_parametric=False),indent=2)+'\n','utf8');state('saved',len(parts))
