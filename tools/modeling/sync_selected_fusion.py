"""Update saved continued CAD for reviewed detail fixes; retain all original bodies/history."""
from pathlib import Path
import json,sys,importlib
R=Path(__file__).resolve().parents[2]
def run(context):
 import adsk.core,adsk.fusion
 sys.path.insert(0,str(Path(__file__).parent));import selected_parts;S=importlib.reload(selected_parts).build(JOB['sku']);M=S.M;app=adsk.core.Application.get();p=M/'source/v2'/f'{S.MODEL}-v2.f3d';app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 components=[root,*[o.component for o in root.allOccurrences]];bodies={b.name:b for c in components for b in c.bRepBodies};want={**S.BASE,**{p['id']:[p['lo'],p['hi']] for p in S.PARTS}};before=len(bodies);changed=[]
 old_header=bool('upper_display' in bodies and bodies['upper_display'].boundingBox.minPoint.y*10<-340 and S.FAMILY=='side-by-side')
 for name in list(bodies):
  if name not in want:
   assert name.startswith('multi_corner_') and name not in S.BASE,name;bodies[name].deleteMe();del bodies[name]
 for name,body in list(bodies.items()):
  lo,hi=want[name];bb=body.boundingBox;a=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z]];b=[v*10 for v in [bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]]
  if max(abs(x-y) for x,y in zip(a+b,lo+hi))<.001:continue
  c=body.parentComponent;ratios=[(hi[i]-lo[i])/(b[i]-a[i]) for i in range(3)];items=adsk.core.ObjectCollection.create();items.add(body)
  if max(abs(v-1) for v in ratios)>1e-8:
   inp=c.features.scaleFeatures.createInput(items,c.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);c.features.scaleFeatures.add(inp).name='reviewed_detail_size_'+name
  offset=[(lo[i]-a[i]*ratios[i])/10 for i in range(3)]
  if max(abs(x) for x in offset)>1e-8:
   tr=adsk.core.Matrix3D.create();tr.translation=adsk.core.Vector3D.create(*offset);inp=c.features.moveFeatures.createInput2(items);inp.defineAsFreeMove(tr);c.features.moveFeatures.add(inp).name='reviewed_detail_position_'+name
  changed.append(name)
 if old_header:
  body=bodies['BodyCaseReused'];c=body.parentComponent;a,b=[-184,-345,1752],[184,-322,1780];inp=c.constructionPlanes.createInput();inp.setByOffset(c.xYConstructionPlane,adsk.core.ValueInput.createByReal(a[2]/10));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(a[0]/10,a[1]/10,0),adsk.core.Point3D.create(b[0]/10,b[1]/10,0));inp=c.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((b[2]-a[2])/10));inp.participantBodies=[body];c.features.extrudeFeatures.add(inp).name='reviewed_header_recess';plane.isLightBulbOn=False;sk.isVisible=False
 missing=[p for p in S.PARTS if p['id'] not in bodies];tm=adsk.fusion.TemporaryBRepManager.get();groups={c.name:c for c in components}
 for parent in sorted({p['parent'] or 'fixed_details' for p in missing}):
  if parent not in groups:occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=parent;groups[parent]=occ.component
  c=groups[parent];bf=c.features.baseFeatures.add();bf.name='reviewed_missing_details';assert bf.startEdit()
  for p in [p for p in missing if (p['parent'] or 'fixed_details')==parent]:
   assert not p.get('shape'),p['id'];a,b=p['lo'],p['hi'];ob=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(x+y)/20 for x,y in zip(a,b)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(y-x)/10 for x,y in zip(a,b)]);body=c.bRepBodies.add(tm.createBox(ob),bf);body.name=p['id']
  assert bf.finishEdit()
 ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(p:=M/'source/v2'/f'{S.MODEL}-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(M/'source/v2'/f'{S.MODEL}-v2.step')))
 q=json.loads((M/'qa/cad-revision.json').read_text('utf8'));q.update(stage='interior_motion_revision',total_bodies=len(want),saved=True,review_sync=dict(previous_bodies=before,changed=changed,added=[p['id'] for p in missing],header_recess_added=old_header));(M/'qa/cad-revision.json').write_text(json.dumps(q,indent=2)+'\n','utf8')
