"""Reimport only owned exported documents; close these temporary QA imports afterwards."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
    app=adsk.core.Application.get();previous=app.activeDocument;g=ROOT/'models/lg/laundry/groups/LD-RD25-Steam-824-r6';checks=[]
    for ext in ['f3d','step']:
        f=g/'source'/('LD-RD25-Steam-824-r6.'+ext);im=app.importManager
        option=im.createFusionArchiveImportOptions(str(f)) if ext=='f3d' else im.createSTEPImportOptions(str(f));assert im.importToNewDocument(option)
        doc=app.activeDocument;d=adsk.fusion.Design.cast(app.activeProduct);bs=list(d.rootComponent.bRepBodies);assert len(bs)==62
        lo=[min(getattr(b.preciseBoundingBox.minPoint,a)*10 for b in bs) for a in ['x','y','z']];hi=[max(getattr(b.preciseBoundingBox.maxPoint,a)*10 for b in bs) for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)]
        assert max(abs(a-b) for a,b in zip(size,[700,824,990]))<1
        checks.append({'file':f.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'bodies':len(bs),'size_mm':size,'reopened':True});doc.close(False)
    if previous:previous.activate()
    report={'passed':True,'checks':checks,'criterion_mm':1,'criterion_scope':'internal CAD/export check; not LG manufacturing tolerance','appearance_approved':False,'physical_installation_approved':False}
    (g/'qa/native-reopen.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps(report))
