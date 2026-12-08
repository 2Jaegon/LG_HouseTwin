"""New local CAD documents only. API cm, displayed/recipe mm. Export actual OBJ in mm."""
from pathlib import Path
import json,hashlib
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens'
def run(context):
 app=adsk.core.Application.get();previous=app.activeDocument;done=[]
 groups=json.loads((R/'docs/ovens-b2b/groups.json').read_text('utf8'))
 for g in groups:
  if globals().get('GROUPS') and g['id'] not in GROUPS:continue
  f=M/'groups'/g['id'];r=json.loads((f/'recipe.json').read_text('utf8'));dest=f/'source';dest.mkdir(parents=True,exist_ok=True);qa=f/'qa';qa.mkdir(exist_ok=True)
  doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_Oven_'+g['id'];d=adsk.fusion.Design.cast(app.activeProduct);d.designType=adsk.fusion.DesignTypes.ParametricDesignType;d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;root=d.rootComponent
  for k,v in zip(['official_W','official_H','official_D'],r['official_mm']):d.userParameters.add(k,adsk.core.ValueInput.createByString(str(v)+' mm'),'mm','Official envelope metadata; recipe rebuild drives reconstructed solids')
  temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create;actual={}
  for key in dict.fromkeys(p['parent'] for p in r['parts']):
   c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=key;bf=c.features.baseFeatures.add();bf.startEdit()
   for p in [x for x in r['parts'] if x['parent']==key]:
    lo,hi=p['lo'],p['hi'];ob=adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]);b=c.bRepBodies.add(temp.createBox(ob),bf);b.name=p['name'];b.attributes.add('HouseTwin','evidence','official envelope; photo-derived details')
    bb=b.preciseBoundingBox;actual[p['name']]={'lo':[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10],'hi':[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10]}
   bf.finishEdit()
  for p in r['parts']:assert max(abs(a-b) for k in ['lo','hi'] for a,b in zip(p[k],actual[p['name']][k]))<.001
  for name,plane,offset in [('Support',root.xYConstructionPlane,0),('Front',root.xZConstructionPlane,-r['front_mm']/10)]:
   inp=root.constructionPlanes.createInput();inp.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(inp);cp.name='Datum_'+name;cp.isLightBulbOn=False
  root.attributes.add('HouseTwin','skus',','.join(g['skus']));root.attributes.add('HouseTwin','mechanism','PREVIEW ONLY: unverified hinge, maximum angle, translation')
  ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(dest/(g['id']+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(dest/(g['id']+'.step'))));obj=ex.createOBJExportOptions(root,str(dest/(g['id']+'-mm.obj')));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;obj.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(obj)
  app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1000,800);doc.close(False)
  app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(dest/(g['id']+'.f3d'))));check=app.activeDocument;cd=adsk.fusion.Design.cast(app.activeProduct);assert cd.rootComponent.attributes.itemByName('HouseTwin','skus').value==','.join(g['skus']);n=cd.rootComponent.allOccurrences.count;check.close(False)
  report=dict(group=g['id'],parts=len(actual),parts_bounds_mm=actual,source_unit='API cm / OBJ mm',reopened=True,reopened_component_count=n,existing_documents_untouched=True,cloud_saved=False,physical_geometry_certified=False,files={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in dest.iterdir() if p.is_file()})
  (qa/'fusion.json').write_text(json.dumps(report,indent=2),'utf8');done.append(g['id'])
 if previous:previous.activate()
 print(json.dumps({'fusion_groups_completed':done}))
