"""Continue exact color-batch03 CAD, retaining12 parts and53 original history items."""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib,time
EXTERIOR_ONLY=globals().get('EXTERIOR_ONLY',False)
def run(_context: str):
 r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(Path(__file__).parent));import b053_parts;spec=importlib.reload(b053_parts);m=r/'models/lg/refrigerators/B053S14.AKOR';parts=[p for p in spec.PARTS if not EXTERIOR_ONLY or p['scope']=='exterior'];app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(m/'source/baseline/B053.f3d')));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;comps={o.component.name:o.component for o in root.allOccurrences};assert len(comps)==12
 def state(stage,n=0):(r/'tmp/b053/cad-state.json').write_text(json.dumps(dict(stage=stage,processed=n,total=len(parts),exterior_only=EXTERIOR_ONLY,unix_time=time.time())),'utf8')
 state('correcting retained originals')
 for id,c in comps.items():
  lo,hi,mat=spec.BASE[id];b=c.bRepBodies.item(0);bb=b.boundingBox;a=[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10];z=[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10];ratios=[(hi[i]-lo[i])/(z[i]-a[i]) for i in range(3)];items=adsk.core.ObjectCollection.create();items.add(b)
  if max(abs(v-1) for v in ratios)>1e-7:
   inp=c.features.scaleFeatures.createInput(items,c.originConstructionPoint,adsk.core.ValueInput.createByReal(1));assert inp.setToNonUniform(*[adsk.core.ValueInput.createByReal(v) for v in ratios]);c.features.scaleFeatures.add(inp).name='B053_reference_proportion_'+id
  offset=[(lo[i]-a[i]*ratios[i])/10 for i in range(3)]
  if max(abs(v) for v in offset)>1e-8:
   tr=adsk.core.Matrix3D.create();tr.translation=adsk.core.Vector3D.create(*offset);inp=c.features.moveFeatures.createInput2(items);inp.defineAsFreeMove(tr);c.features.moveFeatures.add(inp).name='B053_reference_placement_'+id
 def cut(c,id,lo,hi):
  inp=c.constructionPlanes.createInput();inp.setByOffset(c.xYConstructionPlane,adsk.core.ValueInput.createByReal(lo[2]/10));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.name=id+'_profile';sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(lo[0]/10,lo[1]/10,0),adsk.core.Point3D.create(hi[0]/10,hi[1]/10,0));inp=c.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);inp.setDistanceExtent(False,adsk.core.ValueInput.createByReal((hi[2]-lo[2])/10));inp.participantBodies=list(c.bRepBodies);c.features.extrudeFeatures.add(inp).name=id;plane.isLightBulbOn=False;sk.isVisible=False
 for i,(a,b) in enumerate(spec.CAVITIES):cut(comps['BodyCase'],'B053_hollow_'+str(i),a,b)
 cut(comps['DoorSeal'],'B053_hollow_seal',*spec.SEAL_CUT);cut(comps['UpperPocketTrim'],'B053_top_right_grip',*spec.GRIP_CUT)
 groups={}
 for id in ['fixed_details','door_main']:
  occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=id;groups[id]=occ
 for o in list(root.occurrences):
  if o.component.name in spec.DOOR['baseline']:o.moveToComponent(groups['door_main'])
 tm=adsk.fusion.TemporaryBRepManager.get()
 for id,occ in groups.items():
  ps=[p for p in parts if not p.get('shape') and (p['parent'] or 'fixed_details')==id]
  if not ps:continue
  c=occ.component;bf=c.features.baseFeatures.add();bf.name='B053_'+id+'_editable_solids';assert bf.startEdit()
  for p in ps:
   a,b=p['lo'],p['hi'];ob=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(v+w)/20 for v,w in zip(a,b)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(w-v)/10 for v,w in zip(a,b)]);body=c.bRepBodies.add(tm.createBox(ob),bf);body.name=p['id'];body.attributes.add('LG_HouseTwin','reference_profile',json.dumps(p))
  assert bf.finishEdit()
 profiles=[p for p in parts if p.get('shape')]
 for n,p in enumerate(profiles):
  state('profile extrusions',n);c=groups[p['parent'] or 'fixed_details'].component;a,b=p['lo'],p['hi'];axis=1 if p['shape']=='profile_xz' else 0 if p['shape']=='profile_yz' else 2;base=c.xZConstructionPlane if axis==1 else c.yZConstructionPlane if axis==0 else c.xYConstructionPlane;sign=getattr(base.geometry.normal,['x','y','z'][axis]);inp=c.constructionPlanes.createInput();inp.setByOffset(base,adsk.core.ValueInput.createByReal(a[axis]/10/sign));plane=c.constructionPlanes.add(inp);sk=c.sketches.add(plane);sk.name='B053_'+p['id']+'_profile';sk.isComputeDeferred=True
  for pts in [p['profile_mm'],*p.get('holes',[])]:
   vs=[]
   for x,z in pts:
    xyz=[x,a[1],z] if axis==1 else [a[0],x,z] if axis==0 else [x,z,a[2]];vs.append(sk.modelToSketchSpace(adsk.core.Point3D.create(*[v/10 for v in xyz])))
   for x,y in zip(vs,vs[1:]+vs[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(x,y)
  sk.isComputeDeferred=False;pr=max(sk.profiles,key=lambda pr:pr.profileLoops.count);feat=c.features.extrudeFeatures.addSimple(pr,adsk.core.ValueInput.createByReal((b[axis]-a[axis])/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation);feat.name='B053_'+p['id'];feat.bodies.item(0).name=p['id'];feat.bodies.item(0).attributes.add('LG_HouseTwin','reference_profile',json.dumps(p));plane.isLightBulbOn=False;sk.isVisible=False
 state('exporting');ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/B053S14-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/B053S14-v2.step')));report=dict(saved=True,stage='closed_exterior_WIP' if EXTERIOR_ONLY else 'full_photo_reconstruction',retained_original_components=12,retained_original_history=53,total_bodies=len(spec.BASE)+len(parts),profile_extrusions=len(profiles),limitations=['Nominal source parameters retained; added detail solids do not automatically rescale','Closed editable CAD layout; rig/PBR and tiny text in BLEND','Hidden back cover/pivot and fine undimensioned details are reconstructed']);(m/'qa/cad-revision.json').write_text(json.dumps(report,indent=2)+'\n','utf8');state('saved',len(parts));print(json.dumps(report))
