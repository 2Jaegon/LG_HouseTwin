"""Run inside Fusion. Creates missing preview CAD only; existing docs untouched.
Preparation != successful CAD generation. Each export is checked and logged.
"""
import json,math
from pathlib import Path
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def run(context):
 app=adsk.core.Application.get();previous=app.activeDocument;completed=[]
 recipes=sorted(M.glob('*/source/cad-recipe.json'))
 if context:recipes=[p for p in recipes if p.parent.parent.name in context]
 for path in recipes:
  recipe=json.loads(path.read_text('utf8'));sku=recipe['sku'];folder=path.parent
  if (folder/(sku+'.f3d')).exists() or (folder/(sku+'.step')).exists():
   raise RuntimeError('Refusing overwrite of existing CAD: '+sku)
  reuse=recipe['reuse_candidate_sku']
  if reuse:
   options=app.importManager.createFusionArchiveImportOptions(str(M/reuse/'source'/(reuse+'.f3d')))
   doc=app.importManager.importToNewDocument(options)
  else:doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
  assert doc;doc.name='HouseTwin_Water_'+sku
  d=adsk.fusion.Design.cast(app.activeProduct);assert d;root=d.rootComponent
  d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
  temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
  for part in recipe['parts']:
   c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=part['name']
   feature=c.features.baseFeatures.add();feature.startEdit()
   cx,cy,cz=part['center_xyz_mm'];w,depth,h=part['size_xyz_mm'];angle=math.radians(part.get('tilt_x_deg',0))
   ob=adsk.core.OrientedBoundingBox3D.create(P(cx/10,cy/10,cz/10),V(1,0,0),V(0,math.cos(angle),math.sin(angle)),w/10,depth/10,h/10)
   solid=temp.createBox(ob)
   if part.get('kind')=='capsule':
    span=depth-w;assert span>=0
    if span>0:
     ob=adsk.core.OrientedBoundingBox3D.create(P(cx/10,cy/10,cz/10),V(1,0,0),V(0,1,0),w/10,span/10,h/10);solid=temp.createBox(ob)
    for i,y in enumerate([cy-span/2,cy+span/2]):
     end=temp.createCylinderOrCone(P(cx/10,y/10,(cz-h/2)/10),w/20,P(cx/10,y/10,(cz+h/2)/10),w/20)
     if span==0:solid=end;break
     assert temp.booleanOperation(solid,end,adsk.fusion.BooleanTypes.UnionBooleanType)
   body=c.bRepBodies.add(solid,feature);body.name=part['name'];feature.finishEdit()
   body.attributes.add('HouseTwin','assembly',part['assembly'] or 'FixedAssembly')
   body.attributes.add('HouseTwin','detail_verified','false')
   # Edge radius remains a Blender visual modifier, not a fabricated CAD datum.
  old=root.attributes.itemByName('HouseTwin','sku')
  if old:old.deleteMe()
  root.attributes.add('HouseTwin','sku',sku);root.attributes.add('HouseTwin','status','PREVIEW_UNVERIFIED')
  assert root.allOccurrences.count>0
  ex=d.exportManager
  for options in [ex.createFusionArchiveExportOptions(str(folder/(sku+'.f3d'))),ex.createSTEPExportOptions(str(folder/(sku+'.step')))]:assert ex.execute(options)
  obj=ex.createOBJExportOptions(root,str(folder/(sku+'-mm.obj')));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;assert ex.execute(obj)
  for suffix in ['.f3d','.step','-mm.obj']:assert (folder/(sku+suffix)).stat().st_size>0
  bounds=root.boundingBox
  result=dict(sku=sku,components=root.allOccurrences.count,reuse_candidate=reuse,appearance_verified=False,bounds_xyz_mm=[(getattr(bounds.maxPoint,k)-getattr(bounds.minPoint,k))*10 for k in ['x','y','z']],native_cad_generated=True)
  completed.append(result)
  (folder/'fusion-build-result.json').write_text(json.dumps(result,indent=2),'utf8')
  (M/'shared/fusion-expansion-build.json').write_text(json.dumps(dict(completed=[json.loads(p.read_text('utf8')) for p in M.glob('*/source/fusion-build-result.json')],existing_documents_modified=False),indent=2),'utf8')
  doc.close(False)
 if previous:previous.activate()
 print(json.dumps(dict(completed=len(completed),appearance_verified=False)))
