"""Refine existing dual outlet. Photo-estimated details are not installation datums."""
from pathlib import Path
import json,shutil
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WU923ACB'
def run(_context):
 app=adsk.core.Application.get();previous=app.activeDocument;src=F/'source';backup=src/'before-v9'
 assert not backup.exists();backup.mkdir()
 for ext in ['f3d','step','blend']:shutil.copy2(src/('WU923ACB.'+ext),backup/('WU923ACB.'+ext))
 shutil.copy2(F/'web/WU923ACB.glb',backup/'WU923ACB.glb')
 doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(src/'WU923ACB.f3d')))
 d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
 names=['WashArm','WashCollar','WashNozzle','HeadNozzle']
 for occurrence in list(root.occurrences):
  if occurrence.component.name in names:assert occurrence.deleteMe()
 def add(name,solid):
  c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=name;b=c.features.baseFeatures.add();b.startEdit();body=c.bRepBodies.add(solid,b);body.name=name;b.finishEdit();body.attributes.add('HouseTwin','evidence','Official photo silhouette estimate; detail dimensions unverified')
 def cyl(x,y,z,r,h):return temp.createCylinderOrCone(P(x/10,y/10,z/10),r/10,P(x/10,y/10,(z+h)/10),r/10)
 width=44;depth=160;span=depth-width;bottom=181;height=24
 solid=temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(0,-span/20,(bottom+height/2)/10),V(1,0,0),V(0,1,0),width/10,span/10,height/10))
 for y in [0,-span]:assert temp.booleanOperation(solid,cyl(0,y,bottom,width/2,height),adsk.fusion.BooleanTypes.UnionBooleanType)
 add('WashArm',solid);add('WashCollar',cyl(0,0,181,23,24));add('WashNozzle',cyl(0,-116,171,6,10));add('HeadNozzle',cyl(0,-140,220,7,10))
 d.computeAll();adsk.doEvents();mapping=[]
 def bounds(b):
  bb=b.boundingBox;return [getattr(bb.minPoint,k)*10 for k in 'xyz']+[getattr(bb.maxPoint,k)*10 for k in 'xyz']
 for c in d.allComponents:
  for b in c.bRepBodies:mapping.append((b.name,bounds(b)))
 ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(src/'WU923ACB.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(src/'WU923ACB.step')));doc.close(False)
 checks=[]
 for ext in ['f3d','step']:
  opt=app.importManager.createFusionArchiveImportOptions(str(src/('WU923ACB.'+ext))) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(src/('WU923ACB.'+ext)))
  check=app.importManager.importToNewDocument(opt);d=adsk.fusion.Design.cast(app.activeProduct);d.computeAll();adsk.doEvents();bs=[b for c in d.allComponents for b in c.bRepBodies];assert len(bs)==len(mapping)
  for b in bs:
   matches=[name for name,bb in mapping if max(abs(a-z) for a,z in zip(bb,bounds(b)))<.01];assert len(matches)==1;b.name=matches[0]
   if ext=='step' and b.name in names:
    obj=d.exportManager.createOBJExportOptions(b,str(src/('v9-'+b.name+'.obj')));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;obj.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert d.exportManager.execute(obj)
  checks.append(dict(format=ext,bodies=len(bs),bounds_by_part={b.name:bounds(b) for b in bs}));check.close(False)
 (F/'qa/native-reopen-v9.json').write_text(json.dumps(checks,indent=2),'utf8')
 (src/'revision-v9.json').write_text(json.dumps(dict(sku='WU923ACB',changed_parts=names,source='https://static.lge.co.kr/kr/images/water-purifiers/md10017839/gallery/medium02.jpg',dimensions_status='photo-estimated, NOT installation evidence',step_reimported=True),indent=2),'utf8')
 if previous:previous.activate()
 print('WU923ACB native refinement and STEP reimport complete')
