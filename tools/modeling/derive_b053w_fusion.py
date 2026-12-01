from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/B053W14.AKOR';s=r/'models/lg/refrigerators/B053S14.AKOR'
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 lineage=json.loads((m/'metadata/lineage.json').read_text('utf8'));assert lineage['variant_derivation_authorized_by_evidence'];p=s/'source/v2/B053S14-v2.f3d';digest=sha(p);assert digest==next(x['sha256'] for x in lineage['geometry_parent_assets'] if x['path'].endswith('.f3d'))
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;root.attributes.add('LG_HouseTwin','sku','B053W14.AKOR');root.attributes.add('LG_HouseTwin','geometry_parent','B053S14.AKOR@ac52ed9; exact W photos/spec/manual and common original hashes verified')
 bodies=[b for occ in root.allOccurrences for b in occ.component.bRepBodies];assert len(bodies)==99
 template=app.materialLibraries.item(0).appearances.itemByName('페인트 - 에나멜 광택(흰색)');assert template;appearance=d.appearances.addByCopy(template,'B053W14 Super White photo estimate');appearance.color=adsk.core.Color.create(233,235,238,255);appearance.roughness=.25
 ids={'DoorPanel','BodyCase','UpperPocketTrim','LowerDoorTrim','RightUpperHinge','rear_cover_proxy','pocket_front_lip','pocket_end_141','pocket_end_203'};assigned=[]
 for b in bodies:
  if b.name in ids:b.appearance=appearance;b.attributes.add('LG_HouseTwin','material_variant','B053W14 Super White; precise PBR in BLEND');assigned.append(b.name)
 assert set(assigned)==ids
 ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/B053W14-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/B053W14-v2.step')));assert sha(p)==digest
 q=dict(saved=True,geometry_parent_sha256=digest,source_sha256=sha(m/'source/v2/B053W14-v2.f3d'),step_sha256=sha(m/'source/v2/B053W14-v2.step'),geometry_changed=False,total_bodies=99,history_items=d.timeline.count,white_appearance_body_ids=sorted(assigned),scope='Verified common-shape white variant; retained original parametric history')
 (m/'qa/variant-cad-revision.json').write_text(json.dumps(q,indent=2)+'\n','utf8');print(json.dumps(q))
