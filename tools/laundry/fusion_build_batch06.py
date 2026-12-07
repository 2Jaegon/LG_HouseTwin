from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;temp=adsk.fusion.TemporaryBRepManager.get();source=ROOT.parent/'LG-Official-Appliances-20261122/handoffs/LG-CONTINUATION-20261125-b63/freestanding/F17-TPR/cad/F17-TPR.f3d';before=hashlib.sha256(source.read_bytes()).hexdigest()
 im=app.importManager;im.importToNewDocument(im.createFusionArchiveImportOptions(str(source)));old=app.activeDocument;oldroot=adsk.fusion.Design.cast(app.activeProduct).rootComponent
 feet=[(b.name,temp.copy(b)) for b in oldroot.bRepBodies if b.name.startswith('LevelFoot')];assert len(feet)==4;old.name="HouseTwin_F17_readonly_prior_source"
 doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_F17NTPR_openable_r6';design=adsk.fusion.Design.cast(app.activeProduct);root=design.rootComponent;design.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
 base=root.features.baseFeatures.add();base.name='F17_Openable_Derivation_From_Prior_Feet';base.startEdit();parts=[];P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create;front=-358;center=510;rear=374;D=780
 def box(lo,hi):return temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]))
 def cyl(x,z,y1,y2,r):return temp.createCylinderOrCone(P(x/10,y1/10,z/10),r/10,P(x/10,y2/10,z/10),r/10)
 def add(name,b,mat,parent='Body'):
  body=root.bRepBodies.add(b,base);body.name=name;body.attributes.add('HouseTwin','material',mat);body.attributes.add('HouseTwin','parent',parent);parts.append({'name':name,'material':mat,'parent':parent})
 def ring(name,x,z,y1,y2,ro,ri,mat,parent='Body'):
  b=cyl(x,z,y1,y2,ro);assert temp.booleanOperation(b,cyl(x,z,y1-1,y2+1,ri),adsk.fusion.BooleanTypes.DifferenceBooleanType);add(name,b,mat,parent)
 for name,b in feet:add(name,b,'black')
 for side in [-1,1]:add('CabinetSide_'+str(side),box([-325 if side<0 else 311,front+8,18],[-311 if side<0 else 325,rear,950]),'charcoal')
 add('CabinetTop',box([-311,front+8,934],[311,rear,950]),'charcoal');add('CabinetBack',box([-311,rear-12,18],[311,rear,934]),'charcoal');add('CabinetBottom',box([-311,front+8,18],[311,rear-12,30]),'charcoal');add('RearMotorCover',cyl(0,center,rear,D/2,225),'grey')
 b=box([-323,front,18],[323,front+12,946]);assert temp.booleanOperation(b,cyl(0,center,front-1,front+13,222),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(b,box([-284,front-1,837],[-130,front+13,862]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('FrontPanelWithAperture',b,'finish')
 ring('PaintedApertureCollar',0,center,front-8,front+3,269,222,'finish');ring('Gasket',0,center,front-12,front+15,227,208,'rubber');ring('DrumWall',0,center,front+16,85,216,212,'steel');add('DrumBack',cyl(0,center,85,91,212),'steel');add('DrumCentralHub',cyl(0,center,40,85,37),'steel')
 for i,angle in enumerate([0,120,240]):
  rib=box([-20,front+45,center-211],[20,45,center-192]);m=adsk.core.Matrix3D.create();m.setToRotation(math.radians(angle),V(0,1,0),P(0,0,center/10));assert temp.transform(rib,m);add('DrumLifter_'+str(i),rib,'steel')
 ring('DoorOuterRim',0,center,-390,-356,288,208,'black','DoorHinge');ring('DoorInnerLiner',0,center,-356,-350,280,207,'grey','DoorHinge');add('DoorGlass',cyl(0,center,-387,-384,207),'glass','DoorHinge')
 for i,(r1,r2) in enumerate([(207,196),(196,181),(181,172)]):
  y=-354+i*18;b=temp.createCylinderOrCone(P(0,y/10,center/10),r1/10,P(0,(y+18)/10,center/10),r2/10);cut=temp.createCylinderOrCone(P(0,(y-1)/10,center/10),(r1-3)/10,P(0,(y+19)/10,center/10),(r2-3)/10);assert temp.booleanOperation(b,cut,adsk.fusion.BooleanTypes.DifferenceBooleanType);add('DoorGlassBowl_'+str(i),b,'glass_clear','DoorHinge')
 add('DoorGlassBowlEnd',cyl(0,center,-300,-297,172),'glass_clear','DoorHinge');add('DoorHandleGrip',box([242,-364,center-60],[264,-355,center+60]),'charcoal','DoorHinge');add('DoorLatchHook',box([250,-351,center-9],[265,-330,center+9]),'steel','DoorHinge');add('DoorLockReceptacle',box([263,front-3,center-14],[280,front+12,center+14]),'black')
 for x in [-268,-257]:add('HingeKnuckle_'+str(x),box([x,front-15,center-80],[x+7,front+3,center+80]),'steel')
 drawer=box([-300,front-1,810],[-100,front-.4,915]);assert temp.booleanOperation(drawer,box([-284,front-2,837],[-130,front+1,862]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('DetergentDrawer',drawer,'finish');add('DrawerHandleRecess',box([-284,front+13,837],[-130,front+16,862]),'grey');add('ControlDial',cyl(0,875,front-12,front-2,30),'black');add('ControlDisplay',box([105,front-2,845],[290,front-1,905]),'black')
 for x in [-65,65]:add('TouchButton_'+str(x),cyl(x,875,front-2,front-1,10),'finish')
 add('LowerServiceHatch',box([120,front-1,24],[270,front,124]),'finish');base.finishEdit()
 for i,part in enumerate(parts):
  b=root.bRepBodies.item(i);b.name=part['name']
  for key in ['material','parent']:b.attributes.add('HouseTwin',key,part[key])
 assert {b.name for b in root.bRepBodies}=={p['name'] for p in parts}
 for name,value in [('official_width',650),('official_height',950),('official_depth',780),('display_door_center',510)]:design.userParameters.add(name,adsk.core.ValueInput.createByString(str(value)+' mm'),'mm','Official outer sizes; door centre visual only. Recipe drives base solids.')
 for name,plane,offset in [('Floor',root.xYConstructionPlane,0),('RearProduct',root.xZConstructionPlane,39),('ClosedFrontProduct',root.xZConstructionPlane,-39)]:
  i=root.constructionPlanes.createInput();i.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(i);cp.name='LaundryDatum_'+name;cp.isLightBulbOn=False
 folder=ROOT/'models/lg/laundry/groups/LW-F17-650-780-r6';out=folder/'source';qa=folder/'qa';out.mkdir(parents=True,exist_ok=True);qa.mkdir(exist_ok=True);ex=design.exportManager;g='LW-F17-650-780-r6';assert ex.execute(ex.createFusionArchiveExportOptions(str(out/(g+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(out/(g+'.step'))));o=ex.createOBJExportOptions(root,str(out/(g+'-mm.obj')));o.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;o.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(o)
 bs=list(root.bRepBodies);lo=[min(getattr(b.preciseBoundingBox.minPoint,a)*10 for b in bs) for a in ['x','y','z']];hi=[max(getattr(b.preciseBoundingBox.maxPoint,a)*10 for b in bs) for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)];assert max(abs(a-b) for a,b in zip(size,[650,780,950]))<.1
 app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1000,1000);assert hashlib.sha256(source.read_bytes()).hexdigest()==before
 (qa/'fusion.json').write_text(json.dumps({'group':g,'sku':'F17NTPR','baseline':str(source),'baseline_sha256':before,'retained_parts':[x[0] for x in feet],'new_parts':parts,'parts_bounds_mm':[{'name':b.name,'lo':[getattr(b.preciseBoundingBox.minPoint,a)*10 for a in ['x','y','z']],'hi':[getattr(b.preciseBoundingBox.maxPoint,a)*10 for a in ['x','y','z']]} for b in bs],'bounds_mm':{'min':lo,'max':hi,'size':size},'cad_units':'cm internally, OBJ mm','datum':'floor center; -Y front; Z up','body_count':len(bs),'reopened':False,'native_part_names_verified':True,'all_documents_preserved':True,'source_timeline_retained':False,'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir() if p.suffix in ['.f3d','.step','.obj']},'appearance_approved':False,'physical_motion_verified':False},indent=2),encoding='utf-8');previous.activate();print('F17_NATIVE_PROTOTYPE',len(bs),size)
