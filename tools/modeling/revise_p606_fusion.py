"""Revise the original P606 archive with retained parametric history and profiles."""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib,time
EXTERIOR_ONLY=globals().get('EXTERIOR_ONLY',False)
def run(_context: str):
 r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tools/modeling'));importlib.invalidate_caches();import p606_parts;spec=importlib.reload(p606_parts);m=r/'models/lg/refrigerators/P606GBB092.CKOR';parts=[p for p in spec.PARTS if not EXTERIOR_ONLY or p['scope']=='exterior']
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(m/'source/baseline/P606GBB092.f3d')))
 d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;d.userParameters.itemByName('product_height').expression='1863 mm';d.userParameters.itemByName('door_thickness').expression='75 mm';d.computeAll();comps={o.component.name:o.component for o in root.allOccurrences}
 def state(stage,n=0):
  (r/'tmp/p606-cad-build-state.json').write_text(json.dumps({'stage':stage,'parts_processed':n,'total_parts':len(parts),'unix_time':time.time(),'exterior_only':EXTERIOR_ONLY}), 'utf8')
 state('retained catalogue affine features')
 for name,(lo,hi,mat) in spec.BASE.items():
  comp=comps[name];body=comp.bRepBodies.item(0);bb=body.boundingBox;a=[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10];b=[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10];ratios=[(hi[i]-lo[i])/(b[i]-a[i]) for i in range(3)]
  entities=adsk.core.ObjectCollection.create();entities.add(body)
  if max(abs(v-1) for v in ratios)>1e-7:
   inp=comp.features.scaleFeatures.createInput(entities,comp.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);comp.features.scaleFeatures.add(inp).name='P606_photo_proportion_'+name
  offset=[(lo[i]-a[i]*ratios[i])/10 for i in range(3)]
  if max(abs(v) for v in offset)>1e-8:
   transform=adsk.core.Matrix3D.create();transform.translation=adsk.core.Vector3D.create(*offset);inp=comp.features.moveFeatures.createInput2(entities);inp.defineAsFreeMove(transform);comp.features.moveFeatures.add(inp).name='P606_reference_placement_'+name
 def cut(comp,name,lo,hi,targets=None):
  pin=comp.constructionPlanes.createInput();pin.setByOffset(comp.xYConstructionPlane,adsk.core.ValueInput.createByReal(lo[2]/10));plane=comp.constructionPlanes.add(pin);sk=comp.sketches.add(plane);sk.name=name+'_profile';sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(lo[0]/10,lo[1]/10,0),adsk.core.Point3D.create(hi[0]/10,hi[1]/10,0));inp=comp.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((hi[2]-lo[2])/10));inp.participantBodies=targets or list(comp.bRepBodies);comp.features.extrudeFeatures.add(inp).name=name;plane.isLightBulbOn=False;sk.isVisible=False
 for i,(lo,hi) in enumerate(spec.CAVITIES):cut(comps['Body'],'P606_hollow_'+str(i),lo,hi)
 cut(comps['UpperDoor_-1'],'P606_dispenser_aperture',*spec.DISP_CUT)
 groups={}
 for name in ['interior_fixed',*spec.DOORS,*spec.DRAWERS,'tray_freezer_upper','folding_shelf','mullion_fold']:
  occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=name;groups[name]=occ
 for id,desc in {**spec.DOORS,**spec.DRAWERS}.items():
  for o in list(root.occurrences):
   if o.component.name in desc.get('baseline',[]):o.moveToComponent(groups[id])
 tm=adsk.fusion.TemporaryBRepManager.get()
 for group,occ in groups.items():
  ps=[p for p in parts if (p['parent'] or 'interior_fixed')==group and not p.get('shape')]
  if not ps:continue
  comp=occ.component;bf=comp.features.baseFeatures.add();bf.name='P606_'+group+'_editable_solids';assert bf.startEdit()
  for p in ps:
   lo,hi=p['lo'],p['hi'];center=adsk.core.Point3D.create(*[(a+b)/20 for a,b in zip(lo,hi)]);ob=adsk.core.OrientedBoundingBox3D.create(center,adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]);b=comp.bRepBodies.add(tm.createBox(ob),bf);b.name=p['id'];b.attributes.add('LG_HouseTwin','photo_profile',json.dumps(p))
  assert bf.finishEdit()
  for p in ps:
   if p.get('cut'):cut(comp,'P606_cut_'+p['id'],*p['cut'],[comp.bRepBodies.itemByName(p['id'])])
 state('shared profile extrusions')
 for n,p in enumerate([p for p in parts if p.get('shape')]):
  comp=groups[p['parent'] or 'interior_fixed'].component;lo,hi=p['lo'],p['hi'];shape=p['shape'];axis=1 if shape=='profile_xz' else 0 if shape=='profile_yz' else 2;base=comp.xZConstructionPlane if axis==1 else comp.yZConstructionPlane if axis==0 else comp.xYConstructionPlane;sign=getattr(base.geometry.normal,['x','y','z'][axis]);inp=comp.constructionPlanes.createInput();inp.setByOffset(base,adsk.core.ValueInput.createByReal(lo[axis]/10/sign));plane=comp.constructionPlanes.add(inp);sk=comp.sketches.add(plane);sk.name='P606_'+p['id']+'_profile';sk.isComputeDeferred=True;points=[]
  for a,b in p['profile_mm']:
   xyz=[a,lo[1],b] if axis==1 else [lo[0],a,b] if axis==0 else [a,b,lo[2]];points.append(sk.modelToSketchSpace(adsk.core.Point3D.create(*[v/10 for v in xyz])))
  for a,b in zip(points,points[1:]+points[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(a,b)
  sk.isComputeDeferred=False;feature=comp.features.extrudeFeatures.addSimple(sk.profiles.item(0),adsk.core.ValueInput.createByReal((hi[axis]-lo[axis])/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation);feature.name='P606_'+p['id'];feature.bodies.item(0).name=p['id'];feature.bodies.item(0).attributes.add('LG_HouseTwin','photo_profile',json.dumps(p));plane.isLightBulbOn=False;sk.isVisible=False
  if n%10==0:state('profile extrusions',n)
 groups['tray_freezer_upper'].moveToComponent(groups['drawer_freezer']);groups['mullion_fold'].moveToComponent(groups['door_upper_left'])
 state('exporting archive and STEP');ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/P606GBB092-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/P606GBB092-v2.step')))
 q={'saved':True,'stage':'closed_exterior_WIP' if EXTERIOR_ONLY else 'full_photo_reconstruction','shared_parts':len(parts),'retained_catalogue_bodies':15,'total_bodies':15+len(parts),'profile_extrusions':sum(bool(p.get('shape')) for p in parts),'baseline_parametric_history_retained':True,'official_height_parameter_mm':1863,'door_thickness_photo_estimate_mm':75,'limits':['Interior solid dimensions do not automatically resize with envelope parameters','Text, small bevels, materials and motion are in BLEND/GLB','Hidden linkage, drawer travel and undimensioned depths reconstructed']};(m/'qa/cad-revision.json').write_text(json.dumps(q,indent=2)+'\n','utf8');state('saved',len(parts));print(json.dumps(q))
