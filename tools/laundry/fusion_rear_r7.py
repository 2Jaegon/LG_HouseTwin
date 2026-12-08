"""Additive editable rear revision. Existing Fusion documents/files remain intact.

LG figures establish contour classes, not press depths, port coordinates or stock.
Every local dimension below is a display estimate inside the nominal envelope.
"""
from pathlib import Path
import hashlib
import json
import math
import adsk.core
import adsk.fusion

ROOT = Path(__file__).resolve().parents[2]
M = ROOT/'models/lg/laundry'
Q = ROOT/'docs/laundry/rear-r7'


def run(_context: str):
    app = adsk.core.Application.get()
    previous = app.activeDocument
    temp = adsk.fusion.TemporaryBRepManager.get()
    P, V = adsk.core.Point3D.create, adsk.core.Vector3D.create
    configs = json.loads((Q/'native-input.json').read_text(encoding='utf8'))
    if isinstance(_context,dict) and _context.get('groups'):
        configs=[r for r in configs if r['group'] in _context['groups']]
    evidence = {r['sku']: r for r in json.loads((Q/'evidence-agent.json').read_text(encoding='utf8'))['models']}
    reports = []
    for row in configs:
        g = row['group']
        output = M/'groups'/g/'source/r7'
        output.mkdir(parents=True, exist_ok=True)
        receipt = Q/(g+'-fusion.json')
        if receipt.exists() and not (isinstance(_context,dict) and _context.get('refresh_draft')):
            report = json.loads(receipt.read_text(encoding='utf8'))
            assert all(hashlib.sha256((ROOT/f['file']).read_bytes()).hexdigest() == f['sha256'] for f in report['files'])
            reports.append(report)
            continue
        source = ROOT/row['baseline_fusion']
        before = hashlib.sha256(source.read_bytes()).hexdigest()
        app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(source)))
        source_doc = app.activeDocument
        design = adsk.fusion.Design.cast(app.activeProduct)
        source_root = design.rootComponent
        copied = [(b.name, temp.copy(b), {a:b.attributes.itemByName('HouseTwin', a).value
                  for a in ['material','parent'] if b.attributes.itemByName('HouseTwin', a)})
                  for b in source_root.bRepBodies if b.name not in ['RearMotorCover','CabinetBack']]
        back = source_root.bRepBodies.itemByName('CabinetBack').preciseBoundingBox
        old_rear = back.maxPoint.y*10
        top, bottom = back.maxPoint.z*10, back.minPoint.z*10
        half_inner = back.maxPoint.x*10
        dims = row['outer_dimensions_mm']
        w, h, depth = dims['width'], dims['height'], dims['depth']
        profile = evidence[row['sku']]['profile']
        stamp = 6 if profile.startswith('dryer') else 3
        rear = depth/2
        plane = rear-stamp
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        doc.name = 'HouseTwin_R7_Rear_'+g
        d = adsk.fusion.Design.cast(app.activeProduct)
        root = d.rootComponent
        d.unitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        feature = root.features.baseFeatures.add()
        feature.name = 'Rear_Official_Diagram_Display_Revision_R7'
        feature.startEdit()
        names, info = [], {}
        for name, body, attrs in copied:
            root.bRepBodies.add(body, feature)
            names.append(name)
            info[name] = attrs
        new_parts = []
        def box(lo, hi):
            return temp.createBox(adsk.core.OrientedBoundingBox3D.create(
                P(*[(a+b)/20 for a,b in zip(lo,hi)]), V(1,0,0), V(0,1,0),
                *[(b-a)/10 for a,b in zip(lo,hi)]))
        def cyl(x,z,y1,y2,r):
            return temp.createCylinderOrCone(P(x/10,y1/10,z/10),r/10,P(x/10,y2/10,z/10),r/10)
        def add(name, body, material='R7Panel'):
            assert name.startswith('R7Rear')
            root.bRepBodies.add(body, feature)
            names.append(name)
            info[name] = {'material':material,'parent':'Body'}
            new_parts.append({'name':name,'material':material,'parent':'Body','display_coordinates_only':True})
        def rounded(x,z,width,height,r,y1,y2):
            b = box([x-width/2+r,y1,z-height/2],[x+width/2-r,y2,z+height/2])
            assert temp.booleanOperation(b,box([x-width/2,y1,z-height/2+r],[x+width/2,y2,z+height/2-r]),adsk.fusion.BooleanTypes.UnionBooleanType)
            for xx in [x-width/2+r,x+width/2-r]:
                for zz in [z-height/2+r,z+height/2-r]:
                    assert temp.booleanOperation(b,cyl(xx,zz,y1,y2,r),adsk.fusion.BooleanTypes.UnionBooleanType)
            return b
        def rounded_ring(name,x,z,width,height,r,y1,y2,thickness=3,material='R7Shadow'):
            b=rounded(x,z,width,height,r,y1,y2)
            assert temp.booleanOperation(b,rounded(x,z,width-2*thickness,height-2*thickness,r-thickness,y1-1,y2+1),adsk.fusion.BooleanTypes.DifferenceBooleanType)
            add(name,b,material)
        def ring(name,x,z,r,y1,y2,thickness=3):
            b=cyl(x,z,y1,y2,r)
            assert temp.booleanOperation(b,cyl(x,z,y1-1,y2+1,r-thickness),adsk.fusion.BooleanTypes.DifferenceBooleanType)
            add(name,b,'R7Panel')
        # Replace the detached slab with a continuous rear casing. Its location
        # is an envelope visualisation, not a measured manufacturer rear datum.
        for side in [-1,1]:
            add('R7RearSideClosure_'+str(side),box([-w/2 if side<0 else half_inner,old_rear-1,bottom],[-half_inner if side<0 else w/2,plane,h]),'R7Cabinet')
        add('R7RearTopClosure',box([-half_inner,old_rear-1,top],[half_inner,plane,h]),'R7Cabinet')
        add('R7RearBottomClosure',box([-half_inner,old_rear-1,bottom],[half_inner,plane,bottom+12]),'R7Cabinet')
        add('R7RearPlate',box([-half_inner,plane-2,bottom],[half_inner,plane,top]))
        if profile.startswith('washer'):
            tall = profile=='washer_tall_rounded_rect'
            pw, ph, cz = w*(.65 if tall else .80), h*(.71 if tall else .68), h*.49
            add('R7RearPressedPanel',rounded(0,cz,pw,ph,w*.105,plane,plane+1.4))
            rounded_ring('R7RearPressedSeam',0,cz,pw-9,ph-9,w*.105-4,plane+1.45,plane+1.65,2)
            rounded_ring('R7RearInnerPress',0,cz,pw-65,ph-55,w*.105-18,plane+1.5,rear,2,'R7Panel')
            if tall:
                for x in [-w*.39,w*.39]:
                    add('R7RearVerticalChannel_'+str(x),rounded(x,h*.52,w*.025,h*.56,w*.012,plane+.2,plane+2),'R7Shadow')
            else:
                # Depict installed transport-hole caps, never installed bolts.
                for i,(x,z) in enumerate([(x,z) for x in [-w*.31,w*.31] for z in [h*.22,h*.74]]):
                    add('R7RearTransportHoleCapVisual_'+str(i),cyl(x,z,plane+1.5,rear,8),'R7Shadow')
                for i,x in enumerate([-w*.04,w*.04]):
                    ring('R7RearInletOutlineVisual_'+str(i),x,h*.88,11,plane,rear,3)
        elif profile=='dryer_concentric':
            z = h*.60
            r = w*.47
            add('R7RearCircularStamp',cyl(0,z,plane,plane+3,r))
            ring('R7RearOuterConcentric',0,z,r-5,plane+3,plane+4,3)
            ring('R7RearInnerConcentric',0,z,w*.36,plane+3,plane+5,3)
            ring('R7RearCenterPress',0,z,w*.049,plane+3,rear,2)
            add('R7RearLowerAsymmetricPress',rounded(-w*.30,h*.13,w*.25,h*.18,w*.035,plane,plane+3))
            for i in range(4):
                add('R7RearUpperVentVisual_'+str(i),box([-w*.20,plane+3,h*.925+i*6],[w*.20,plane+3.7,h*.925+i*6+1.2]),'R7Shadow')
            add('R7RearDrainAreaVisual',rounded(-w*.38,h*.14,w*.08,h*.12,w*.018,plane+3,rear),'R7Shadow')
        elif profile=='dryer_compact_oblong':
            b=rounded(0,h*.47,w*.63,h*.69,w*.26,plane,plane+4)
            matrix=adsk.core.Matrix3D.create()
            matrix.setToRotation(math.radians(9),V(0,1,0),P(0,0,h*.047))
            assert temp.transform(b,matrix)
            add('R7RearOblongStamp',b)
            # The outline is intentionally simplified; no generic RD circle.
            for label,x,z,width in [('Upper',0,h*.88,w*.22),('LowerLeft',w*.33,h*.105,w*.15),('UpperRight',-w*.30,h*.80,w*.19)]:
                for i in range(5):
                    add('R7RearVent'+label+str(i),box([x-width/2,plane+4,z+i*5],[x+width/2,plane+5,z+i*5+1.2]),'R7Shadow')
            add('R7RearDrainAreaVisual',rounded(-w*.40,h*.14,w*.07,h*.16,w*.018,plane+4,rear),'R7Shadow')
        else:
            raise ValueError(profile)
        feature.finishEdit()
        assert root.bRepBodies.count==len(names)
        for i,name in enumerate(names):
            body=root.bRepBodies.item(i)
            body.name=name
            for attr,value in info[name].items():
                body.attributes.add('HouseTwin',attr,value)
        assert {b.name for b in root.bRepBodies}==set(names)
        for key,value in [('official_width',w),('official_height',h),('official_depth',depth),('display_rear_stamp_depth',stamp)]:
            d.userParameters.add(key,adsk.core.ValueInput.createByString(str(value)+' mm'),'mm',
                'Official nominal envelope only for official_*; display rear detail is not a measured mechanical dimension.')
        root.attributes.add('HouseTwin','rear_profile',profile)
        root.attributes.add('HouseTwin','rear_mechanical_dimensions_verified','false')
        ex=d.exportManager
        stem=g+'-rear-r7'
        assert ex.execute(ex.createFusionArchiveExportOptions(str(output/(stem+'.f3d'))))
        assert ex.execute(ex.createSTEPExportOptions(str(output/(stem+'.step'))))
        opt=ex.createOBJExportOptions(root,str(output/(stem+'-mm.obj')))
        opt.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        opt.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
        assert ex.execute(opt)
        bounds=[]
        for body in root.bRepBodies:
            bb=body.preciseBoundingBox
            bounds.append({'name':body.name,'lo':[getattr(bb.minPoint,a)*10 for a in ['x','y','z']],
                           'hi':[getattr(bb.maxPoint,a)*10 for a in ['x','y','z']]})
        lo=[min(b['lo'][i] for b in bounds) for i in range(3)]
        hi=[max(b['hi'][i] for b in bounds) for i in range(3)]
        report={'group':g,'skus':row['skus'],'revision':'r7','profile':profile,
                'baseline':row['baseline_fusion'],'baseline_sha256':before,'baseline_unchanged':hashlib.sha256(source.read_bytes()).hexdigest()==before,
                'official_sources':[evidence[s]['source'] for s in row['skus']],
                'retained_native_parts':len(copied),'new_parts':new_parts,'parts_bounds_mm':bounds,
                'bounds_mm':{'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]},
                'display_detail_dimensions_are_estimates':True,'mechanical_dimensions_verified':False,
                'all_prior_documents_preserved':True,'source_document':source_doc.name,
                'files':[{'file':p.relative_to(ROOT).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size}
                         for p in output.iterdir() if p.suffix in ['.f3d','.step','.obj','.mtl']]}
        receipt.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        reports.append(report)
        print('R7_FUSION_REAR_EXPORTED',g,profile,len(new_parts),flush=True)
    if isinstance(_context,dict) and _context.get('groups'):
        reports=[json.loads(p.read_text(encoding='utf8')) for p in sorted(Q.glob('*-fusion.json'))]
    (Q/'fusion-results.json').write_text(json.dumps({'passed':True,'families':reports,'native_families':len(reports),
        'physical_installation_approved':False},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    previous.activate()
