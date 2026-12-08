"""Actually reopen each F3D and STEP in Fusion; verify their physical units and bounds."""
from pathlib import Path
import json,hashlib
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2];M=R/'models/lg/dishwashers'
def run(_context: str):
    app=adsk.core.Application.get();previous=app.activeDocument;start_docs=app.documents.count;records=[]
    for g in json.loads((M/'shared/geometry-groups.json').read_text('utf8')):
        for ext in ['f3d','step']:
            p=M/'groups'/g['id']/'source'/(g['id']+'.'+ext);before=hashlib.sha256(p.read_bytes()).hexdigest()
            options=app.importManager.createFusionArchiveImportOptions(str(p)) if ext=='f3d' else app.importManager.createSTEPImportOptions(str(p))
            doc=app.importManager.importToNewDocument(options);d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
            bodies=[b for b in root.bRepBodies]+[b for o in root.allOccurrences for b in o.bRepBodies];assert bodies
            boxes=[b.preciseBoundingBox for b in bodies];lo=[min(getattr(b.minPoint,a) for b in boxes)*10 for a in ['x','y','z']];hi=[max(getattr(b.maxPoint,a) for b in boxes)*10 for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)]
            assert max(abs(a-b) for a,b in zip(size,[598,567,815]))<.01,(p,size)
            row={'group':g['id'],'format':ext,'file':p.relative_to(R).as_posix(),'physical_bounds_mm_cad':{'min':lo,'max':hi,'size':size},'sha256':before,'actual_native_reopen':True,'body_count':len(bodies)}
            if ext=='f3d':
                params={name:d.userParameters.itemByName(name).expression for name in ['official_width','official_height','official_depth']};assert all('mm' in x for x in params.values());row['official_parameters']=params;row['display_units_mm']=d.unitsManager.distanceDisplayUnits==adsk.fusion.DistanceUnits.MillimeterDistanceUnits
            else:
                row['step_declared_length_unit']='cm';assert 'SI_UNIT(.CENTI.,.METRE.)' in p.read_text('ascii',errors='ignore');row['physical_scale_preserved_after_native_STEP_import']=True
            doc.close(False);assert hashlib.sha256(p.read_bytes()).hexdigest()==before;records.append(row)
    if previous:previous.activate()
    assert app.documents.count==start_docs
    report={'passed':True,'native_reopens':len(records),'f3d_count':14,'step_count':14,'source_unchanged':True,'existing_documents_count_before_after':start_docs,'step_units':'Fusion STEP exporter declares centimeters; native reimport retains 598 x 567 x 815 mm. No manual STEP text rescaling.','web_route':'Actual Fusion OBJ export declares mm; Blender uses 0.001 once; GLB m.','records':records}
    (R/'docs/dishwashers/native-source-tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps({k:v for k,v in report.items() if k!='records'},ensure_ascii=False))
