from pathlib import Path
import adsk.core,adsk.fusion,hashlib,json,sys,importlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/M876GBB582.AKOR';sys.path.insert(0,str(r/'tools/modeling'));import m876_parts;parts=importlib.reload(m876_parts).PARTS
 p=m/'source/v2/M876GBB582-v2.f3d';digest=hashlib.sha256(p.read_bytes()).hexdigest();app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 bodies={b.name:b for o in root.allOccurrences for b in o.component.bRepBodies};assert len(bodies)==20+len(parts),len(bodies)
 for part in parts:
  bb=bodies[part['id']].boundingBox;actual=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z,bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]];assert max(abs(a-b) for a,b in zip(actual,part['lo']+part['hi']))<.05,part['id']
 param=d.userParameters.itemByName('product_width');old=param.expression;param.expression='915 mm';assert abs(param.value*10-915)<1e-6;param.expression=old;assert abs(param.value*10-914)<1e-6
 issues=[d.timeline.item(i).errorOrWarningMessage for i in range(d.timeline.count) if d.timeline.item(i).healthState!=adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState];assert not issues,issues
 assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
 q={'passed':True,'archive_reopened':True,'source_sha256':digest,'step_sha256':hashlib.sha256((m/'source/v2/M876GBB582-v2.step').read_bytes()).hexdigest(),'body_count':len(bodies),'shared_parts_checked':len(parts),'bounds_tolerance_mm':.05,'parameter_edit_revert':True,'source_overwritten_by_QA':False,'timeline_issues':issues,'status':'Closed geometry/source verified; material/animation and visual approval are separate'}
 (m/'qa/fusion-reopen.json').write_text(json.dumps(q,indent=2)+'\n','utf-8');print(json.dumps(q))
