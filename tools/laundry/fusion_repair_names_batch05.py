"""Restore final BaseFeature result names; no document is closed or discarded."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument
 for g in ['LW-F24-Traditional-830-r6','LW-F21-Traditional-770-r6','LW-F19-WhiteDoor-770-r6']:
  folder=ROOT/'models/lg/laundry/groups'/g;dest=folder/'source';p=folder/'qa/fusion.json';report=json.loads(p.read_text(encoding='utf-8'));names=['CabinetSide_-1','CabinetSide_1','CabinetTop','CabinetBack','CabinetBottom','RearMotorCover'];info={r['name']:r for r in report['new_parts']};expected=[n for n in report['retained_parts'] if n not in names]+[n for n in info if n not in names]+names
  im=app.importManager;assert im.importToNewDocument(im.createFusionArchiveImportOptions(str(dest/(g+'.f3d'))));doc=app.activeDocument;doc.name='HouseTwin_batch05_named_result_'+g;d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;assert len(expected)==root.bRepBodies.count and len(set(expected))==len(expected)
  if {b.name for b in root.bRepBodies}==set(expected):
   print('NATIVE_RESULT_NAMES_ALREADY_VALID',g);continue
  for i,name in enumerate(expected):
   body=root.bRepBodies.item(i);body.name=name
   if name in info:
    for key in ['material','parent']:body.attributes.add('HouseTwin',key,info[name][key])
  assert {b.name for b in root.bRepBodies}==set(expected)
  for i,row in enumerate(report['parts_bounds_mm']):row['name']=expected[i]
  ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(dest/(g+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(dest/(g+'.step'))));o=ex.createOBJExportOptions(root,str(dest/(g+'-mm.obj')));o.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;o.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(o)
  report['native_part_names_verified']=True;report['files']={f.name:{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in dest.iterdir() if f.suffix in ['.f3d','.step','.obj']};p.write_text(json.dumps(report,indent=2),encoding='utf-8');print('NATIVE_RESULT_NAMES_RESTORED',g,len(expected))
 previous.activate()
