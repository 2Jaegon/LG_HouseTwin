"""Reuse WD522M exterior family; per-SKU rules remain untouched."""
from pathlib import Path
import json,shutil
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def run(_context):
 app=adsk.core.Application.get();previous=app.activeDocument
 for sku in ['WD522MH','WD522MN']:
  S=M/sku/'source';backup=S/'before-fridge-baseline';assert not backup.exists();backup.mkdir()
  for ext in ['f3d','step','blend']:shutil.copy2(S/(sku+'.'+ext),backup/(sku+'.'+ext))
  shutil.copy2(M/sku/'web'/(sku+'.glb'),backup/(sku+'.glb'))
  source=M/'WD522MC/source/WD522MC.f3d';doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(source)));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
  attr=root.attributes.itemByName('HouseTwin','sku')
  if attr:attr.deleteMe()
  root.attributes.add('HouseTwin','sku',sku);root.attributes.add('HouseTwin','geometry_source','WD522MC exterior family; SKU installation rules not inherited')
  count=sum(c.bRepBodies.count for c in d.allComponents);ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(S/(sku+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(S/(sku+'.step'))));doc.close(False)
  checks=[]
  for ext in ['f3d','step']:
   opt=app.importManager.createFusionArchiveImportOptions(str(S/(sku+'.'+ext))) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(S/(sku+'.'+ext)))
   check=app.importManager.importToNewDocument(opt);d=adsk.fusion.Design.cast(app.activeProduct);n=sum(c.bRepBodies.count for c in d.allComponents);assert n==count;bb=d.rootComponent.boundingBox;checks.append(dict(format=ext,bodies=n,size_xyz_mm=[(getattr(bb.maxPoint,k)-getattr(bb.minPoint,k))*10 for k in 'xyz']));check.close(False)
  (M/sku/'qa/native-fridge-baseline.json').write_text(json.dumps(dict(sku=sku,geometry_source='WD522MC',roundtrip=checks,source_urls=['https://www.lge.co.kr/story/newsroom/236237','https://www.lge.co.kr/product/water-purifiers/'+sku.lower()],scope='WD522M external appearance family; rear fittings and physical movement path unverified',installation_rules_inherited=False),indent=2),'utf8')
 if previous:previous.activate()
 print('WD522MH and WD522MN family originals exported and reopened')
