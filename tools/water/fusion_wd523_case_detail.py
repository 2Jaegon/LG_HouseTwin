import adsk.core,adsk.fusion,json,shutil,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD523VCT';S=F/'source'
def run(_context):
 app=adsk.core.Application.get();previous=app.activeDocument;backup=S/'before-case-detail';backup.mkdir(exist_ok=False)
 for ext in ['f3d','step','blend']:shutil.copy2(S/('WD523VCT.'+ext),backup/('WD523VCT.'+ext))
 shutil.copy2(F/'web/WD523VCT.glb',backup/'WD523VCT.glb');shutil.copy2(S/'cad-recipe.json',backup/'cad-recipe.json')
 doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(S/'WD523VCT.f3d')));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 revised={'Body':([166,399,393],[0,43,201.5]),'SideCoverLeft':([1,389,383],[-83.5,43,201.5]),'SideCoverRight':([1,389,383],[83.5,43,201.5]),'FrontLowerCover':([166,.8,220],[0,-157.1,115]),'FootFrontLeft':([18,22,5],[-60,-131,2.5]),'FootFrontRight':([18,22,5],[60,-131,2.5]),'FootRearLeft':([18,22,5],[-60,215,2.5]),'FootRearRight':([18,22,5],[60,215,2.5])}
 for o in list(root.occurrences):
  if o.component.name in revised:assert o.deleteMe()
 recipe=json.loads((S/'cad-recipe.json').read_text('utf8'))
 for name,(size,center) in revised.items():
  comp=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;comp.name=name;feature=comp.features.baseFeatures.add();feature.startEdit()
  box=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[x/10 for x in center]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[x/10 for x in size]);shape=adsk.fusion.TemporaryBRepManager.get().createBox(box);body=comp.bRepBodies.add(shape,feature);body.name=name;feature.finishEdit()
  body.attributes.add('HouseTwin','assembly','FixedAssembly');body.attributes.add('HouseTwin','detail_verified','false')
  part=dict(name=name,size_xyz_mm=size,center_xyz_mm=center,assembly='FixedAssembly',material_role='dark_polymer' if name.startswith('Foot') else 'sku_finish',edge_radius_preview_mm=.3 if 'Cover' in name else 1,detail_verified=False,dimension_basis='official gallery visual approximation; not installation geometry')
  recipe['parts']=[p for p in recipe['parts'] if p['name']!=name]+[part]
 d.computeAll();ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(S/'WD523VCT.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(S/'WD523VCT.step')));doc.close(False)
 checks=[]
 for ext in ['f3d','step']:
  opts=app.importManager.createFusionArchiveImportOptions(str(S/('WD523VCT.'+ext))) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(S/('WD523VCT.'+ext)))
  check=app.importManager.importToNewDocument(opts);design=adsk.fusion.Design.cast(app.activeProduct);design.computeAll();bodies=[b for c in design.allComponents for b in c.bRepBodies];assert len(bodies)==14 and all(b.isSolid for b in bodies)
  checks.append(dict(format=ext,solid_count=len(bodies),reopened=True,sha256=hashlib.sha256((S/('WD523VCT.'+ext)).read_bytes()).hexdigest()))
  if ext=='step':
   obj=design.exportManager.createOBJExportOptions(design.rootComponent,str(S/'WD523VCT-case-mm.obj'));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;assert design.exportManager.execute(obj)
  check.close(False)
 (S/'cad-recipe.json').write_text(json.dumps(recipe,ensure_ascii=False,indent=2),'utf8');(F/'qa/native-case-reopen.json').write_text(json.dumps(checks,indent=2),'utf8')
 if previous:previous.activate()
 print('WD523VCT cover/feet refinement: 14 solids, F3D and STEP reopened')
