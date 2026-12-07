"""Fusion derivation from existing sources. Only newly imported task docs change."""
from pathlib import Path
import adsk.core,adsk.fusion,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'models/lg/laundry'
def run(_context: str):
    app=adsk.core.Application.get();previous=app.activeDocument
    lineage_path=Path(_context['lineage']) if isinstance(_context,dict) and _context.get('lineage') else ROOT/'docs/laundry/lineage.json'
    lineage=json.loads(lineage_path.read_text('utf8'));reports=[]
    for item in lineage:
        gid=item['group'];dryer=gid.startswith('LD');sku=item.get('sku','RD20ENER' if dryer else 'FX25GAR');D=item.get('depth_mm',824 if dryer else 830);front=-D/2+50;center=550;rear=D/2-item.get('rear_inset_mm',65)
        traditional=item.get('control_profile','').startswith('traditional');white_door=item.get('control_profile')=='traditional_white_door'
        baseline=next(x['path'] for x in item['baseline'] if x['path'].endswith('.f3d'))
        app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(baseline));doc=app.activeDocument;doc.name='HouseTwin_Laundry_'+gid
        d=adsk.fusion.Design.cast(app.activeProduct);root=d.rootComponent;d.unitsManager.distanceDisplayUnits=adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        original={b.name for b in root.bRepBodies};replace={'door_shell','trim_door_ring','display_door_glass','finish_front_panel','inner_drum_disc','display_control','control_dial','detergent_drawer','drawer_handle','service_hatch','LowerServiceTabEstimate'}
        # Timeline edits can invalidate previously enumerated body wrappers. Resolve each name again.
        for name in [b.name for b in root.bRepBodies]:
            b=root.bRepBodies.itemByName(name)
            if b and ((item.get('retain_prefixes') and not name.startswith(tuple(item['retain_prefixes']))) or name in replace or name.startswith(('ControlMarkEstimate','detergent_drawer_seam','service_hatch_seam'))):b.deleteMe()
        retained=[b.name for b in root.bRepBodies]
        # A shorter family needs new local foot positions; do not stretch the entire source.
        if item.get('foot_depth_shift_mm'):
            for side in [-1,1]:
                collection=adsk.core.ObjectCollection.create()
                for body in root.bRepBodies:
                    if body.name.startswith('LevelFoot') and (body.preciseBoundingBox.minPoint.y<0)==(side<0):collection.add(body)
                if collection.count:
                    transform=adsk.core.Matrix3D.create();transform.translation=adsk.core.Vector3D.create(0,-side*item['foot_depth_shift_mm']/10,0)
                    move=root.features.moveFeatures.createInput2(collection);assert move.defineAsFreeMove(transform);root.features.moveFeatures.add(move)
        temp=adsk.fusion.TemporaryBRepManager.get();P=adsk.core.Point3D.create;V=adsk.core.Vector3D.create
        bf=root.features.baseFeatures.add();bf.name='Laundry_OpenStructure_Revision';bf.startEdit();parts=[]
        def box(lo,hi):
            return temp.createBox(adsk.core.OrientedBoundingBox3D.create(P(*[(a+b)/20 for a,b in zip(lo,hi)]),V(1,0,0),V(0,1,0),*[(b-a)/10 for a,b in zip(lo,hi)]))
        def cyl(x,z,y1,y2,r):return temp.createCylinderOrCone(P(x/10,y1/10,z/10),r/10,P(x/10,y2/10,z/10),r/10)
        def add(name,b,material,parent='Body'):
            body=root.bRepBodies.add(b,bf);body.name=name;body.attributes.add('HouseTwin','material',material);body.attributes.add('HouseTwin','parent',parent);parts.append({'name':name,'material':material,'parent':parent})
        def ring(name,x,z,y1,y2,ro,ri,mat,parent='Body'):
            b=cyl(x,z,y1,y2,ro);assert temp.booleanOperation(b,cyl(x,z,y1-1,y2+1,ri),adsk.fusion.BooleanTypes.DifferenceBooleanType);add(name,b,mat,parent)
        for side in [-1,1]:
            lo=[-350 if side<0 else 336,front+8,20];hi=[-336 if side<0 else 350,rear,990];add('CabinetSide_'+str(side),box(lo,hi),'charcoal')
        add('CabinetTop',box([-336,front+8,974],[336,rear,990]),'charcoal')
        add('CabinetBack',box([-336,rear-12,20],[336,rear,974]),'charcoal')
        add('RearMotorCover',cyl(0,540,rear,D/2,253),'grey')
        add('CabinetBottom',box([-336,front+8,20],[336,rear-12,32]),'charcoal')
        grip_lo,grip_hi=(-315,-155) if traditional else (-305,-160)
        b=box([-348,front,20],[348,front+12,974]);assert temp.booleanOperation(b,cyl(0,center,front-2,front+14,237),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(b,box([grip_lo,front-2,858],[grip_hi,front+14,888]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('FrontPanelWithAperture',b,'finish')
        if traditional:
            fascia=box([-348,front-.5,820],[348,front+.5,974]);assert temp.booleanOperation(fascia,cyl(0,-670,front-2,front+2,1535),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(fascia,box([grip_lo,front-2,858],[grip_hi,front+2,888]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('TraditionalCurvedControlFascia',fascia,'finish')
        ring('PaintedApertureCollar',0,center,front-12,front+2,292,237,'finish')
        ring('Gasket',0,center,front-14,front+14,242,222,'rubber')
        ring('DrumWall',0,center,front+16,80,230,226,'steel')
        add('DrumBack',cyl(0,center,80,86,226),'steel')
        # Visible stamped drum details, approximated from this model's open gallery.
        for radius in ([44,91,139,193] if dryer else [52,112,174,211]):
            ring('DrumRearEmboss_'+str(radius),0,center,65,80,radius,radius-4,'steel')
        add('DrumCentralHub',cyl(0,center,35,80,43 if dryer else 60 if white_door else 38),'steel')
        for i,angle in enumerate([0,120,240]):
            rib=box([-23,front+50,center-224],[23,50,center-204]);matrix=adsk.core.Matrix3D.create();matrix.setToRotation(math.radians(angle),V(0,1,0),P(0,0,center/10));assert temp.transform(rib,matrix);add('DrumLifter_'+str(i),rib,'grey' if dryer else 'steel')
            if not dryer:
                spoke=box([-34,45,center+26],[34,65,center+200]);assert temp.transform(spoke,matrix);add('DrumRearSpoke_'+str(i),spoke,'steel')
        radius=300 if dryer else 303
        if white_door:
            rim=cyl(0,center,-D/2,-D/2+34,radius);assert temp.booleanOperation(rim,cyl(0,center,-D/2-1,-D/2+35,222),adsk.fusion.BooleanTypes.DifferenceBooleanType)
            def handle_slot(y1,y2):
                slot=cyl(0,center,y1,y2,286);assert temp.booleanOperation(slot,cyl(0,center,y1-1,y2+1,256),adsk.fusion.BooleanTypes.DifferenceBooleanType);assert temp.booleanOperation(slot,box([245,y1-1,center-90],[305,y2+1,center+90]),adsk.fusion.BooleanTypes.IntersectionBooleanType);return slot
            assert temp.booleanOperation(rim,handle_slot(-D/2+24,-D/2+35),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('DoorOuterRim',rim,'finish','DoorHinge');add('DoorExternalHandlePocket',handle_slot(-D/2+24,-D/2+24.5),'black','DoorHinge')
        else:ring('DoorOuterRim',0,center,-D/2,-D/2+34,radius,222,'black','DoorHinge')
        ring('DoorInnerLiner',0,center,-D/2+34,-D/2+40,radius-9,221,'black','DoorHinge')
        add('DoorGlass',cyl(0,center,-D/2+4,-D/2+7,221),'glass','DoorHinge')
        for i,(r1,r2) in enumerate([(220,207),(207,192),(192,184)]):
            y1=-D/2+36+i*20;y2=y1+20;b=temp.createCylinderOrCone(P(0,y1/10,center/10),r1/10,P(0,y2/10,center/10),r2/10);cut=temp.createCylinderOrCone(P(0,(y1-1)/10,center/10),(r1-4)/10,P(0,(y2+1)/10,center/10),(r2-4)/10);assert temp.booleanOperation(b,cut,adsk.fusion.BooleanTypes.DifferenceBooleanType);add('DoorGlassBowl_'+str(i),b,'glass_clear','DoorHinge')
        add('DoorGlassBowlEnd',cyl(0,center,-D/2+94,-D/2+98,184),'glass_clear','DoorHinge')
        add('DoorHandleGrip',box([255,-D/2+26,center-65],[280,-D/2+35,center+65]),'charcoal','DoorHinge')
        add('DoorLatchHook',box([263,-D/2+39,center-9],[278,-D/2+61,center+9]),'steel','DoorHinge')
        add('DoorLockReceptacle',box([276,front-4,center-14],[293,front+12,center+14]),'black')
        for zfix in [center-27,center+27]:add('DoorLockScrew_'+str(zfix),cyl(285,zfix,front-5,front-3,3),'steel')
        drawer=box([-348,front-1,820],[-125,front-.4,974]) if traditional else box([-333,front-1,840],[-130,front+4,954])
        if traditional:assert temp.booleanOperation(drawer,cyl(0,-670,front-2,front+6,1535),adsk.fusion.BooleanTypes.DifferenceBooleanType)
        assert temp.booleanOperation(drawer,box([grip_lo,front-2,858],[grip_hi,front+6,888]),adsk.fusion.BooleanTypes.DifferenceBooleanType);add('TankDrawer' if dryer else 'DetergentDrawer',drawer,'finish')
        add('DrawerHandleRecess',box([grip_lo,front+16,858],[grip_hi,front+28,888]),'grey' if dryer else 'black')
        add('ControlDial',cyl(0,930 if traditional else 910,front-12,front-2,34 if item.get('control_profile')=='plain_dial' else 40),'black')
        add('ControlDisplay',box([130,front-2,882 if traditional else 884],[322,front-1,964 if traditional else 942]),'black') if item.get('control_profile') else add('ControlDisplay',box([130,front-2,888],[301,front-1,932]),'black')
        for x in [-80,80]:add('TouchButton_'+str(x),cyl(x,884 if traditional else 910,front-1.5,front-.5,12),'finish')
        if not dryer:
            add('LowerServiceHatch',box([-291,front-1,34],[-123,front,145]),'finish')
            add('ServiceHatchPull',box([-220,front-2,139],[-204,front-1,144]),'steel')
        if dryer:
            add('LintFilterAccess',box([-160,front-2,center-233],[160,front+35,center-218]),'grey')
        for x in [-275,-263]:add('HingeKnuckle_'+str(x),box([x,front-18,center-95],[x+8,front+3,center+95]),'steel')
        bf.finishEdit()
        def parameter(name,value,comment):
            p=d.userParameters.itemByName(name)
            if p:p.expression=str(value)+' mm'
            else:d.userParameters.add(name,adsk.core.ValueInput.createByString(str(value)+' mm'),'mm',comment)
        for name,value in [('official_width',700),('official_height',990),('official_depth',D)]:parameter(name,value,'Official exact sales SKU nominal envelope. Rebuild script drives solids; not manufacturing tolerance.')
        parameter('preview_hinge_x',-282,'Photo estimate only, actual collision must not pass from this value')
        for old_plane in root.constructionPlanes:
            if old_plane.name.startswith('LaundryDatum_'):old_plane.name='Inherited_'+old_plane.name
        for name,plane,offset in [('Floor',root.xYConstructionPlane,0),('RearProduct',root.xZConstructionPlane,D/20),('ClosedFrontProduct',root.xZConstructionPlane,-D/20)]:
            inp=root.constructionPlanes.createInput();inp.setByOffset(plane,adsk.core.ValueInput.createByReal(offset));cp=root.constructionPlanes.add(inp);cp.name='LaundryDatum_'+name;cp.isLightBulbOn=False
        allparts=[]
        for b in root.bRepBodies:
            bb=b.preciseBoundingBox;allparts.append({'name':b.name,'lo':[bb.minPoint.x*10,bb.minPoint.y*10,bb.minPoint.z*10],'hi':[bb.maxPoint.x*10,bb.maxPoint.y*10,bb.maxPoint.z*10]})
        folder=OUT/'groups'/gid;dest=folder/'source';dest.mkdir(parents=True,exist_ok=True);qa=folder/'qa';qa.mkdir(exist_ok=True)
        root.attributes.add('HouseTwin','geometry_group',gid);root.attributes.add('HouseTwin','motion','preview_only')
        ex=d.exportManager;assert ex.execute(ex.createFusionArchiveExportOptions(str(dest/(gid+'.f3d'))));assert ex.execute(ex.createSTEPExportOptions(str(dest/(gid+'.step'))))
        op=ex.createOBJExportOptions(root,str(dest/(gid+'-mm.obj')));op.unitType=adsk.fusion.DistanceUnits.MillimeterDistanceUnits;op.meshRefinement=adsk.fusion.MeshRefinementSettings.MeshRefinementHigh;assert ex.execute(op)
        lo=[min(p['lo'][i] for p in allparts) for i in range(3)];hi=[max(p['hi'][i] for p in allparts) for i in range(3)]
        report={'group':gid,'sku':sku,'baseline':baseline,'retained_parts':retained,'new_parts':parts,'parts_bounds_mm':allparts,'bounds_mm':{'min':lo,'max':hi,'size':[b-a for a,b in zip(lo,hi)]},'fusion_version':app.version,'cad_units':'cm internally / mm display / OBJ mm','datum':'floor center; -Y front Z up','reopened':False,'physical_motion_verified':False}
        app.activeViewport.fit();app.activeViewport.saveAsImageFile(str(qa/'fusion.png'),1000,1000);doc.close(False)
        app.importManager.importToNewDocument(app.importManager.createFusionArchiveImportOptions(str(dest/(gid+'.f3d'))));checkdoc=app.activeDocument;check=adsk.fusion.Design.cast(app.activeProduct);assert check.rootComponent.bRepBodies.count==len(allparts);report['reopened']=True;checkdoc.close(False)
        report['files']={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in dest.iterdir() if p.suffix in ['.f3d','.step','.obj']};(qa/'fusion.json').write_text(json.dumps(report,indent=2),'utf8');reports.append({'group':gid,'retained':len(retained),'new':len(parts),'size_mm':report['bounds_mm']['size']})
    previous.activate();print(json.dumps(reports))
