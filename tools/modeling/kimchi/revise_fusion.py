"""Continue native history in imported archives, add matching cavity/profile solids, save/reopen."""
from pathlib import Path
import json,sys,math
R=Path(__file__).resolve().parents[3]
def run(context):
 import adsk.core,adsk.fusion
 import importlib.util
 spec=importlib.util.spec_from_file_location('housetwin_kimchi_parts_20261203',str(Path(__file__).parent/'parts.py'));parts=importlib.util.module_from_spec(spec);spec.loader.exec_module(parts);build=parts.build;read=parts.read;write=parts.write;sha=parts.sha;D=parts.D
 app=adsk.core.Application.get();prior=app.activeDocument;exterior=globals().get('EXTERIOR',False);only=globals().get('ONLY')
 def rows(d):return {b.name:[v*10 for v in [b.boundingBox.minPoint.x,b.boundingBox.minPoint.y,b.boundingBox.minPoint.z,b.boundingBox.maxPoint.x,b.boundingBox.maxPoint.y,b.boundingBox.maxPoint.z]] for c in [d.rootComponent,*[o.component for o in d.rootComponent.allOccurrences]] for b in c.bRepBodies}
 for it in read(D/'selection.json')['models']:
  if only and it['sku']!=only:continue
  S=build(it['sku']);m=S.M;write(R/'tmp/kimchi-20261203/native-active.json',dict(sku=it['sku'],stage='import and edit'));file=m/'source/v1'/(it['model']+'-v1.f3d');source=next((m/'source/baseline').glob('*.f3d'));doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(source)));d=adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'));root=d.rootComponent;history=d.timeline.count
  before_ids=set(rows(d));assert set(S.BASE)<=before_ids
  if not (m/'qa/baseline-cad.json').exists():write(m/'qa/baseline-cad.json',dict(sku=it['sku'],source=str(source),actual_Fusion_import=True,history=history,parts=[dict(id=n,lo=v[:3],hi=v[3:]) for n,v in rows(d).items()],parameters=[dict(name=p.name,expression=p.expression) for p in d.userParameters]))
  for name,v in zip(['product_width','product_height','product_depth'],S.C['whd_mm']):
   p=d.userParameters.itemByName(name)
   if p:p.expression=str(v)+' mm'
  d.computeAll();bodies={b.name:b for c in [root,*[o.component for o in root.allOccurrences]] for b in c.bRepBodies}
  for name,(lo,hi) in S.BASE.items():
   body=bodies[name];c=body.parentComponent;bb=body.boundingBox;a=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z]];b=[v*10 for v in [bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]];ratios=[(hi[i]-lo[i])/(b[i]-a[i]) for i in range(3)];coll=adsk.core.ObjectCollection.create();coll.add(body)
   if max(abs(v-w) for v,w in zip(a+b,lo+hi))<.02:continue
   if max(abs(v-1) for v in ratios)>1e-6:
    inp=c.features.scaleFeatures.createInput(coll,c.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);c.features.scaleFeatures.add(inp).name='Kimchi_photo_refit_'+name
   offset=[(lo[i]-a[i]*ratios[i])/10 for i in range(3)]
   if max(abs(v) for v in offset)>1e-7:
    tr=adsk.core.Matrix3D.create();tr.translation=adsk.core.Vector3D.create(*offset);inp=c.features.moveFeatures.createInput2(coll);inp.defineAsFreeMove(tr);c.features.moveFeatures.add(inp).name='Kimchi_photo_position_'+name
  if not exterior:
   for name,holes in S.CUTS.items():
    body=bodies[name];c=body.parentComponent
    for i,(a,b) in enumerate(holes):
     inp=c.constructionPlanes.createInput();inp.setByOffset(c.xYConstructionPlane,adsk.core.ValueInput.createByReal(a[2]/10));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(a[0]/10,a[1]/10,0),adsk.core.Point3D.create(b[0]/10,b[1]/10,0));inp=c.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((b[2]-a[2])/10));inp.participantBodies=[body];c.features.extrudeFeatures.add(inp).name='Kimchi_cavity_'+name+'_'+str(i);plane.isLightBulbOn=False;sk.isVisible=False
   groups={}
   for parent in sorted({p['parent'] or 'fixed_details' for p in S.PARTS}):
    c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=parent;groups[parent]=c
   tm=adsk.fusion.TemporaryBRepManager.get()
   for parent,c in groups.items():
    ps=[p for p in S.PARTS if (p['parent'] or 'fixed_details')==parent and not p.get('shape')]
    if not ps:continue
    bf=c.features.baseFeatures.add();bf.name='Kimchi_editable_'+parent;assert bf.startEdit()
    for p in ps:
     a,b=p['lo'],p['hi'];ob=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(v+w)/20 for v,w in zip(a,b)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(w-v)/10 for v,w in zip(a,b)]);body=c.bRepBodies.add(tm.createBox(ob),bf);body.name=p['id']
    assert bf.finishEdit()
   batches={}
   for p in S.PARTS:
    if p.get('shape'):batches.setdefault((p['parent'] or 'fixed_details',p['lo'][0],p['hi'][0]),[]).append(p)
   for i,((parent,low,high),ps) in enumerate(batches.items()):
    c=groups[parent];base=c.yZConstructionPlane;sign=base.geometry.normal.x;inp=c.constructionPlanes.createInput();inp.setByOffset(base,adsk.core.ValueInput.createByReal(low/10/sign));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.name='Kimchi_molded_profiles_'+str(i);sk.isComputeDeferred=True
    for p in ps:
     vs=[sk.modelToSketchSpace(adsk.core.Point3D.create(low/10,y/10,z/10)) for y,z in p['profile_mm']]
     for a,b in zip(vs,vs[1:]+vs[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(a,b)
    sk.isComputeDeferred=False;profiles=adsk.core.ObjectCollection.create()
    for prof in sk.profiles:profiles.add(prof)
    feat=c.features.extrudeFeatures.addSimple(profiles,adsk.core.ValueInput.createByReal((high-low)/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation);assert feat.bodies.count==len(ps)
    unmatched=ps.copy()
    for body in feat.bodies:
     bb=body.boundingBox;actual=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z,bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]];matches=[p for p in unmatched if max(abs(v-w) for v,w in zip(actual,p['lo']+p['hi']))<.05];assert len(matches)==1,(actual,ps);body.name=matches[0]['id'];unmatched.remove(matches[0])
    plane.isLightBulbOn=False;sk.isVisible=False
  root.attributes.add('HouseTwin','SKU',it['sku']);root.attributes.add('HouseTwin','physical_path','unverified_visualization_only');ex=d.exportManager
  write(R/'tmp/kimchi-20261203/native-active.json',dict(sku=it['sku'],stage='export F3D and STEP'));assert ex.execute(ex.createFusionArchiveExportOptions(str(file)));step=file.with_suffix('.step');assert ex.execute(ex.createSTEPExportOptions(str(step)));closed=rows(d);doc.close(False)
  write(R/'tmp/kimchi-20261203/native-active.json',dict(sku=it['sku'],stage='reopen saved archive'));saved_doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(file)));d2=adsk.fusion.Design.cast(saved_doc.products.itemByProductType('DesignProductType'));reopened=rows(d2);assert set(closed)==set(reopened);assert max(abs(v-w) for n in closed for v,w in zip(closed[n],reopened[n]))<.05
  changed=None;direct_edit=False
  # Exterior stage already checked inherited parameter behavior. Final details use a
  # direct editable native feature and reversal without recomputing every old sketch.
  body=next(b for c in [d2.rootComponent,*[o.component for o in d2.rootComponent.allOccurrences]] for b in c.bRepBodies if b.name in ['BodyCase','ChestCase','ChestCaseReused']);component=body.parentComponent;coll=adsk.core.ObjectCollection.create();coll.add(body);width=body.boundingBox.maxPoint.x-body.boundingBox.minPoint.x;inp=component.features.scaleFeatures.createInput(coll,component.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(adsk.core.ValueInput.createByReal(1+.1/width),adsk.core.ValueInput.createByReal(1),adsk.core.ValueInput.createByReal(1));feature=component.features.scaleFeatures.add(inp);new_width=body.boundingBox.maxPoint.x-body.boundingBox.minPoint.x;assert abs((new_width-width)-.1)<.005;assert feature.deleteMe();direct_edit=True
  if not exterior:
   assert all(p['id'] in reopened for p in S.PARTS)
   parity=max(abs(v-w) for p in S.PARTS for v,w in zip(reopened[p['id']],p['lo']+p['hi']));assert parity<.05,parity
  saved_doc.close(False)
  write(m/'qa/fusion-source.json',dict(sku=it['sku'],actual_Fusion_import=True,opened=str(source),saved=str(file.relative_to(m)),source_sha256=sha(file),STEP_sha256=sha(step),baseline_history_preserved=history,body_count=len(closed),body_ids=list(closed),reopened_saved_archive=True,width_parameter_edit_changed_geometry=changed,width_parameter_reverted=None,native_detail_bounds_match_plan=not exterior,direct_body_width_edit_revert=direct_edit,geometry_plan_sha256=sha(m/'metadata/geometry-plan.json'),stage='closed_exterior_WIP' if exterior else 'interior_motion_revision',limits='Reconstruction source, not manufacturer CAD; added solids/datum coordinates are editable snapshots and do not all auto-follow inherited parameters; Blender-only bevel/graphics finishing. Fusion groups are closed solids, web motion authored in Blender/GLB.'))
  print('FUSION_SAVED',it['sku'],len(closed),flush=True)
 if prior:prior.activate()
