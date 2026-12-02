"""Reopen actual saved originals, compare every shared bound, edit/revert."""
from pathlib import Path
import json,hashlib,sys
R=Path(__file__).resolve().parents[2];SKU=JOB['sku'] if 'JOB' in globals() else sys.argv[sys.argv.index('--')+1];MODEL=SKU.split('.')[0];M=R/'models/lg/refrigerators'/SKU
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def expected(q):return {**q['retained_original_parts'],**{p['id']:[p['lo'],p['hi']] for p in q['parts']}}
def write(name,q):(M/'qa'/name).write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
def run(context):
 import adsk.core,adsk.fusion
 q=json.loads((M/'metadata/parts-motion.json').read_text('utf8'));p=M/'source/v2'/f'{MODEL}-v2.f3d';digest=sha(p);app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);bodies={b.name:b for c in [d.rootComponent,*[o.component for o in d.rootComponent.allOccurrences]] for b in c.bRepBodies};want=expected(q);assert len(want)==len(bodies),(len(want),len(bodies))
 for id,(lo,hi) in want.items():
  bb=bodies[id].boundingBox;actual=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z,bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]];assert max(abs(x-y) for x,y in zip(actual,lo+hi))<.05,(id,actual,lo+hi)
 par=next(p for p in d.userParameters if 'width' in p.name.lower());old=par.expression;prior=par.value*10;par.expression=str(prior+1)+' mm';assert abs(par.value*10-prior-1)<1e-6;par.expression=old;d.computeAll();issues=[dict(index=i,message=d.timeline.item(i).errorOrWarningMessage) for i in range(d.timeline.count) if d.timeline.item(i).healthState!=adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState];assert not issues,issues;assert sha(p)==digest
 write('fusion-reopen.json',dict(passed=True,stage=q['stage'],shared_parts_checked=len(want),bounds_tolerance_mm=.05,parameter_edit_revert=True,timeline_issues=issues,source_sha256=digest,step_sha256=sha(M/'source/v2'/f'{MODEL}-v2.step'),source_overwritten=False));app.activeViewport.fit()
def blend():
 import bpy
 from mathutils import Vector
 q=json.loads((M/'metadata/parts-motion.json').read_text('utf8'));p=M/'source/v2'/f'{MODEL}-v2.blend';bpy.ops.wm.open_mainfile(filepath=str(p));want=expected(q);assert sum(o.type=='MESH' for o in bpy.data.objects)==len(want)
 for id,(lo,hi) in want.items():
  o=bpy.data.objects[id];vs=[o.matrix_world@Vector(c) for c in o.bound_box];actual=[min(v[i] for v in vs)*1000 for i in range(3)]+[max(v[i] for v in vs)*1000 for i in range(3)];assert max(abs(x-y) for x,y in zip(actual,lo+hi))<.05,(id,actual,lo+hi)
 for id,d in q['hinges'].items():
  for name in d['baseline']:assert bpy.data.objects[name].parent.name==id
  if d['parent']:assert bpy.data.objects[id].parent.name==d['parent']
 for p2 in q['parts']:
  if p2['parent']:assert bpy.data.objects[p2['id']].parent.name==p2['parent']
 for id,d in q['drawers'].items():
  for name in d['baseline']:assert bpy.data.objects[name].parent.name==id
  if d['parent']:assert bpy.data.objects[id].parent.name==d['parent']
 assert len(bpy.data.actions)==q['clip_count'];v=bpy.data.objects[next(iter(q['retained_original_parts']))].data.vertices[0];old=v.co.copy();v.co.x+=.001;assert abs(v.co.x-old.x-.001)<1e-6;v.co=old
 write('blend-reopen.json',dict(passed=True,stage=q['stage'],source_sha256=sha(p),shared_parts_checked=len(want),bounds_tolerance_mm=.05,vertex_edit_revert=True,source_action_count=len(bpy.data.actions),editable_graphics=sum(o.type=='FONT' for o in bpy.data.objects),source_overwritten=False))
if __name__=='__main__':blend()
