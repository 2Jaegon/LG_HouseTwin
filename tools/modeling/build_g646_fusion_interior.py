"""Continue editable exterior F3D with shared reconstructed interior solids.
Nominal exterior remains parametric; interior solids are grouped editable base
features. Sub-millimeter Blender bevels, shading and animation stay Blender-only.
"""
import adsk.core,adsk.fusion,json,sys
from pathlib import Path

def run(_context: str):
 repo=Path(__file__).resolve().parents[2]; sys.path.insert(0,str(repo/'tools/modeling'))
 from g646_parts import PARTS,CAVITIES,DOORS,DRAWERS
 model=repo/'models/lg/refrigerators/G646GBB341.AKOR'
 app=adsk.core.Application.get()
 app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(model/'source/v2/G646GBB341-v2.f3d')))
 d=adsk.fusion.Design.cast(app.activeProduct); root=d.rootComponent
 body_comp=next(o.component for o in root.allOccurrences if o.component.name=='BodyCase')
 for i,(lo,hi) in enumerate(CAVITIES):
  inp=body_comp.constructionPlanes.createInput(); inp.setByOffset(body_comp.xYConstructionPlane,adsk.core.ValueInput.createByReal(lo[2]/10))
  plane=body_comp.constructionPlanes.add(inp)
  sk=body_comp.sketches.add(plane); sk.name=f'v2_compartment_{i}_profile'
  sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(lo[0]/10,lo[1]/10,0),adsk.core.Point3D.create(hi[0]/10,hi[1]/10,0))
  ext=body_comp.features.extrudeFeatures.createInput(sk.profiles.item(0),adsk.fusion.FeatureOperations.CutFeatureOperation)
  ext.setDistanceExtent(False,adsk.core.ValueInput.createByReal((hi[2]-lo[2])/10)); ext.participantBodies=list(body_comp.bRepBodies)
  body_comp.features.extrudeFeatures.add(ext).name=f'v2_open_compartment_{i}'
  plane.isLightBulbOn=False; sk.isVisible=False
 groups={}
 for name in ['interior_fixed']+list(DOORS)+list(DRAWERS)+['mullion_fold']:
  occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()); occ.component.name=name
  occ.component.attributes.add('LG_HouseTwin','part_id',name); groups[name]=occ
  if name in DOORS: occ.component.attributes.add('LG_HouseTwin','pivot_reconstruction_mm',json.dumps(DOORS[name]))
 # Group the retained door frame/panel components into independent assemblies.
 for id,desc in DOORS.items():
  for o in list(root.occurrences):
   if o.component.name in desc['baseline']: o.moveToComponent(groups[id])
 for b in list(root.bRepBodies):
  if b.name=='knockon_glass': b.moveToComponent(groups['door_upper_right'])
 groups['mullion_fold']=groups['mullion_fold'].moveToComponent(groups['door_upper_left'])
 tm=adsk.fusion.TemporaryBRepManager.get()
 for group,occ in groups.items():
  parts=[p for p in PARTS if (p['parent'] or 'interior_fixed')==group]
  if not parts: continue
  comp=occ.component; bf=comp.features.baseFeatures.add(); bf.name='v2_'+group+'_editable_solids'; bf.startEdit()
  for p in parts:
   lo,hi=p['lo'],p['hi']; center=adsk.core.Point3D.create(*[(a+b)/20 for a,b in zip(lo,hi)])
   ob=adsk.core.OrientedBoundingBox3D.create(center,adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)])
   body=comp.bRepBodies.add(tm.createBox(ob),bf); body.name=p['id']
   body.attributes.add('LG_HouseTwin','reconstruction',json.dumps(p))
  bf.finishEdit()
 ex=d.exportManager; out=model/'source/v2'
 assert ex.execute(ex.createFusionArchiveExportOptions(str(out/'G646GBB341-v2.f3d')))
 assert ex.execute(ex.createSTEPExportOptions(str(out/'G646GBB341-v2.step')))
 result={'new_interior_solids':len(PARTS),'timeline_count':d.timeline.count,'interior_editing':'Named direct BRep solids in grouped base features','retained_exterior':'Parametric b36 dimensions and revised door split/aperture','blender_only':['Bevel approximation','Materials','Door and drawer animation clips'],'mechanism':'Not a physically validated Zero Clearance hinge','groups':list(groups)}
 (model/'qa/fusion-interior-check.json').write_text(json.dumps(result,indent=2)+'\n','utf-8')
 print('FUSION_INTERIOR_SAVED',json.dumps(result))
