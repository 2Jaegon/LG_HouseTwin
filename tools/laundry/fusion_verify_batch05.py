from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;rows=[]
 for group,depth,count in [('LW-F24-Traditional-830-r6',830,63),('LW-F21-Traditional-770-r6',770,63),('LW-F19-WhiteDoor-770-r6',770,60)]:
  g=ROOT/'models/lg/laundry/groups'/group;checks=[];report=json.loads((g/'qa/fusion.json').read_text(encoding='utf-8'));expected=set(report['retained_parts'])|{p['name'] for p in report['new_parts']}
  for ext in ['f3d','step']:
   f=g/'source'/(group+'.'+ext);im=app.importManager;options=im.createFusionArchiveImportOptions(str(f)) if ext=='f3d' else im.createSTEPImportOptions(str(f));assert im.importToNewDocument(options);doc=app.activeDocument;design=adsk.fusion.Design.cast(app.activeProduct);bs=list(design.rootComponent.bRepBodies);assert len(bs)==count
   if ext=='f3d':assert {b.name for b in bs}==expected
   lo=[min(getattr(b.preciseBoundingBox.minPoint,a)*10 for b in bs) for a in ['x','y','z']];hi=[max(getattr(b.preciseBoundingBox.maxPoint,a)*10 for b in bs) for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)];error=max(abs(a-b) for a,b in zip(size,[700,depth,990]));assert error<1
   checks.append({'file':f.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'bodies':len(bs),'size_mm':size,'nominal_file_error_mm':error,'reopened':True,'named_parts_matched':{b.name for b in bs}==expected});doc.name="HouseTwin_batch05_verified_"+group+"_"+ext
  record={'group':group,'passed':True,'checks':checks,'criterion_mm':1,'criterion_scope':'Internal CAD/export file check, not manufacturer tolerance','physical_installation_approved':False};(g/'qa/native-reopen.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+chr(10),encoding='utf-8');rows.append(record)
 if previous:previous.activate()
 q=ROOT/'docs/laundry/expansion-60/batch-05';(q/'native-reopen.json').write_text(json.dumps({'passed':True,'groups':rows},ensure_ascii=False,indent=2)+chr(10),encoding='utf-8');print('TRADITIONAL_F3D_STEP_REOPENED',[(r['group'],r['checks'][0]['bodies']) for r in rows])
