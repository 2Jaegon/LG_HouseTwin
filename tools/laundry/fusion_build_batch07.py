"""Dedicated compact dryer native geometry; no other open document is closed."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;temp=adsk.fusion.TemporaryBRepManager.get();doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_RH10_compact_r6';design=adsk.fusion.Design.cast(app.activeProduct);root=design.rootComponent;design.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;base=root.features.baseFeatures.add();base.name='RH10_Dedicated_Compact_Envelope';base.startEdit();parts=[];P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create;f=-285;z=440
 def box(lo,hi):return temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]))
 def cyl(x,z,y1,y2,r):return temp.createCylinderOrCone(P(x/10,y1/10,z/10),r/10,P(x/10,y2/10,z/10),r/10)
 def add(n,b,m,parent='Body'):root.bRepBodies.add(b,base);parts.append({'name':n,'material':m,'parent':parent})
 def ring(n,y1,y2,ro,ri,m,parent='Body'):
  b=cyl(0,z,y1,y2,ro);assert temp.booleanOperation(b,cyl(0,z,y1-1,y2+1,ri),adsk.fusion.BooleanTypes.DifferenceBooleanType);add(n,b,m,parent)
 for x in [-265,265]:
  for y in [-240,265]:add('LevelFoot_'+str(x)+'_'+str(y),box([x-15,y-15,0],[x+15,y+15,25]),'black')
 for side in [-1,1]:add('CabinetSide_'+str(side),box([-300 if side<0 else 288,f+8,18],[-288 if side<0 else 300,315,850]),'charcoal')
 add('CabinetTop',box([-288,f+8,836],[288,315,850]),'charcoal');add('CabinetBack',box([-288,303,18],[288,315,836]),'charcoal');add('CabinetBottom',box([-288,f+8,18],[288,303,30]),'charcoal');add('RearMotorCover',cyl(0,z,315,330,220),'grey')
 b=box([-299,f,18],[299,f+12,846]);assert temp.booleanOperation(b,cyl(0,z,f-1,f+13,205),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(b,box([-260,f-1,753],[-110,f+13,776]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('FrontPanelWithAperture',b,'finish')
 ring('PaintedApertureCollar',f-8,f+3,255,205,'finish');ring('Gasket',f-12,f+15,209,195,'rubber');ring('DrumWall',f+16,90,205,201,'steel');add('DrumBack',cyl(0,z,90,95,201),'steel');add('DrumCentralHub',cyl(0,z,70,90,27),'steel')
 for i,angle in enumerate([90,210,330]):
  rib=box([-16,f+50,z-200],[16,70,z-184]);m=adsk.core.Matrix3D.create();m.setToRotation(math.radians(angle),V(0,1,0),P(0,0,z/10));assert temp.transform(rib,m);add('DrumLifter_'+str(i),rib,'steel')
 ring('DoorOuterRim',-330,-289,265,196,'black','DoorHinge');ring('DoorInnerLiner',-289,-282,259,193,'grey','DoorHinge');add('DoorGlass',cyl(0,z,-326,-323,196),'glass','DoorHinge')
 for i,(ro,ri) in enumerate([(196,185),(185,168)]):ring('DoorGlassBowl_'+str(i),-285+i*20,-265+i*20,ro,ri,'glass_clear','DoorHinge')
 add('DoorGlassBowlEnd',cyl(0,z,-243,-240,168),'glass_clear','DoorHinge');add('DoorHandleGrip',box([225,-293,z-60],[245,-284,z+60]),'grey','DoorHinge');add('DoorLatchHook',box([232,-282,z-8],[246,-264,z+8]),'steel','DoorHinge');add('DoorLockReceptacle',box([248,f-3,z-12],[265,f+10,z+12]),'black')
 for x in [-247,-235]:add('HingeKnuckle_'+str(x),box([x,f-15,z-74],[x+7,f+3,z+74]),'steel')
 tank=box([-280,f-1,742],[-93,f+20,838]);assert temp.booleanOperation(tank,box([-260,f-2,753],[-110,f+21,776]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('CondensateTankDrawer',tank,'finish');add('TankHandleRecess',box([-260,f+21,753],[-110,f+23,776]),'grey');add('ControlDial',cyl(0,795,f-12,f-2,29),'black');add('ControlDisplay',box([110,f-2,765],[280,f-1,832]),'black');add('LintFilterAccess',box([-95,f+9,z-210],[95,f+20,z-193]),'grey')
 base.finishEdit()
 for i,p in enumerate(parts):
  b=root.bRepBodies.item(i);b.name=p['name']
  for k in ['material','parent']:b.attributes.add('HouseTwin',k,p[k])
 assert {b.name for b in root.bRepBodies}=={p['name'] for p in parts}
 for n,v in [('official_width',600),('official_height',850),('official_depth',660),('display_door_center',440)]:design.userParameters.add(n,adsk.core.ValueInput.createByString(str(v)+' mm'),'mm','Official outer sizes; local feature locations are visual estimates, recipe inputs.')
 for n,plane,offset in [('Floor',root.xYConstructionPlane,0),('RearProduct',root.xZConstructionPlane,33),('ClosedFrontProduct',root.xZConstructionPlane,-33)]:
  i=root.constructionPlanes.createInput();i.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(i);cp.name='LaundryDatum_'+n;cp.isLightBulbOn=False
 g='LD-RH10-600-660-r6';folder=ROOT/'models/lg/laundry/groups'/g;out=folder/'source';qa=folder/'qa';out.mkdir(parents=True,exist_ok=True);qa.mkdir(exist_ok=True);ex=design.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(out/(g+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(out/(g+'.step'))));o=ex.createOBJExportOptions(root,str(out/(g+'-mm.obj')));o.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;o.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(o)
 bs=list(root.bRepBodies);lo=[min(getattr(b.preciseBoundingBox.minPoint,a)*10 for b in bs) for a in ['x','y','z']];hi=[max(getattr(b.preciseBoundingBox.maxPoint,a)*10 for b in bs) for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)];assert max(abs(a-b) for a,b in zip(size,[600,660,850]))<.1;app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1000,1000)
 (qa/'fusion.json').write_text(json.dumps({'group':g,'retained_parts':[],'new_parts':parts,'body_count':len(bs),'bounds_mm':{'min':lo,'max':hi,'size':size},'native_part_names_verified':True,'all_documents_preserved':True,'reopened':False,'source_timeline_retained':False,'appearance_approved':False,'physical_motion_verified':False,'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir() if p.suffix in ['.f3d','.step','.obj']}},indent=2),encoding='utf-8');previous.activate();print('RH10_NATIVE_CREATED',len(bs),size)
