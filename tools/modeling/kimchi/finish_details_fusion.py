"""Incrementally resize only affected accessories in six existing native archives."""
from pathlib import Path
import sys,json
R=Path(__file__).resolve().parents[3]
def run(context):
 import adsk.core,adsk.fusion,importlib.util
 spec=importlib.util.spec_from_file_location('kimchi_details_v2_native',str(Path(__file__).parent/'details_spec.py'));mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);read,write,sha,D=mod.read,mod.write,mod.sha,mod.D
 app=adsk.core.Application.get();prior=app.activeDocument
 def bodies(d):return {b.name:b for c in [d.rootComponent,*[o.component for o in d.rootComponent.allOccurrences]] for b in c.bRepBodies}
 def bounds(b):
  bb=b.boundingBox;return [v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z,bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]]
 for c in read(D/'selection.json')['models']:
  m=R/'models/lg/kimchi-refrigerators'/c['sku'];meta=read(m/'metadata/details-v2.json')
  if not meta['small_count']:continue
  if globals().get('ONLY') and globals()['ONLY']!=c['sku']:continue
  file=m/'source/v2'/(c['model']+'-v2.f3d');file.parent.mkdir(parents=True,exist_ok=True);priorfile=m/'source/v1'/(c['model']+'-v1.f3d');p=read(m/'metadata/geometry-plan.json');changed=set(meta['changed_geometry_ids']);write(R/'tmp/kimchi-20261203/native-details-active.json',dict(sku=c['sku'],stage='existing F3D incremental edit'))
  doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(priorfile)));d=adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'));before=d.timeline.count;bs=bodies(d);new=[]
  for q in p['parts']:
   if q['id'] not in changed:continue
   if q['id'] not in bs:new.append(q);continue
   b=bs[q['id']];comp=b.parentComponent;old=bounds(b);a,z=q['lo'],q['hi'];ratios=[(z[i]-a[i])/(old[i+3]-old[i]) for i in range(3)];coll=adsk.core.ObjectCollection.create();coll.add(b)
   if max(abs(v-1) for v in ratios)>1e-7:
    inp=comp.features.scaleFeatures.createInput(coll,comp.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);comp.features.scaleFeatures.add(inp).name='Small_container_v2_shape_'+q['id']
   now=bounds(b);offset=[(a[i]-now[i])/10 for i in range(3)]
   if max(abs(v) for v in offset)>1e-8:
    tr=adsk.core.Matrix3D.create();tr.translation=adsk.core.Vector3D.create(*offset);inp=comp.features.moveFeatures.createInput2(coll);inp.defineAsFreeMove(tr);comp.features.moveFeatures.add(inp).name='Small_container_v2_position_'+q['id']
  comp=d.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;comp.name='Small_container_v2_molded_details';bf=comp.features.baseFeatures.add();bf.name='Editable_small_container_rims_and_grip_loops';assert bf.startEdit();tm=adsk.fusion.TemporaryBRepManager.get()
  for q in new:
   a,b=q['lo'],q['hi'];ob=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(v+w)/20 for v,w in zip(a,b)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(w-v)/10 for v,w in zip(a,b)]);body=comp.bRepBodies.add(tm.createBox(ob),bf);body.name=q['id']
  assert bf.finishEdit();actual={k:bounds(b) for k,b in bodies(d).items()};parity=max(abs(v-w) for q in p['parts'] for v,w in zip(actual[q['id']],q['lo']+q['hi']));assert parity<.05,(c['sku'],parity)
  ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(file)));step=file.with_suffix('.step');assert ex.execute(ex.createSTEPExportOptions(str(step)));doc.close(False)
  write(R/'tmp/kimchi-20261203/native-details-active.json',dict(sku=c['sku'],stage='saved F3D reopen and editable vertex bounds verification'))
  saved=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(file)));sd=adsk.fusion.Design.cast(saved.products.itemByProductType('DesignProductType'));bs=bodies(sd);again={k:bounds(b) for k,b in bs.items()};assert set(again)==set(actual);err=max(abs(v-w) for name in again for v,w in zip(again[name],actual[name]));assert err<.05
  test=next(b for k,b in bs.items() if k.endswith('_front_inset'));comp=test.parentComponent;coll=adsk.core.ObjectCollection.create();coll.add(test);w=test.boundingBox.maxPoint.x-test.boundingBox.minPoint.x;inp=comp.features.scaleFeatures.createInput(coll,comp.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(adsk.core.ValueInput.createByReal(1+.1/w),adsk.core.ValueInput.createByReal(1),adsk.core.ValueInput.createByReal(1));feat=comp.features.scaleFeatures.add(inp);assert abs((test.boundingBox.maxPoint.x-test.boundingBox.minPoint.x-w)-.1)<.005;assert feat.deleteMe();saved.close(False)
  proof=read(m/'qa/fusion-source.json');proof.update(opened=str(priorfile),saved=file.relative_to(m).as_posix(),source_sha256=sha(file),STEP_sha256=sha(step),geometry_plan_sha256=sha(m/'metadata/geometry-plan.json'),detail_revision='v2',existing_history_before_detail_revision=before,reopened_saved_archive=True,direct_body_width_edit_revert=True,native_detail_bounds_match_plan=True,native_detail_bounds_max_error_mm=parity,body_count=len(actual),body_ids=list(actual),small_count=meta['small_count'],printing='Blender surface materials only; no manufactured print paths in CAD');write(m/'qa/fusion-source.json',proof);print('DETAILS_FUSION_SAVED',c['sku'],len(actual),parity,flush=True)
 if prior:prior.activate()
