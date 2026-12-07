"""R6 steam dryer family: top fill cover and rear inlet, never modify R5 originals."""
from pathlib import Path
import json,hashlib,adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';BASE='LD-RD20ENER-824';GROUP='LD-RD25-Steam-824-r6'
def run(_context: str):
 app=adsk.core.Application.get();previous=app.activeDocument;source=M/'groups'/BASE/'source'/(BASE+'.f3d');assert source.is_file()
 app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(source)));doc=app.activeDocument;doc.name='HouseTwin_'+GROUP;d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
 before={b.name for b in root.bRepBodies};report=json.loads((M/'groups'/BASE/'qa/fusion.json').read_text('utf8'));temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create;feature=root.features.baseFeatures.add();feature.name='RD25_Steam_And_Lower_Service_Hatch_Photo_Estimate';feature.startEdit();parts=[]
 def box(name,lo,hi,mat):
  bb=adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]);body=root.bRepBodies.add(temp.createBox(bb),feature);body.name=name;body.attributes.add('HouseTwin','material',mat);body.attributes.add('HouseTwin','parent','Body');parts.append({'name':name,'material':mat,'parent':'Body'})
 box('R6Steam_TopFillCover',[100,-300,989.8],[320,20,990.05],'charcoal')
 for name,lo,hi in [('Left',[99.8,-300,990.05],[100.3,20,990.1]),('Right',[319.7,-300,990.05],[320.2,20,990.1]),('Front',[100,-300.2,990.05],[320,-299.7,990.1]),('Back',[100,19.7,990.05],[320,20.2,990.1])]:box('R6Steam_CoverSeam_'+name,lo,hi,'grey')
 for name,a,b,radius,mat in [('R6Steam_InletCollar',[-265,350,760],[-265,370,760],12,'grey'),('R6Steam_InletBore',[-265,370,760],[-265,370.1,760],6,'black')]:
  tmp=temp.createCylinderOrCone(P(*[v/10 for v in a]),radius/10,P(*[v/10 for v in b]),radius/10);body=root.bRepBodies.add(tmp,feature);body.name=name;body.attributes.add('HouseTwin','material',mat);body.attributes.add('HouseTwin','parent','Body');parts.append({'name':name,'material':mat,'parent':'Body'})
 front=-824/2+50
 box('R6RD25_HatchPanel',[60,front-.8,30],[300,front-.2,170],'finish')
 for name,lo,hi in [('Left',[58.7,front-1.2,29],[60,front-.8,171]),('Right',[300,front-1.2,29],[301.3,front-.8,171]),('Bottom',[59,front-1.2,28.7],[301,front-.8,30]),('Top',[59,front-1.2,170],[301,front-.8,171.3])]:box('R6RD25_HatchSeam_'+name,lo,hi,'grey')
 feature.finishEdit();folder=M/'groups'/GROUP;out=folder/'source';qa=folder/'qa';out.mkdir(parents=True,exist_ok=True);qa.mkdir(parents=True,exist_ok=True);ex=d.exportManager
 assert ex.execute(ex.createFusionArchiveExportOptions(str(out/(GROUP+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(out/(GROUP+'.step'))));opt=ex.createOBJExportOptions(root,str(out/(GROUP+'-mm.obj')));opt.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;opt.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(opt)
 allparts=[]
 for b in root.bRepBodies:
  bb=b.preciseBoundingBox;allparts.append({'name':b.name,'lo':[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10],'hi':[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10]})
 lo=[min(p['lo'][i] for p in allparts) for i in range(3)];hi=[max(p['hi'][i] for p in allparts) for i in range(3)];size=[b-a for a,b in zip(lo,hi)];assert max(abs(a-b) for a,b in zip(size,[700,824,990]))<1,'Internal CAD pipeline check, not LG tolerance'
 report.update(group=GROUP,sku='RD25 steam family',baseline=str(source),retained_parts=sorted(before),baseline_parts=report['new_parts'],new_parts=parts,parts_bounds_mm=allparts,bounds_mm={'min':lo,'max':hi,'size':size},fusion_version=app.version,reopened=False,appearance_approved=False,physical_motion_verified=False,added_detail_reference='Exact RD25 galleries1/5/8/10 and current64-page manual: steam top fill cover, rear water inlet, lower-right maintenance hatch. Local detail coordinates are visualization estimates, never mechanical hookup points.')
 report['baseline_files']=report.pop('files',{})
 report['files']={f.name:{'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()} for f in out.iterdir() if f.is_file()}
 (qa/'fusion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');app.activeViewport.fit();app.activeViewport.refresh();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1400,1100)
 if previous:previous.activate()
 print(json.dumps({'group':GROUP,'bounds_mm':size,'body_count':len(allparts),'native_files_exported':True,'appearance_approved':False,'installation_approved':False}))
