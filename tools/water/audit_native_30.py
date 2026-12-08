from pathlib import Path
import json,hashlib
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def run(_context):
 app=adsk.core.Application.get();previous=app.activeDocument;records=[]
 out=R/'docs/water/completion-30/native-audit.json'
 for p in sorted(M.glob('*/metadata/contract.json')):
  sku=p.parents[1].name;checks=[]
  for ext in ['f3d','step']:
   file=M/sku/'source'/(sku+'.'+ext);digest=hashlib.sha256(file.read_bytes()).hexdigest()
   opt=app.importManager.createFusionArchiveImportOptions(str(file)) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(file))
   doc=app.importManager.importToNewDocument(opt);design=adsk.fusion.Design.cast(app.activeProduct);assert design,sku
   parts=[]
   for c in design.allComponents:
    for b in c.bRepBodies:
     bb=b.boundingBox;parts.append(dict(component=c.name,body=b.name,solid=b.isSolid,size_xyz_mm=[10*(getattr(bb.maxPoint,k)-getattr(bb.minPoint,k)) for k in 'xyz']))
   assert parts and all(b['solid'] for b in parts),sku
   checks.append(dict(format=ext,sha256=digest,bodies=parts));doc.close(False)
   assert hashlib.sha256(file.read_bytes()).hexdigest()==digest
  records.append(dict(sku=sku,checks=checks,appearance_verified=False,source_unchanged=True))
  out.write_text(json.dumps(dict(products=records,count=len(records),complete=len(records)==30),ensure_ascii=False,indent=2),'utf8')
  print('REOPEN',sku,flush=True)
 if previous:previous.activate()
