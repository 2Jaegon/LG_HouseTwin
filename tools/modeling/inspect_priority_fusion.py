"""Inspect the exact preserved CAD archive; no source overwrites."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[2]
def run(context):
 import adsk.core,adsk.fusion
 sku=JOB['sku'];m=R/'models/lg/refrigerators'/sku
 p=next((m/'source/baseline').glob('*.f3d'));digest=hashlib.sha256(p.read_bytes()).hexdigest()
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)))
 d=adsk.fusion.Design.cast(app.activeProduct);rows=[]
 for c in [d.rootComponent,*[o.component for o in d.rootComponent.allOccurrences]]:
  for b in c.bRepBodies:
   bb=b.boundingBox;rows.append(dict(name=b.name,component=c.name,lo=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z]],hi=[v*10 for v in [bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]]))
 q=dict(source_sha256=digest,bodies=rows,history=d.timeline.count,parameters={p.name:dict(expression=p.expression,value=p.value) for p in d.userParameters},source_overwritten=False)
 (m/'qa/baseline-cad.json').write_text(json.dumps(q,indent=2)+'\n','utf8')
 assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
