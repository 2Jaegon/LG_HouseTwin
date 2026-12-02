"""Read only each selected original; close only documents imported by this script."""
from pathlib import Path
import json,hashlib,time
R=Path(__file__).resolve().parents[2]
def run(context):
 import adsk.core,adsk.fusion
 app=adsk.core.Application.get();queue=json.loads((R/'docs/modeling/priority-20261202.json').read_text('utf8'))['items'];rows=[]
 for x in queue:
  sku=x['sku'];m=R/'models/lg/refrigerators'/sku
  if (m/'qa/baseline-cad.json').exists():continue
  ps=list((m/'source/baseline').glob('*.f3d'))
  if not ps:continue
  p=ps[0];digest=hashlib.sha256(p.read_bytes()).hexdigest();doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)))
  d=adsk.fusion.Design.cast(app.activeProduct);bodies=[]
  for c in [d.rootComponent,*[o.component for o in d.rootComponent.allOccurrences]]:
   for b in c.bRepBodies:
    bb=b.boundingBox;bodies.append(dict(name=b.name,component=c.name,lo=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z]],hi=[v*10 for v in [bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]]))
  q=dict(source_sha256=digest,bodies=bodies,history=d.timeline.count,parameters={p.name:dict(expression=p.expression,value=p.value) for p in d.userParameters},source_overwritten=False)
  (m/'qa/baseline-cad.json').write_text(json.dumps(q,indent=2)+'\n','utf8');assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
  rows.append(dict(sku=sku,bodies=len(bodies),history=d.timeline.count));(R/'tmp/priority-20261202/selected-cad-inspection-state.json').write_text(json.dumps(rows,indent=2),'utf8');app.activeDocument.close(False)
