"""Retain actual A202 b77 CAD history and add matching editable profile solids."""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib,time
EXTERIOR_ONLY=globals().get('EXTERIOR_ONLY',False)
def run(_context: str):
 r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tools/modeling'));importlib.invalidate_caches();import a202_parts;spec=importlib.reload(a202_parts);m=r/'models/lg/refrigerators/A202S.AKOR';parts=[p for p in spec.PARTS if not EXTERIOR_ONLY or p['scope']=='exterior'];app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(m/'source/baseline/A202.f3d')));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;comps={o.component.name:o.component for o in root.allOccurrences};original_count=len(comps)
 def state(stage,n=0):(r/'tmp/a202/cad-build-state.json').write_text(json.dumps({'stage':stage,'parts_processed':n,'parts_total':len(parts),'exterior_only':EXTERIOR_ONLY,'unix_time':time.time()}),'utf8')
 state('original component correction')
 for name,comp in comps.items():
  lo,hi,mat=spec.BASE[name];body=comp.bRepBodies.item(0);bb=body.boundingBox;a=[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10];b=[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10];ratios=[(hi[i]-lo[i])/(b[i]-a[i]) for i in range(3)];entities=adsk.core.ObjectCollection.create();entities.add(body)
  if max(abs(v-1) for v in ratios)>1e-7:
   inp=comp.features.scaleFeatures.createInput(entities,comp.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);comp.features.scaleFeatures.add(inp).name='A202_reference_proportion_'+name
  offset=[(lo[i]-a[i]*ratios[i])/10 for i in range(3)]
  if max(abs(v) for v in offset)>1e-8:
   transform=adsk.core.Matrix3D.create();transform.translation=adsk.core.Vector3D.create(*offset);inp=comp.features.moveFeatures.createInput2(entities);inp.defineAsFreeMove(transform);comp.features.moveFeatures.add(inp).name='A202_reference_placement_'+name
 def cut(comp,name,lo,hi):
  pin=comp.constructionPlanes.createInput();pin.setByOffset(comp.xYConstructionPlane,adsk.core.ValueInput.createByReal(lo[2]/10));plane=comp.constructionPlanes.add(pin);sk=comp.sketches.add(plane);sk.name=name+'_profile';sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(lo[0]/10,lo[1]/10,0),adsk.core.Point3D.create(hi[0]/10,hi[1]/10,0));inp=comp.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((hi[2]-lo[2])/10));inp.participantBodies=list(comp.bRepBodies);comp.features.extrudeFeatures.add(inp).name=name;plane.isLightBulbOn=False;sk.isVisible=False
 for n,(a,b) in enumerate(spec.CAVITIES):cut(comps['BodyCase'],'A202_hollow_'+str(n),a,b)
 cut(comps['DoorSeal'],'A202_hollow_seal',*spec.SEAL_CUT)
 groups={}
 for id in ['fixed_details',spec.DOOR['node'],*spec.DRAWERS]:
  occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=id;groups[id]=occ
 for o in list(root.occurrences):
  if o.component.name in spec.DOOR['baseline']:o.moveToComponent(groups[spec.DOOR['node']])
 legacy_new=[{'id':id,'lo':lo,'hi':hi,'material':mat,'parent':None} for id,(lo,hi,mat) in spec.BASE.items() if id not in comps];tm=adsk.fusion.TemporaryBRepManager.get()
 for id,occ in groups.items():
  ps=[p for p in [*legacy_new,*parts] if (p['parent'] or 'fixed_details')==id and not p.get('shape')]
  if not ps:continue
  comp=occ.component;bf=comp.features.baseFeatures.add();bf.name='A202_'+id+'_editable_solids';assert bf.startEdit()
  for p in ps:
   a,b=p['lo'],p['hi'];ob=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(v+w)/20 for v,w in zip(a,b)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(w-v)/10 for v,w in zip(a,b)]);body=comp.bRepBodies.add(tm.createBox(ob),bf);body.name=p['id'];body.attributes.add('LG_HouseTwin','reference_profile',json.dumps(p))
  assert bf.finishEdit()
 state('shared sketch profile extrusions')
 profiles=[p for p in parts if p.get('shape')]
 for n,p in enumerate(profiles):
  comp=groups[p['parent'] or 'fixed_details'].component;a,b=p['lo'],p['hi'];shape=p['shape'];axis=1 if shape=='profile_xz' else 0 if shape=='profile_yz' else 2;base=comp.xZConstructionPlane if axis==1 else comp.yZConstructionPlane if axis==0 else comp.xYConstructionPlane;sign=getattr(base.geometry.normal,['x','y','z'][axis]);inp=comp.constructionPlanes.createInput();inp.setByOffset(base,adsk.core.ValueInput.createByReal(a[axis]/10/sign));plane=comp.constructionPlanes.add(inp);sk=comp.sketches.add(plane);sk.name='A202_'+p['id']+'_profile';sk.isComputeDeferred=True
  for pts in [p['profile_mm'],*p.get('holes',[])]:
   points=[]
   for x,z in pts:
    xyz=[x,a[1],z] if axis==1 else [a[0],x,z] if axis==0 else [x,z,a[2]];points.append(sk.modelToSketchSpace(adsk.core.Point3D.create(*[v/10 for v in xyz])))
   for x,y in zip(points,points[1:]+points[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(x,y)
  sk.isComputeDeferred=False;profile=next(pr for pr in sk.profiles if pr.profileLoops.count>1) if p.get('holes') else sk.profiles.item(0);feature=comp.features.extrudeFeatures.addSimple(profile,adsk.core.ValueInput.createByReal((b[axis]-a[axis])/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation);feature.name='A202_'+p['id'];feature.bodies.item(0).name=p['id'];feature.bodies.item(0).attributes.add('LG_HouseTwin','reference_profile',json.dumps(p));plane.isLightBulbOn=False;sk.isVisible=False
  if n%10==0:state('profile extrusions',n)
 state('exporting');ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/A202S-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/A202S-v2.step')));q={'saved':True,'stage':'closed_exterior_WIP' if EXTERIOR_ONLY else 'full_photo_reconstruction','retained_original_CAD_components':original_count,'retained_original_history_items':85,'legacy_BLENDER_details_mirrored_to_CAD':len(legacy_new),'new_detail_parts':len(parts),'total_bodies':len(spec.BASE)+len(parts),'profile_extrusions':len(profiles),'shared_closed_geometry':True,'limitations':['Nominal envelope parameters retained, added internal detail solids do not auto-resize','Closed editable component layout; animation/rig, materials and small text graphics in BLEND/GLB','Concealed pivots/latch dimensions and undimensioned profiles reconstructed']};(m/'qa/cad-revision.json').write_text(json.dumps(q,indent=2)+'\n','utf8');state('saved',len(parts));print(json.dumps(q))
