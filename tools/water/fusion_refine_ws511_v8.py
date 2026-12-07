"""Amend the existing WS511SH archive; photo estimates are never install datums."""
import json, shutil
from pathlib import Path
import adsk.core, adsk.fusion
R=Path(__file__).resolve().parents[2]
F=R/'models/lg/water-purifiers/WS511SH'

def run(_context: str):
    app=adsk.core.Application.get(); previous=app.activeDocument
    folder=F/'source'; backup=folder/'before-v8'
    assert not backup.exists(), 'Already amended; review before repeating'
    backup.mkdir()
    for p in folder.iterdir():
        if p.is_file(): shutil.copy2(p,backup/p.name)
    shutil.copy2(F/'web/WS511SH.glb',backup/'WS511SH.glb')
    recipe=json.loads((folder/'cad-recipe.json').read_text('utf8'))
    doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(folder/'WS511SH.f3d')))
    design=adsk.fusion.Design.cast(app.activeProduct); root=design.rootComponent
    # Preserve cabinet, riser, outlet and assemblies. Replace only the narrow lever solids.
    for occurrence in list(root.occurrences):
        if occurrence.component.name.startswith('Lever'): assert occurrence.deleteMe()
    parts=[]; lever_index=0
    for part in recipe['parts']:
        if part['name']=='DispensingRecess': part['material_role']='nozzle_metal'
        if part['name']=='Tray': part['material_role']='sku_finish'
        if part['name']=='Lever':
            part['name']='DispenseLever'+str(lever_index); lever_index+=1
            part['size_xyz_mm']=[52,12,86]
            part['center_xyz_mm'][2]=945
            part['material_role']='nozzle_metal'
            part['edge_radius_preview_mm']=5
            parts.append(part)
    # Visible vertical fluting, estimated pitch from official front photo.
    for i in range(39):
        part=dict(name='RecessFlute%02d'%i,size_xyz_mm=[2,2,263],center_xyz_mm=[-114+i*6,-95,884.5],assembly='FixedAssembly',material_role='nozzle_metal',edge_radius_preview_mm=.7,detail_verified=False)
        recipe['parts'].append(part); parts.append(part)
    manager=adsk.fusion.TemporaryBRepManager.get()
    for part in parts:
        c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name=part['name']
        feature=c.features.baseFeatures.add();feature.startEdit()
        x,y,z=part['center_xyz_mm'];w,d,h=part['size_xyz_mm']
        box=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(x/10,y/10,z/10),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),w/10,d/10,h/10)
        body=c.bRepBodies.add(manager.createBox(box),feature);body.name=part['name'];feature.finishEdit()
        body.attributes.add('HouseTwin','detail_verified','false')
        body.attributes.add('HouseTwin','assembly','FixedAssembly')
    recipe['revision_v8']=dict(source_url='https://static.lge.co.kr/kr/images/water-purifiers/md10646834/gallery/medium01.jpg',changes=['silver fluted recess','wider lower levers','light tray'],detail_dimensions='photo estimates, not official installation dimensions',not_scored=True)
    ex=design.exportManager
    assert ex.execute(ex.createFusionArchiveExportOptions(str(folder/'WS511SH.f3d')))
    assert ex.execute(ex.createSTEPExportOptions(str(folder/'WS511SH.step')))
    obj=ex.createOBJExportOptions(root,str(folder/'WS511SH-mm.obj'));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;assert ex.execute(obj)
    (folder/'cad-recipe.json').write_text(json.dumps(recipe,ensure_ascii=False,indent=2),'utf8')
    b=root.boundingBox
    result=dict(sku='WS511SH',components=root.allOccurrences.count,appearance_verified=False,bounds_xyz_mm=[(getattr(b.maxPoint,k)-getattr(b.minPoint,k))*10 for k in 'xyz'],native_cad_generated=True,revision='v8',existing_archive_reused=True)
    (folder/'fusion-build-result.json').write_text(json.dumps(result,indent=2),'utf8')
    doc.close(False)
    # Reopen both exported native formats, independently of the active in-memory design.
    reopened=[]
    for ext in ['f3d','step']:
        path=str(folder/('WS511SH.'+ext))
        options=app.importManager.createFusionArchiveImportOptions(path) if ext=='f3d' else app.importManager.createSTEPImportOptions(path)
        check=app.importManager.importToNewDocument(options);d=adsk.fusion.Design.cast(app.activeProduct)
        bb=d.rootComponent.boundingBox
        reopened.append(dict(format=ext,components=d.rootComponent.allOccurrences.count,bounds_xyz_mm=[(getattr(bb.maxPoint,k)-getattr(bb.minPoint,k))*10 for k in 'xyz']))
        check.close(False)
    (F/'qa/native-reopen-v8.json').write_text(json.dumps(reopened,indent=2),'utf8')
    if previous:previous.activate()
    print(json.dumps(result))
