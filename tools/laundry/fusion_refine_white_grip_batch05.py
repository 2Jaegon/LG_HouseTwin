"""The white door has a plain front; its grip recess belongs at the rear rim."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;g='LW-F19-WhiteDoor-770-r6';folder=ROOT/'models/lg/laundry/groups'/g;dest=folder/'source';p=folder/'qa/fusion.json';report=json.loads(p.read_text(encoding='utf-8'));temp=adsk.fusion.TemporaryBRepManager.get();im=app.importManager;assert im.importToNewDocument(im.createFusionArchiveImportOptions(str(dest/(g+'.f3d'))));source=app.activeDocument;source.name='HouseTwin_batch05_white_before_grip_refinement';source_root=adsk.fusion.Design.cast(app.activeProduct).rootComponent
 excluded=['DoorOuterRim','DoorExternalHandlePocket'];copies=[(b.name,temp.copy(b)) for b in source_root.bRepBodies if b.name not in excluded];assert len(copies)==58
 doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_batch05_white_door_rear_grip';d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;base=root.features.baseFeatures.add();base.name='WhiteFront_RearRimGrip_PhotoRefinement';base.startEdit();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
 for name,b in copies:root.bRepBodies.add(b,base)
 def cyl(y1,y2,r):return temp.createCylinderOrCone(P(0,y1/10,55),r/10,P(0,y2/10,55),r/10)
 def box(lo,hi):return temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]))
 def slot(y1,y2):
  b=cyl(y1,y2,286);assert temp.booleanOperation(b,cyl(y1-1,y2+1,256),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(b,box([245,y1-1,460],[305,y2+1,640]),adsk.fusion.BooleanTypes.IntersectionBooleanType);return b
 rim=cyl(-385,-351,303);assert temp.booleanOperation(rim,cyl(-386,-350,222),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(rim,slot(-361,-350),adsk.fusion.BooleanTypes.DifferenceBooleanType);root.bRepBodies.add(rim,base);root.bRepBodies.add(slot(-361,-360.5),base);base.finishEdit()
 expected=[n for n,b in copies]+excluded;info={r['name']:r for r in report['new_parts']};assert root.bRepBodies.count==60
 for i,name in enumerate(expected):
  b=root.bRepBodies.item(i);b.name=name
  if name in info:
   for key in ['material','parent']:b.attributes.add('HouseTwin',key,info[name][key])
 assert {b.name for b in root.bRepBodies}==set(expected)
 for name,value in [('official_width',700),('official_height',990),('official_depth',770),('display_rear_inset',20)]:d.userParameters.add(name,adsk.core.ValueInput.createByString(str(value)+' mm'),'mm','Recipe inputs; solids are directly editable. Cosmetic local values are estimates.')
 for name,plane,offset in [('Floor',root.xYConstructionPlane,0),('RearProduct',root.xZConstructionPlane,38.5),('ClosedFrontProduct',root.xZConstructionPlane,-38.5)]:
  i=root.constructionPlanes.createInput();i.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(i);cp.name='LaundryDatum_'+name;cp.isLightBulbOn=False
 root.attributes.add('HouseTwin','geometry_group',g);parts=[]
 for b in root.bRepBodies:
  bb=b.preciseBoundingBox;parts.append({'name':b.name,'lo':[getattr(bb.minPoint,a)*10 for a in ['x','y','z']],'hi':[getattr(bb.maxPoint,a)*10 for a in ['x','y','z']]})
 report.update(parts_bounds_mm=parts,white_grip_refinement={'front_is_plain_white':True,'grip_recess_on_rear_rim':True,'local_dimensions_official':False,'all_documents_preserved':True});ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(dest/(g+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(dest/(g+'.step'))));o=ex.createOBJExportOptions(root,str(dest/(g+'-mm.obj')));o.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;o.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(o);app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(folder/'qa/fusion.png'),1000,1000);report['files']={f.name:{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in dest.iterdir() if f.suffix in ['.f3d','.step','.obj']};p.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');previous.activate();print('WHITE_FRONT_REAR_GRIP_REFINED',len(parts))
