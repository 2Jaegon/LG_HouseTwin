"""Create only four new repository-owned CAD documents; existing Fusion work is untouched."""
from pathlib import Path
import json,hashlib,traceback,time
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];D=R/'docs/modeling/integrated-panel-20261209'
ONLY_MODELS=globals().get('ONLY_MODELS',None)
def write(p,v):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def run(context):
 app=adsk.core.Application.get();initial={d.name for d in app.documents};jobs=[]
 for model,category in [('M272PR34BL','refrigerators'),('M272PR34BR','refrigerators'),('RSK221JVPL','kimchi-refrigerators'),('RSK221JVPR','kimchi-refrigerators')]:
  if ONLY_MODELS and model not in ONLY_MODELS:continue
  m=R/'models/lg'/category/model;spec=json.loads((m/'metadata/integrated-source.json').read_text('utf8'));parts=[p for p in spec['parts']if p['role']=='appliance'];doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_Integrated_'+model+'_v1';design=adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'));root=design.rootComponent;tm=adsk.fusion.TemporaryBRepManager.get();groups={}
  for key,value in zip(['official_width','official_height','official_depth'],spec['nominal_whd_mm']):design.userParameters.add(key,adsk.core.ValueInput.createByReal(value/10),'mm','Official product envelope; existing solids are editable BREP and do not automatically rescale when this reference parameter changes')
  for name in sorted({p['parent']or'fixed_body'for p in parts}):
   occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());occ.component.name=name;groups[name]=occ.component
  for name,comp in groups.items():
   bf=comp.features.baseFeatures.add();bf.name='Editable_'+name;assert bf.startEdit()
   for p in parts:
    if(p['parent']or'fixed_body')!=name:continue
    lo,hi=p['lo'],p['hi'];obb=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(*[(a+b)/20 for a,b in zip(lo,hi)]),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]);body=comp.bRepBodies.add(tm.createBox(obb),bf);body.name=p['id'];body.attributes.add('HouseTwin','source_scope',json.dumps(p))
   assert bf.finishEdit()
  root.attributes.add('HouseTwin','physical_installation','needs_verification');root.attributes.add('HouseTwin','CAD_scope','Closed editable appliance solids only; PBR, animation and separate customer-panel examples are in BLEND/GLB');folder=m/'source/v1';folder.mkdir(parents=True,exist_ok=True);f3d=folder/(model+'-v1.f3d');step=folder/(model+'-v1.step');ex=design.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(f3d)));assert ex.execute(ex.createSTEPExportOptions(str(step)))
  # Reopen actual saved archive and edit/revert one BREP body without saving.
  reopened=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(f3d)));reopened.activate();rd=adsk.fusion.Design.cast(reopened.products.itemByProductType('DesignProductType'))
  for attempt in range(80):
   adsk.doEvents();rd.computeAll()
   if sum(o.component.bRepBodies.count for o in rd.rootComponent.allOccurrences)>=len(parts):break
   time.sleep(.1)
  bb=rd.rootComponent.boundingBox;whd=[(bb.maxPoint.x-bb.minPoint.x)*10,(bb.maxPoint.z-bb.minPoint.z)*10,(bb.maxPoint.y-bb.minPoint.y)*10];assert all(abs(a-b)<.1 for a,b in zip(whd,spec['nominal_whd_mm'])),(model,whd)
  comp=next(o.component for o in rd.rootComponent.allOccurrences if o.component.bRepBodies.count);body=comp.bRepBodies.item(0);before=body.boundingBox.minPoint.x;items=adsk.core.ObjectCollection.create();items.add(body);tr=adsk.core.Matrix3D.create();tr.translation=adsk.core.Vector3D.create(.01,0,0);feature=comp.features.moveFeatures.add(comp.features.moveFeatures.createInput(items,tr));assert abs(body.boundingBox.minPoint.x-before-.01)<1e-6;assert feature.deleteMe();assert abs(body.boundingBox.minPoint.x-before)<1e-6
  report=dict(model=model,actual_tool='Autodesk Fusion',body_count=len(parts),new_document_only=True,existing_documents_not_closed=True,actual_F3D_export=True,actual_STEP_export=True,reopened_F3D=True,body_edit_revert=True,reopened_nominal_whd_mm=whd,files=[dict(path=p.relative_to(m).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest(),bytes=p.stat().st_size)for p in[f3d,step]],physical_installation='needs_verification',scope='Closed BREP body boxes share the BLEND source specification; fine bevel/PBR/rig and cabinet-panel examples authored in Blender');write(m/'qa/fusion-source.json',report);jobs.append(report);write(D/'fusion-execution.json',dict(date='2026-12-09',models=jobs,existing_document_names_not_recorded=True));print('INTEGRATED_FUSION_SAVED',model,len(parts))
 return jobs
