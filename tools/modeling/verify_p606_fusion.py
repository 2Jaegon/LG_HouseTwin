from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/P606GBB092.CKOR';spec=json.loads((m/'metadata/parts-motion.json').read_text('utf8'));p=m/'source/v2/P606GBB092-v2.f3d';digest=hashlib.sha256(p.read_bytes()).hexdigest();app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;comps={o.component.name:o.component for o in root.allOccurrences};bodies=[b for o in root.allOccurrences for b in o.component.bRepBodies];byname={b.name:b for b in bodies};assert len(bodies)==15+len(spec['parts']),len(bodies)
 def bounds(b):
  bb=b.boundingBox;return [v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z,bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]]
 for part in spec['parts']:assert max(abs(a-b) for a,b in zip(bounds(byname[part['id']]),part['lo']+part['hi']))<.05,part['id']
 for name,(lo,hi,mat) in spec['retained_catalogue_parts'].items():assert max(abs(a-b) for a,b in zip(bounds(comps[name].bRepBodies.item(0)),lo+hi))<.05,name
 par=d.userParameters.itemByName('product_width');old=par.expression;par.expression='915 mm';assert abs(par.value*10-915)<1e-6;par.expression=old;assert abs(par.value*10-914)<1e-6
 issues=[d.timeline.item(i).errorOrWarningMessage for i in range(d.timeline.count) if d.timeline.item(i).healthState!=adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState];assert not issues,issues;assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
 q={'passed':True,'stage':spec['stage'],'source_sha256':digest,'step_sha256':hashlib.sha256((m/'source/v2/P606GBB092-v2.step').read_bytes()).hexdigest(),'body_count':len(bodies),'shared_parts_checked':len(spec['parts']),'retained_catalogue_parts_checked':15,'bounds_tolerance_mm':.05,'parameter_edit_revert':True,'timeline_issues':issues,'source_overwritten_by_QA':False};(m/'qa/fusion-reopen.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
