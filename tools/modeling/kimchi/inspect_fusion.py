from pathlib import Path
import json
R=Path(__file__).resolve().parents[3]
def run(context):
 import adsk.core,adsk.fusion
 app=adsk.core.Application.get();prior=app.activeDocument;items=json.loads((R/'docs/modeling/kimchi-20261203/selection.json').read_text('utf8'))['models']
 for it in items:
  m=R/'models/lg/kimchi-refrigerators'/it['sku'];p=next((m/'source/baseline').glob('*.f3d'));doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(p)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
  rows=[]
  for c in [root,*[o.component for o in root.allOccurrences]]:
   for b in c.bRepBodies:
    bb=b.boundingBox;rows.append(dict(id=b.name,lo=[v*10 for v in [bb.minPoint.x,bb.minPoint.y,bb.minPoint.z]],hi=[v*10 for v in [bb.maxPoint.x,bb.maxPoint.y,bb.maxPoint.z]]))
  q=dict(sku=it['sku'],source=str(p),actual_Fusion_import=True,history=d.timeline.count,parts=rows,parameters=[dict(name=p.name,expression=p.expression) for p in d.userParameters]);(m/'qa/baseline-cad.json').write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');print(it['model'],len(rows),d.timeline.count)
  doc.close(False)
 if prior:prior.activate()
