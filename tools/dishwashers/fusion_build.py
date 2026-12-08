"""Run only inside Fusion. New local documents, no cloud writes or existing doc edits."""
from pathlib import Path
import json,hashlib,time
import adsk.core,adsk.fusion
R=Path(__file__).resolve().parents[2]
M=R/'models/lg/dishwashers'

def run(_context: str):
    app=adsk.core.Application.get();previous=app.activeDocument
    groups=json.loads((M/'shared/geometry-groups.json').read_text('utf8'))
    wanted=globals().get('GROUPS',None);done=[]
    for g in groups:
        if wanted and g['id'] not in wanted:continue
        folder=M/'groups'/g['id'];r=json.loads((folder/'recipe.json').read_text('utf8'))
        dest=folder/'source';dest.mkdir(parents=True,exist_ok=True);qa=folder/'qa';qa.mkdir(exist_ok=True)
        doc=app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType);doc.name='HouseTwin_Dishwasher_'+g['id']
        d=adsk.fusion.Design.cast(app.activeProduct);d.designType=adsk.fusion.DesignTypes.ParametricDesignType;d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        root=d.rootComponent;V=adsk.core.ValueInput.createByString
        for name,value in [('official_width',598),('official_height',815),('official_depth',567)]:d.userParameters.add(name,V(str(value)+' mm'),'mm','LG exact SKU official envelope. Base geometry is rebuilt by recipe.py, not driven by this metadata parameter.')
        for name,value in [('preview_hinge_height',r['pivot_mm'][2]),('preview_hinge_front',-r['pivot_mm'][1])]:d.userParameters.add(name,V(str(value)+' mm'),'mm','VISUALIZATION ESTIMATE ONLY; not installation certification')
        temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;Vec=adsk.core.Vector3D.create
        for key in dict.fromkeys(p['parent'] for p in r['parts']):
            occ=root.occurrences.addNewComponent(adsk.core.Matrix3D.create());comp=occ.component;comp.name='Assembly_'+key
            bf=comp.features.baseFeatures.add();bf.name=key+'_recipe_solids';bf.startEdit()
            for p in [x for x in r['parts'] if x['parent']==key]:
                lo,hi=p['lo'],p['hi'];center=P(*[(a+b)/20 for a,b in zip(lo,hi)])
                ob=adsk.core.OrientedBoundingBox3D.create(center,Vec(1,0,0),Vec(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)])
                b=comp.bRepBodies.add(temp.createBox(ob),bf);b.name=p['name'];b.attributes.add('HouseTwin','evidence','visualization_estimate');b.attributes.add('HouseTwin','material',p['material'])
            bf.finishEdit()
        for name,plane,offset in [('Floor',root.xYConstructionPlane,0),('Front',root.xZConstructionPlane,28.35)]:
            inp=root.constructionPlanes.createInput();inp.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(inp);cp.name='Datum_'+name;cp.isLightBulbOn=False
        root.attributes.add('HouseTwin','recipe','groups/'+g['id']+'/recipe.json');root.attributes.add('HouseTwin','hardware_equivalence','not verified');root.attributes.add('HouseTwin','catalog_skus',','.join(g['skus']))
        def bounds():
            result={}
            for o in root.allOccurrences:
                for b in o.bRepBodies:
                    bb=b.preciseBoundingBox;result[b.name]={'lo':[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10],'hi':[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10]}
            return result
        actual=bounds();assert len(actual)==len(r['parts'])
        for p in r['parts']:
            assert max(abs(x-y) for k in ['lo','hi'] for x,y in zip(actual[p['name']][k],p[k]))<.001,p['name']
        lo=[min(b['lo'][i] for b in actual.values()) for i in range(3)];hi=[max(b['hi'][i] for b in actual.values()) for i in range(3)]
        assert all(abs(x-y)<.001 for x,y in zip([b-a for a,b in zip(lo,hi)],[598,567,815]))
        ex=d.exportManager
        assert ex.execute(ex.createFusionArchiveExportOptions(str(dest/(g['id']+'.f3d'))))
        assert ex.execute(ex.createSTEPExportOptions(str(dest/(g['id']+'.step'))))
        obj=ex.createOBJExportOptions(root,str(dest/(g['id']+'-mm.obj')));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;obj.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(obj)
        app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1200,1000)
        report={'group':g['id'],'skus':g['skus'],'fusion_version':app.version,'parts':len(actual),'bounds_mm_cad':{'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]},'parts_bounds_mm':actual,'parameter_recorded':True,'parametric_envelope_drives_base_solids':False,'source_method':'editable base solids; rebuild recipe for envelope changes','cloud_save':False,'reopened_verified':False}
        doc.close(False)
        app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(dest/(g['id']+'.f3d'))));checkdoc=app.activeDocument;check=adsk.fusion.Design.cast(app.activeProduct)
        assert check.rootComponent.attributes.itemByName('HouseTwin','catalog_skus').value==','.join(g['skus'])
        report['reopened_verified']=True;report['reopened_component_count']=check.rootComponent.occurrences.count
        checkdoc.close(False)
        report['files']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in dest.iterdir() if p.is_file() and p.suffix in ['.f3d','.step','.obj','.mtl']}
        (qa/'fusion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');done.append(g['id'])
        (R/'tmp/dishwasher-fusion-progress.json').write_text(json.dumps(done),'utf8')
    if previous:previous.activate()
    print(json.dumps({'completed':done,'created_saved_reopened':len(done),'existing_documents_untouched':True}))
