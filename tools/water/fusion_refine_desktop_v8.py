"""Targeted corrections to existing archives; no regeneration of other SKUs."""
import adsk.core,adsk.fusion,json,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers'
def run(_context: str):
    app=adsk.core.Application.get();previous=app.activeDocument
    for sku in ['WS511SH','WD522MC']:
        folder=M/sku/'source'
        if sku=='WD522MC':
            backup=folder/'before-v8';assert not backup.exists();backup.mkdir()
            for p in folder.iterdir():
                if p.is_file():shutil.copy2(p,backup/p.name)
            shutil.copy2(M/sku/'web'/(sku+'.glb'),backup/(sku+'.glb'))
        doc=app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(folder/(sku+'.f3d'))));d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent
        target='StatusIndicator' if sku=='WS511SH' else 'DeskNozzleStem'
        removed=0
        for occurrence in list(root.occurrences):
            if occurrence.component.name.startswith(target):assert occurrence.deleteMe();removed+=1
        assert removed==(3 if sku=='WS511SH' else 1),removed
        if sku=='WD522MC':
            c=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()).component;c.name='DeskNozzleHousing'
            feature=c.features.baseFeatures.add();feature.startEdit()
            box=adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create(0,-19,26.6),adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),6,5.2,6)
            body=c.bRepBodies.add(adsk.fusion.TemporaryBRepManager.get().createBox(box),feature);body.name='DeskNozzleHousing';feature.finishEdit()
            body.attributes.add('HouseTwin','assembly','DesktopOutletPivot');body.attributes.add('HouseTwin','detail_verified','false')
            evidence=dict(source_url='https://static.lge.co.kr/kr/images/water-purifiers/md10822828/gallery/medium03.jpg',change='Replace thin stem with wide rectangular moving outlet housing',size_xyz_mm=[60,52,60],dimension_status='photo-estimated width/height; depth unverified',use_for_installation=False)
            (folder/'revision-v8.json').write_text(json.dumps(evidence,indent=2),'utf8')
        else:
            recipe=json.loads((folder/'cad-recipe.json').read_text('utf8'));recipe['parts']=[p for p in recipe['parts'] if not p['name'].startswith('StatusIndicator')]
            recipe['revision_v8']['changes'].append('Remove fabricated raised status markers; replace with printed texture')
            (folder/'cad-recipe.json').write_text(json.dumps(recipe,indent=2),'utf8')
        d.computeAll();adsk.doEvents();ex=d.exportManager
        assert ex.execute(ex.createFusionArchiveExportOptions(str(folder/(sku+'.f3d'))))
        assert ex.execute(ex.createSTEPExportOptions(str(folder/(sku+'.step'))));doc.close(False)
        checks=[]
        for ext in ['f3d','step']:
            path=str(folder/(sku+'.'+ext));opt=app.importManager.createFusionArchiveImportOptions(path) if ext=='f3d' else app.importManager.createSTEPImportOptions(path)
            check=app.importManager.importToNewDocument(opt);design=adsk.fusion.Design.cast(app.activeProduct);design.computeAll();adsk.doEvents()
            boxes=[b.boundingBox for c in design.allComponents for b in c.bRepBodies]
            sizes=[(max(getattr(b.maxPoint,k) for b in boxes)-min(getattr(b.minPoint,k) for b in boxes))*10 for k in 'xyz']
            assert all(abs(a-b)<.3 for a,b in zip(sizes,[260,467,1158] if sku=='WS511SH' else [132,451.2,363])),sizes
            checks.append(dict(format=ext,bounds_xyz_mm=sizes,bodies=len(boxes),method='reopened BRep union'))
            if ext=='step':
                obj=design.exportManager.createOBJExportOptions(design.rootComponent,str(folder/(sku+'-mm.obj')));obj.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;assert design.exportManager.execute(obj)
            check.close(False)
        (M/sku/'qa/native-reopen-v8.json').write_text(json.dumps(checks,indent=2),'utf8')
        print(sku,checks)
    if previous:previous.activate()
