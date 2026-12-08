"""Exact-SKU visual correction of existing WS513SH, preserving other documents."""
from pathlib import Path
import json,shutil
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WS513SH';S=F/'source'
def run(_context):
 app=adsk.core.Application.get();previous=app.activeDocument
 backup=S/'before-fridge-baseline';assert not backup.exists();backup.mkdir()
 for ext in ['f3d','step','blend']:shutil.copy2(S/('WS513SH.'+ext),backup/('WS513SH.'+ext))
 shutil.copy2(F/'web/WS513SH.glb',backup/'WS513SH.glb')
 doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(S/'WS513SH.f3d')));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 old=[o for o in root.occurrences if o.component.name.startswith('Lever')];assert len(old)==2
 for o in old:assert o.deleteMe()
 temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
 parts=[]
 for i,x in enumerate([-79.2,79.2]):parts.append(dict(name='DispenseLever'+str(i),center=[x,-203,945],size=[56,12,86]))
 for i in range(32):parts.append(dict(name='TraySlot'+str(i),center=[-155+i*10,-160,760],size=[3,95,1]))
 for part in parts:
  c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=part['name'];feature=c.features.baseFeatures.add();feature.startEdit();x,y,z=part['center'];w,dep,h=part['size']
  body=c.bRepBodies.add(temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(x/10,y/10,z/10),V(1,0,0),V(0,1,0),w/10,dep/10,h/10)),feature);body.name=part['name'];feature.finishEdit();body.attributes.add('HouseTwin','evidence','Exact SKU official illustration; small detail dimensions are photo estimates, not installation limits')
 d.computeAll();mapping=[]
 def bounds(b):
  box=b.boundingBox;return [getattr(box.minPoint,k)*10 for k in 'xyz']+[getattr(box.maxPoint,k)*10 for k in 'xyz']
 for c in d.allComponents:
  for b in c.bRepBodies:mapping.append((b.name,bounds(b)))
 ex=d.exportManager
 assert ex.execute(ex.createFusionArchiveExportOptions(str(S/'WS513SH.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(S/'WS513SH.step')));doc.close(False)
 checks=[]
 for ext in ['f3d','step']:
  opt=app.importManager.createFusionArchiveImportOptions(str(S/('WS513SH.'+ext))) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(S/('WS513SH.'+ext)))
  check=app.importManager.importToNewDocument(opt);d=adsk.fusion.Design.cast(app.activeProduct);bs=[b for c in d.allComponents for b in c.bRepBodies];assert len(bs)==len(mapping)
  for b in bs:
   matches=[n for n,bb in mapping if max(abs(a-z) for a,z in zip(bb,bounds(b)))<.01];assert len(matches)==1;b.name=matches[0]
   if ext=='step' and b.name in [p['name'] for p in parts]:
    opt=d.exportManager.createOBJExportOptions(b,str(S/('refine-'+b.name+'.obj')));opt.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;opt.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert d.exportManager.execute(opt)
  checks.append(dict(format=ext,body_count=len(bs),parts={b.name:bounds(b) for b in bs}));check.close(False)
 (F/'qa/native-fridge-baseline.json').write_text(json.dumps(dict(sku='WS513SH',source_url='https://static.lge.co.kr/kr/images/spec/ws513sh.akor_2p_m.jpg',official_whd_mm=[360,1257,462],estimated_parts=parts,roundtrip=checks,other_documents_modified=False),indent=2),'utf8')
 if previous:previous.activate()
 print('WS513SH F3D/STEP changed and reopened; STEP-derived parts exported')
