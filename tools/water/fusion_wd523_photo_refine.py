import adsk.core,adsk.fusion,json,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD523VCT';S=F/'source'
def run(_context):
 app=adsk.core.Application.get();previous=app.activeDocument;backup=S/'before-wd523-photo';backup.mkdir(exist_ok=False)
 for ext in ['f3d','step','blend']:shutil.copy2(S/('WD523VCT.'+ext),backup/('WD523VCT.'+ext))
 shutil.copy2(F/'web/WD523VCT.glb',backup/'WD523VCT.glb')
 doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(S/'WD523VCT.f3d')));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
 recipe=json.loads((S/'cad-recipe.json').read_text('utf8'));revised={'ControlHead':([98,84,174],[0,-200,331]),'ControlPanel':([96,1,166],[0,-242,331]),'WaterNozzle':([14,14,12],[0,-207.5,232]),'NozzleCollar':([76,52,8],[0,-207.5,240])}
 for o in list(root.occurrences):
  if o.component.name in revised:assert o.deleteMe()
 for name,(size,center) in revised.items():
  comp=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;comp.name=name;feature=comp.features.baseFeatures.add();feature.startEdit();temp=adsk.fusion.TemporaryBRepManager.get()
  if name=='WaterNozzle':
   low=adsk.core.Point3D.create(center[0]/10,center[1]/10,(center[2]-size[2]/2)/10);high=adsk.core.Point3D.create(center[0]/10,center[1]/10,(center[2]+size[2]/2)/10);shape=temp.createCylinderOrCone(low,size[0]/20,high,size[0]/20)
  else:
   box=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[x/10 for x in center]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[x/10 for x in size]);shape=temp.createBox(box)
  body=comp.bRepBodies.add(shape,feature);body.name=name;feature.finishEdit();body.attributes.add('HouseTwin','assembly','DesktopOutletPivot');body.attributes.add('HouseTwin','detail_verified','false')
  part={'name':name,'size_xyz_mm':size,'center_xyz_mm':center,'assembly':'DesktopOutletPivot','material_role':'nozzle_metal' if name in ['WaterNozzle','NozzleCollar'] else 'sku_finish','edge_radius_preview_mm':.6 if name=='ControlPanel' else 1.5,'detail_verified':False,'dimension_basis':'official gallery photo proportions, not official dimension'}
  recipe['parts']=[p for p in recipe['parts'] if p['name']!=name]+[part]
 d.computeAll();ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(S/'WD523VCT.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(S/'WD523VCT.step')));doc.close(False)
 checks=[]
 for ext in ['f3d','step']:
  options=app.importManager.createFusionArchiveImportOptions(str(S/('WD523VCT.'+ext))) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(S/('WD523VCT.'+ext)))
  check=app.importManager.importToNewDocument(options);design=adsk.fusion.Design.cast(app.activeProduct);design.computeAll();bodies=[b for c in design.allComponents for b in c.bRepBodies];assert all(b.isSolid for b in bodies)
  checks.append({'format':ext,'solid_count':len(bodies),'reopened':True})
  if ext=='step':
   obj=design.exportManager.createOBJExportOptions(design.rootComponent,str(S/'WD523VCT-photo-mm.obj'));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;assert design.exportManager.execute(obj)
  check.close(False)
 (S/'cad-recipe.json').write_text(json.dumps(recipe,ensure_ascii=False,indent=2),'utf8');(F/'qa/native-photo-reopen.json').write_text(json.dumps(checks,indent=2),'utf8')
 if previous:previous.activate()
 print('WD523VCT four native components amended; F3D and STEP reopened')
