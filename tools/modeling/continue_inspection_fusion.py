"""Native Fusion main-thread continuation; retain geometry, add named front planes."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[2]
def read(p):return json.loads(p.read_text('utf8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(context):
 import adsk.core,adsk.fusion
 app=adsk.core.Application.get();completed=[]
 for item in read(R/'docs/modeling/inspection-models.json')['models']:
  if JOB.get('skus') and item['sku'] not in JOB['skus']:continue
  m=R/'models/lg/refrigerators'/item['sku'];c=read(m/'metadata/inspection-contract.json');before=read(m/'qa/inspection-v1/before.json');src=m/next(x['path'] for x in before['source_files'] if x['path'].endswith('.f3d'));digest=sha(src);doc=None
  def bounds(d):
   return sorted((b.name,tuple(round(v*10,6) for v in [b.boundingBox.minPoint.x,b.boundingBox.minPoint.y,b.boundingBox.minPoint.z,b.boundingBox.maxPoint.x,b.boundingBox.maxPoint.y,b.boundingBox.maxPoint.z])) for comp in [d.rootComponent,*[o.component for o in d.rootComponent.allOccurrences]] for b in comp.bRepBodies)
  try:
   app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(src)));doc=app.activeDocument;d=adsk.fusion.Design.cast(app.activeProduct);old=bounds(d);oldhist=d.timeline.count
   root=d.rootComponent;normal=root.xZConstructionPlane.geometry.normal.y;count=0
   for id,z in c['datums'].items():
    if isinstance(z,(int,float)):
     p=root.constructionPlanes.createInput();p.setByOffset(root.xZConstructionPlane,adsk.core.ValueInput.createByReal(-z*100/normal));plane=root.constructionPlanes.add(p);plane.name='inspection_'+id;plane.isLightBulbOn=False;assert abs(plane.geometry.origin.y+z*100)<1e-5;count+=1
   root.attributes.add('HouseTwinInspection','revision','inspection-v1');root.attributes.add('HouseTwinInspection','canonical_sku',item['sku']);root.attributes.add('HouseTwinInspection','contract','metadata/inspection-contract.json');root.attributes.add('HouseTwinInspection','datum_status','Reconstruction reference planes; not physical measured installation datums')
   par=next((p for p in d.userParameters if 'width' in p.name.lower()),None);edited=False
   if par:
    expression=par.expression;value=par.value;par.expression=str(value*10+1)+' mm';assert abs(par.value-value-.1)<1e-6;par.expression=expression;d.computeAll();edited=True
   assert bounds(d)==old
   archive=m/c['editable_sources']['CAD'];step=m/c['editable_sources']['STEP'];archive.parent.mkdir(parents=True,exist_ok=True);em=d.exportManager;em.execute(em.createFusionArchiveExportOptions(str(archive)));em.execute(em.createSTEPExportOptions(str(step)));doc.close(False);doc=None
   app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(archive)));doc=app.activeDocument;d=adsk.fusion.Design.cast(app.activeProduct);assert bounds(d)==old and d.rootComponent.attributes.itemByName('HouseTwinInspection','revision').value=='inspection-v1'
   assert sha(src)==digest
   q=dict(sku=item['sku'],passed=True,actually_opened_saved_reopened=True,source_v2_sha256=digest,source_v3_sha256=sha(archive),step_v3_sha256=sha(step),original_body_count=len(old),all_original_body_names_and_bounds_preserved=True,original_history_count=oldhist,datum_planes_added=count,parameter_edit_revert=edited,parameter_edit_status='passed' if edited else 'unverified; width parameter not found',source_v2_unchanged=True)
   (m/'qa/inspection-v1/fusion-source.json').write_text(json.dumps(q,indent=2)+'\n','utf8');completed.append(item['sku']);(R/'tmp/cad-jobs/inspection-completed.json').write_text(json.dumps(completed,indent=2),'utf8')
  finally:
   if doc:doc.close(False)
