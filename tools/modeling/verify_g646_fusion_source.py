"""Reopen the actual r4 archive and verify editable source/profile parity.
Parameter edit/revert occurs in a new QA document, never saved over the archive.
"""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib,hashlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/G646GBB341.AKOR';p=m/'source/v2/G646GBB341-v2.f3d'
 digest=hashlib.sha256(p.read_bytes()).hexdigest()
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)))
 d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 sys.path.insert(0,str(r/'tools/modeling'));import g646_detail_specs,g646_parts
 importlib.reload(g646_detail_specs);parts=importlib.reload(g646_parts).PARTS
 bodies={b.name:b for o in root.allOccurrences for b in o.component.bRepBodies}
 assert len(bodies)==368,('CAD body count',len(bodies))
 for part in parts:
  b=bodies[part['id']];bb=b.boundingBox
  actual=[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10,bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10]
  assert max(abs(a-b) for a,b in zip(actual,part['lo']+part['hi']))<.05,part['id']
 parameter=d.userParameters.itemByName('seed_b36_product_width');assert parameter,'Missing existing baseline width parameter'
 original=parameter.expression;parameter.expression='915 mm';changed=parameter.value*10;assert abs(changed-915)<1e-6
 parameter.expression=original;assert abs(parameter.value*10-914)<1e-6
 lo=[min(getattr(b.boundingBox.minPoint,axis) for b in bodies.values())*10 for axis in ['x','y','z']]
 hi=[max(getattr(b.boundingBox.maxPoint,axis) for b in bodies.values())*10 for axis in ['x','y','z']]
 dimensions=[b-a for a,b in zip(lo,hi)]
 assert max(abs(a-b) for a,b in zip(dimensions,[914,709,1860]))<.01,dimensions
 issues=[]
 for i in range(d.timeline.count):
  feature=d.timeline.item(i)
  if feature.healthState!=adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:issues.append({'name':feature.name,'message':feature.errorOrWarningMessage})
 assert not issues,json.dumps(issues)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
 result={'reopened_archive':True,'source_sha256':digest,'seed_width_edit_mm':changed,'reverted_expression':original,'source_file_overwritten_by_QA':False,'body_count':len(bodies),'shared_parts_checked':len(parts),'shared_envelope_tolerance_mm':.05,'cad_bounds_mm':[lo,hi],'cad_dimensions_xyz_mm':dimensions,'timeline_issues':issues,'interior_solids_parametric_linkage':'Original exterior history, 68 interior profile extrusions, 16 bin-profile move features and editable direct solids. Interior does not automatically resize with seed_width; rebuild shared specification for size variants.','detail_differences':['Three Blender lettering meshes are not CAD solids','Small Blender edge bevels are a visual finishing approximation']}
 (m/'qa/fusion-reopen.json').write_text(json.dumps(result,indent=2)+'\n','utf-8')
 state={'status':'345 shared profiles/solids saved and reopened successfully','cad_profile_parity_verified':True,'source_sha256':digest,'step_sha256':hashlib.sha256((m/'source/v2/G646GBB341-v2.step').read_bytes()).hexdigest(),'reopened_parameter_edit_revert':True,'prior_timeout_draft_preserved_local_only':'tmp/cad-sync-timeout-20261130','limits':result['detail_differences']}
 (m/'qa/cad-sync-status.json').write_text(json.dumps(state,indent=2)+'\n','utf-8');print(json.dumps(result))
