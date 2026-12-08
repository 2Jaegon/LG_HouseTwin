"""Refine six rear-shell bodies only in the task-owned CAD copies; preserve prior named BRep parts in a fresh editable base feature."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
 for g,D in [('LW-F24-Traditional-830-r6',830),('LW-F21-Traditional-770-r6',770),('LW-F19-WhiteDoor-770-r6',770)]:
  folder=ROOT/'models/lg/laundry/groups'/g;dest=folder/'source';qa=folder/'qa';report=json.loads((qa/'fusion.json').read_text(encoding='utf-8'));old_files=report.get('files',{});im=app.importManager;assert im.importToNewDocument(im.createFusionArchiveImportOptions(str(dest/(g+'.f3d'))));source_doc=app.activeDocument;source_root=adsk.fusion.Design.cast(app.activeProduct).rootComponent;count=source_root.bRepBodies.count
  names=['CabinetSide_-1','CabinetSide_1','CabinetTop','CabinetBack','CabinetBottom','RearMotorCover']
  copied=[(body.name,temp.copy(body)) for body in source_root.bRepBodies if body.name not in names];assert len(copied)==count-6;source_doc.name="HouseTwin_batch05_readonly_source_"+g
  doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_'+g+'_rear_refined';d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
  base=root.features.baseFeatures.add();base.name='Traditional_Named_Parts_Reused_Rear_Refined';base.startEdit();front=-D/2+50;rear=D/2-20
  part_info={p['name']:p for p in report['new_parts']}
  for name,b in copied:
   body=root.bRepBodies.add(b,base);body.name=name
   for attr in ['material','parent']:
    if name in part_info:body.attributes.add('HouseTwin',attr,part_info[name][attr])
  def box(lo,hi):return temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]))
  def add(name,b,mat):
   body=root.bRepBodies.add(b,base);body.name=name;body.attributes.add('HouseTwin','material',mat);body.attributes.add('HouseTwin','parent','Body')
  for side in [-1,1]:add('CabinetSide_'+str(side),box([-350 if side<0 else 336,front+8,20],[-336 if side<0 else 350,rear,990]),'charcoal')
  add('CabinetTop',box([-336,front+8,974],[336,rear,990]),'charcoal');add('CabinetBack',box([-336,rear-12,20],[336,rear,974]),'charcoal');add('CabinetBottom',box([-336,front+8,20],[336,rear-12,32]),'charcoal');add('RearMotorCover',temp.createCylinderOrCone(P(0,rear/10,54),25.3,P(0,D/20,54),25.3),'grey');base.finishEdit();assert root.bRepBodies.count==count
  # Copied BaseFeature source-body names can reset when edit ends. Name the
  # final result bodies, then assert exact identity before any export.
  expected=[name for name,b in copied]+names
  assert len(expected)==root.bRepBodies.count and len(set(expected))==len(expected)
  for i,name in enumerate(expected):
   body=root.bRepBodies.item(i);body.name=name
   if name in part_info:
    for attr in ['material','parent']:body.attributes.add('HouseTwin',attr,part_info[name][attr])
  assert {b.name for b in root.bRepBodies}==set(expected)
  for name,value in [('official_width',700),('official_height',990),('official_depth',D),('preview_hinge_x',-282),('display_rear_inset',20)]:d.userParameters.add(name,adsk.core.ValueInput.createByString(str(value)+' mm'),'mm','Dimensions drive the supplied rebuild recipe; base solids editable independently. Preview values are not mechanical datums.')
  for name,plane,offset in [('Floor',root.xYConstructionPlane,0),('RearProduct',root.xZConstructionPlane,D/20),('ClosedFrontProduct',root.xZConstructionPlane,-D/20)]:
   i=root.constructionPlanes.createInput();i.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(i);cp.name='LaundryDatum_'+name;cp.isLightBulbOn=False
  root.attributes.add('HouseTwin','geometry_group',g);root.attributes.add('HouseTwin','motion','preview_only')
  parts=[]
  for b in root.bRepBodies:
   bb=b.preciseBoundingBox;parts.append({'name':b.name,'lo':[getattr(bb.minPoint,a)*10 for a in ['x','y','z']],'hi':[getattr(bb.maxPoint,a)*10 for a in ['x','y','z']]})
  lo=[min(p['lo'][i] for p in parts) for i in range(3)];hi=[max(p['hi'][i] for p in parts) for i in range(3)];size=[b-a for a,b in zip(lo,hi)];assert max(abs(a-b) for a,b in zip(size,[700,D,990]))<1
  ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(dest/(g+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(dest/(g+'.step'))));o=ex.createOBJExportOptions(root,str(dest/(g+'-mm.obj')));o.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;o.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(o);app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1000,1000)
  report.update(parts_bounds_mm=parts,bounds_mm={'min':lo,'max':hi,'size':size},reopened=False,rear_shell_refinement={'rear_inset_mm':20,'scope':'Photo-estimated outer shell only. Overall official depth and source feet preserved. No plumbing/kit datum approval.','editable_structure':'Named BRep parts in a fresh base feature; immutable earlier native remains in lineage. Rebuild recipe drives dimensions.','source_timeline_retained':False,'all_open_documents_preserved':True,'old_native_sha256':old_files.get(g+'.f3d',{}).get('sha256')})
  report['files']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in dest.iterdir() if p.suffix in ['.f3d','.step','.obj']};(qa/'fusion.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('REAR_SHELL_REFINED',g,count,size,flush=True)
 previous.activate()
