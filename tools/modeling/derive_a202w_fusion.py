"""Reopen verified refined common CAD into a new document, retain full history."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];s=r/'models/lg/refrigerators/A202S.AKOR';m=r/'models/lg/refrigerators/A202W.AKOR'
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 lineage=json.loads((m/'metadata/lineage.json').read_text('utf8'));assert lineage['variant_derivation_authorized_by_evidence'];p=s/'source/v2/A202S-v2.f3d';digest=sha(p);assert digest==next(x['sha256'] for x in lineage['geometry_parent_assets'] if x['path'].endswith('.f3d'))
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 root.attributes.add('LG_HouseTwin','sku','A202W.AKOR');root.attributes.add('LG_HouseTwin','geometry_parent','A202S.AKOR@f5011d6; shared b77 originals and exact photos/spec/manual verified')
 bodies=[b for occ in root.allOccurrences for b in occ.component.bRepBodies];assert len(bodies)==275
 # Keep exact parametric features; create explicit nonmetallic CAD appearance.
 template=app.materialLibraries.item(0).appearances.itemByName('페인트 - 에나멜 광택(흰색)');assert template
 appearance=d.appearances.addByCopy(template,'A202W Super White photo estimate')
 appearance.color=adsk.core.Color.create(233,235,238,255);appearance.roughness=.25
 ids={'DoorPanel','BodyCase','TopCap','UpperPocketTrim','LowerDoorTrim','RearCarry_-1','RearCarry_1','pocket_floor_lip','door_left_edge_highlight','pocket_end_return_-278','pocket_end_return_275'}
 assigned=[]
 for b in bodies:
  if b.name in ids:b.appearance=appearance;b.attributes.add('LG_HouseTwin','material_variant','A202W Super White; precise PBR in BLEND');assigned.append(b.name)
 assert set(assigned)==ids
 ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/A202W-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/A202W-v2.step')))
 assert sha(p)==digest
 report=dict(saved=True,geometry_parent_sha256=digest,source_sha256=sha(m/'source/v2/A202W-v2.f3d'),step_sha256=sha(m/'source/v2/A202W-v2.step'),geometry_changed=False,total_bodies=275,history_items=d.timeline.count,white_appearance_body_ids=sorted(assigned),scope='Explicit common-shape variant with retained editable history; animated rig/PBR/text in BLEND')
 (m/'qa/variant-cad-revision.json').write_text(json.dumps(report,indent=2)+'\n','utf8');print(json.dumps(report))
