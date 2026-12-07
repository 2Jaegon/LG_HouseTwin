"""Run in Fusion, on imported temporary task documents only."""
from pathlib import Path
import adsk.core,adsk.fusion,json
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
def run(_context: str):
    app=adsk.core.Application.get();previous=app.activeDocument;rows=[]
    commerce_only=isinstance(_context,dict) and _context.get('commerce_only')
    for gid in (['LW-FG24EN','LD-RG20GN-820'] if commerce_only else ['LW-FX25','LD-RD20ENER-824']):
        for extension in ['f3d','step']:
            path=M/'groups'/gid/'source'/(gid+'.'+extension);im=app.importManager;opt=im.createFusionArchiveImportOptions(str(path)) if extension=='f3d' else im.createSTEPImportOptions(str(path));assert im.importToNewDocument(opt);doc=app.activeDocument;d=adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'));root=d.rootComponent
            if extension=='f3d':
                assert root.attributes.itemByName('HouseTwin','geometry_group').value==gid
                p=d.userParameters.itemByName('official_width');old=p.expression;p.expression='701 mm';assert abs(p.value-70.1)<1e-6;p.expression=old
            # Imported STEP may keep every body within a component occurrence.
            bodies=list(root.bRepBodies)+[b for o in root.allOccurrences for b in o.bRepBodies];assert bodies
            boxes=[b.preciseBoundingBox for b in bodies];lo=[min(getattr(b.minPoint,a)*10 for b in boxes) for a in ['x','y','z']];hi=[max(getattr(b.maxPoint,a)*10 for b in boxes) for a in ['x','y','z']];size=[b-a for a,b in zip(lo,hi)];expected=[700,830 if gid.startswith('LW') else 820 if commerce_only else 824,990];assert max(abs(a-b) for a,b in zip(size,expected))<(1 if commerce_only else .1)
            rows.append({'group':gid,'format':extension,'reopened':True,'body_count':len(bodies),'size_mm':size,'parameter_edit_restore':extension=='f3d','parameter_drives_solids':False});doc.close(False)
    previous.activate();out=R/('docs/laundry/native-verification-commerce.json' if commerce_only else 'docs/laundry/native-verification.json');out.write_text(json.dumps({'checks':rows,'pipeline_tolerance_mm':1,'manufacturer_tolerance':False} if commerce_only else rows,indent=2),'utf8');print(json.dumps(rows))
