"""Hollow a prior dedicated one-body frame; create two independently named doors."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2]
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;temp=adsk.fusion.TemporaryBRepManager.get();source=ROOT.parent/'LG-Official-Appliances-20261122/handoffs/LG-team-reuse-20261124-r1/freestanding/WL21/cad/WL21.f3d';before=hashlib.sha256(source.read_bytes()).hexdigest();assert before=='9a6ea25979ec23b7e64f292e60ee533449fc54a9b759ec9d17d2f8b92e660fa2';im=app.importManager;assert im.importToNewDocument(im.createFusionArchiveImportOptions(str(source)));oldroot=adsk.fusion.Design.cast(app.activeProduct).rootComponent;retained={b.name:temp.copy(b) for b in oldroot.bRepBodies if b.name in ['door_shell','finish_upper_front','finish_lower_front']};assert len(retained)==3
 doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_W2421EEAMR_onebody_r6';design=adsk.fusion.Design.cast(app.activeProduct);root=design.rootComponent;design.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;base=root.features.baseFeatures.add();base.name='WL21_OneBody_Frame_And_Independent_Doors';base.startEdit();parts=[];P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create;f=-365;radial=303/280
 def box(lo,hi):return temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]))
 def cyl(x,z,y1,y2,r):return temp.createCylinderOrCone(P(x/10,y1/10,z/10),r/10,P(x/10,y2/10,z/10),r/10)
 def cut(b,tool):assert temp.booleanOperation(b,tool,adsk.fusion.BooleanTypes.DifferenceBooleanType);return b
 def add(n,b,m,parent='Body',prior=None):root.bRepBodies.add(b,base);parts.append({'name':n,'material':m,'parent':parent,'prior_part':prior})
 def ring(n,z,y1,y2,ro,ri,m,parent='Body'):add(n,cut(cyl(0,z,y1,y2,ro),cyl(0,z,y1-1,y2+1,ri)),m,parent)
 frame=retained['door_shell'];cut(frame,box([-338,-353,20],[338,403,1878]));cut(frame,box([-351,-366,-1],[351,416,18]))
 for z in [520,1478]:cut(frame,cyl(0,z,-366,-352,230))
 cut(frame,box([-284,-366,865],[-145,-352,895]));add('CabinetFrame_OneBody',frame,'charcoal',prior='door_shell')
 for old,n,z,mat in [('finish_lower_front','LowerFrontPanel',520,'finish'),('finish_upper_front','UpperFrontPanel',1478,'upper_finish')]:
  b=retained[old];cut(b,cyl(0,z,-367,-364,230))
  if z==520:cut(b,box([-284,-367,865],[-145,-364,895]))
  add(n,b,mat,prior=old)
 for x in [-300,300]:
  for y in [-310,350]:add('LevelFoot_'+str(x)+'_'+str(y),box([x-16,y-16,0],[x+16,y+16,20]),'black')
 add('CentralControlPanel',box([-348,-367,972],[348,-365,1067]),'black');add('DetergentDrawer',cut(box([-300,-366,845],[-130,-365.4,930]),box([-284,-367,865],[-145,-365,895])),'finish');add('DrawerHandleRecess',box([-284,-351,865],[-145,-348,895]),'grey');add('LowerServiceHatch',box([-290,-366,35],[-150,-365.4,150]),'finish')
 for kind,z in [('Washer',520),('Dryer',1478)]:
  parent='DoorHinge'+kind
  ring(kind+'_PaintedApertureCollar',z,f-8,f+3,269,207,'finish' if kind=='Washer' else 'upper_finish');ring(kind+'_Gasket',z,f-12,f+15,211,195,'rubber');ring(kind+'_DrumWall',z,f+16,90,207,203,'steel');add(kind+'_DrumBack',cyl(0,z,90,95,203),'steel');add(kind+'_DrumCentralHub',cyl(0,z,55,90,35),'steel')
  for i,a in enumerate([30,150,270]):
   rib=box([-16,f+50,z-203],[16,60,z-185]);m=adsk.core.Matrix3D.create();m.setToRotation(math.radians(a),V(0,1,0),P(0,0,z/10));assert temp.transform(rib,m);add(kind+'_DrumLifter_'+str(i),rib,'steel')
  ring(kind+'_DoorOuterRim',z,-415,-373,280,204,'black',parent);ring(kind+'_DoorInnerLiner',z,-373,-366,272,199,'grey',parent);add(kind+'_DoorGlass',cyl(0,z,-412,-409,204),'glass',parent)
  for i,(ro,ri) in enumerate([(204,192),(192,176)]):ring(kind+'_DoorGlassBowl_'+str(i),z,-371+i*20,-351+i*20,ro,ri,'glass_clear',parent)
  add(kind+'_DoorGlassBowlEnd',cyl(0,z,-329,-326,176),'glass_clear',parent);add(kind+'_DoorHandleGrip',box([236,-379,z-60],[255,-370,z+60]),'grey',parent);add(kind+'_DoorLatchHook',box([242,-366,z-8],[259,-346,z+8]),'steel',parent);add(kind+'_DoorLockReceptacle',box([262,f-3,z-14],[278,f+12,z+14]),'black')
  for x in [-260,-248]:add(kind+'_HingeKnuckle_'+str(x),box([x,f-15,z-74],[x+7,f+3,z+74]),'steel')
  if kind=='Dryer':add(kind+'_LintFilterAccess',box([-95,f+9,z-209],[95,f+20,z-192]),'grey')
 # Match the exact W photo's larger two door outlines. Local radial estimates,
 # not a whole-product scale or a production hinge measurement.
 for part,body in zip(parts,list(root.bRepBodies)):
  if part['name'].startswith(('Washer_','Dryer_')):
   zz=520 if part['name'].startswith('Washer_') else 1478
   m=adsk.core.Matrix3D.create();m.setCell(0,0,radial);m.setCell(2,2,radial);m.setCell(2,3,zz/10*(1-radial))
   tempbody=temp.copy(body);assert temp.transform(tempbody,m)
   # BRepBody transform through move feature would mix the base recipe; replace
   # the direct temporary part inside this still-open BaseFeature instead.
   body.deleteMe();root.bRepBodies.add(tempbody,base)
 # Deleting/readding reorders the scaled suffix. The unscaled prefix stays first.
 base.finishEdit()
 for i,p in enumerate(parts):
  b=root.bRepBodies.item(i);b.name=p['name']
  for k in ['material','parent']:b.attributes.add('HouseTwin',k,p[k])
 assert {b.name for b in root.bRepBodies}=={p['name'] for p in parts}
 for n,v in [('official_width',700),('official_height',1890),('official_depth',830),('display_washer_door_center',520),('display_dryer_door_center',1478)]:design.userParameters.add(n,adsk.core.ValueInput.createByString(str(v)+' mm'),'mm','Official envelope / prior one-body photo reference; local positions are display estimates and recipe inputs.')
 for n,plane,offset in [('Floor',root.xYConstructionPlane,0),('RearProduct',root.xZConstructionPlane,41.5),('ClosedFrontProduct',root.xZConstructionPlane,-41.5)]:
  i=root.constructionPlanes.createInput();i.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(i);cp.name='LaundryDatum_'+n;cp.isLightBulbOn=False
 g='LT-W-Classic-830-r6';folder=ROOT/'models/lg/laundry/groups'/g;out=folder/'source';qa=folder/'qa';out.mkdir(parents=True,exist_ok=True);qa.mkdir(exist_ok=True);ex=design.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(out/(g+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(out/(g+'.step'))));o=ex.createOBJExportOptions(root,str(out/(g+'-mm.obj')));o.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;o.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(o)
 bs=list(root.bRepBodies);lo=[min(getattr(b.preciseBoundingBox.minPoint,a)*10 for b in bs) for a in ['x','y','z']];hi=[max(getattr(b.preciseBoundingBox.maxPoint,a)*10 for b in bs) for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)];assert max(abs(a-b) for a,b in zip(size,[700,830,1890]))<1;assert hashlib.sha256(source.read_bytes()).hexdigest()==before;app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1000,1000)
 (qa/'fusion.json').write_text(json.dumps({'group':g,'one_body':True,'prior_source':str(source),'prior_source_sha256':before,'retained_prior_part_bases':list(retained),'retained_parts':[],'new_parts':parts,'body_count':len(bs),'bounds_mm':{'min':lo,'max':hi,'size':size},'native_part_names_verified':True,'reopened':False,'all_documents_preserved':True,'source_timeline_retained':False,'appearance_approved':False,'physical_motion_verified':False,'files':{p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir() if p.suffix in ['.f3d','.step','.obj']}},indent=2),encoding='utf-8');previous.activate();print('ONE_BODY_NATIVE_CREATED',len(bs),size)
