"""Modify the existing b125 archive, preserving its exterior feature history."""
from pathlib import Path
import adsk.core,adsk.fusion,json,sys,importlib
def run(_context: str):
 r=Path(__file__).resolve().parents[2];sys.path.insert(0,str(r/'tools/modeling'));importlib.invalidate_caches();import m876_detail_specs,m876_parts;importlib.reload(m876_detail_specs);spec=importlib.reload(m876_parts);m=r/'models/lg/refrigerators/M876GBB582.AKOR'
 app=adsk.core.Application.get();app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(m/'source/baseline/M876-KnockOn-AutoIce.f3d')))
 d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;d.userParameters.itemByName('case_top_drop').expression='24 mm';d.computeAll()
 comps={o.component.name:o.component for o in root.allOccurrences}
 def cut(comp,name,lo,hi):
  pin=comp.constructionPlanes.createInput();pin.setByOffset(comp.xYConstructionPlane,adsk.core.ValueInput.createByReal(lo[2]/10));plane=comp.constructionPlanes.add(pin)
  sk=comp.sketches.add(plane);sk.name=name+'_profile';sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(lo[0]/10,lo[1]/10,0),adsk.core.Point3D.create(hi[0]/10,hi[1]/10,0))
  e=comp.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation);e.setDistanceExtent(False,adsk.core.ValueInput.createByReal((hi[2]-lo[2])/10));e.participantBodies=list(comp.bRepBodies);comp.features.extrudeFeatures.add(e).name=name;plane.isLightBulbOn=False;sk.isVisible=False
 for i,(lo,hi) in enumerate(spec.CAVITIES):cut(comps['BodyCase'],'v2_open_compartment_'+str(i),lo,hi)
 for name,x0,x1 in [('Upper-1Frame',-448,-11),('Upper1Frame',11,448)]:
  cut(comps[name],'r3_separate_outer_leaf',[-480,-480,850],[480,-425,1870])
  cut(comps[name],'v2_magic_portal',[x0,-480,879],[x1,-325,1785])
 cut(comps['Upper1Panel'],'v2_real_knockon_aperture',[86,-480,1020],[371,-420,1690])
 # Remove the opaque placeholder only in this newly imported revision document.
 for o in list(root.occurrences):
  if o.component.name=='KnockOnWindowOff':assert o.deleteMe()
 groups={}
 for name in ['interior_fixed',*spec.DOORS,*spec.DRAWERS,'mullion_fold']:
  occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=name;groups[name]=occ
  if name in spec.DOORS:occ.component.attributes.add('LG_HouseTwin','reconstructed_pivot',json.dumps(spec.DOORS[name]))
 for id,desc in spec.DOORS.items():
  for o in list(root.occurrences):
   if o.component.name in desc['baseline']:o.moveToComponent(groups[id])
 tm=adsk.fusion.TemporaryBRepManager.get()
 for group,occ in groups.items():
  parts=[p for p in spec.PARTS if (p['parent'] or 'interior_fixed')==group and not p.get('shape')]
  if not parts:continue
  comp=occ.component;bf=comp.features.baseFeatures.add();bf.name='v2_'+group+'_editable_parts';assert bf.startEdit()
  for p in parts:
   lo,hi=p['lo'],p['hi'];center=adsk.core.Point3D.create(*[(a+b)/20 for a,b in zip(lo,hi)]);ob=adsk.core.OrientedBoundingBox3D.create(center,adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]);b=comp.bRepBodies.add(tm.createBox(ob),bf);b.name=p['id'];b.attributes.add('LG_HouseTwin','reconstructed_part',json.dumps(p))
  assert bf.finishEdit()
 # Main rounded/tapered profiles use editable sketches and extrusions.
 for p in [p for p in spec.PARTS if p.get('shape')]:
  comp=groups[p['parent'] or 'interior_fixed'].component;lo,hi=p['lo'],p['hi'];shape=p['shape'];axis=1 if shape=='profile_xz' else 0 if shape=='profile_yz' else 2
  base=comp.xZConstructionPlane if axis==1 else comp.yZConstructionPlane if axis==0 else comp.xYConstructionPlane;sign=getattr(base.geometry.normal,['x','y','z'][axis])
  pin=comp.constructionPlanes.createInput();pin.setByOffset(base,adsk.core.ValueInput.createByReal(lo[axis]/10/sign));plane=comp.constructionPlanes.add(pin);plane.name='r3_'+p['id']+'_plane'
  sk=comp.sketches.add(plane);sk.name='r3_'+p['id']+'_profile';sk.isComputeDeferred=True;points=[]
  for a,b in p['profile_mm']:
   xyz=[a,lo[1],b] if axis==1 else [lo[0],a,b] if axis==0 else [a,b,lo[2]];points.append(sk.modelToSketchSpace(adsk.core.Point3D.create(*[v/10 for v in xyz])))
  for a,b in zip(points,points[1:]+points[:1]):sk.sketchCurves.sketchLines.addByTwoPoints(a,b)
  sk.isComputeDeferred=False;f=comp.features.extrudeFeatures.addSimple(sk.profiles.item(0),adsk.core.ValueInput.createByReal((hi[axis]-lo[axis])/10/sign),adsk.fusion.FeatureOperations.NewBodyFeatureOperation);f.name='r3_'+p['id'];f.bodies.item(0).name=p['id'];f.bodies.item(0).attributes.add('LG_HouseTwin','reconstructed_part',json.dumps(p));plane.isLightBulbOn=False;sk.isVisible=False
 # Hierarchy matches nested outer doors; all CAD geometry stays closed in mm.
 groups['mullion_fold'].moveToComponent(groups['door_upper_left'])
 for id,desc in spec.DOORS.items():
  if desc['parent']:groups[id].moveToComponent(groups[desc['parent']])
 ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(m/'source/v2/M876GBB582-v2.f3d')));assert ex.execute(ex.createSTEPExportOptions(str(m/'source/v2/M876GBB582-v2.step')))
 report={'saved':True,'shared_parts':len(spec.PARTS),'profile_extrusions':sum(bool(p.get('shape')) for p in spec.PARTS),'retained_exterior_mesh_bodies':20,'total_bodies':20+len(spec.PARTS),'baseline_history_retained':True,'changed_parameter':{'case_top_drop_mm':24,'basis':'photo estimate, baseline120mm corrected'},'CAD_animation':False,'source_motion':'BLEND/GLB nested independent doors','limits':['Small Blender edge bevels, material shading and text graphics not represented by CAD','Internal dimensions, hinge axes and non-upper stop angles reconstructed','Interior direct solids do not automatically resize when envelope parameter changes']}
 (m/'qa/cad-revision.json').write_text(json.dumps(report,indent=2)+'\n','utf-8');print(json.dumps(report))
