"""Photo-based appearance reconstruction. Every dimension here is a visual estimate.

This module never writes installation facts. Official images remain comparison
evidence, not textures. Called by Blender after real Fusion mesh import.
"""
import bpy, math


def refine(rec, meta, nodes, mats, curve, cube, parent, text):
    body, door = nodes['body'], nodes['door']
    features = meta['rack_configuration']['value']
    best = features.get('바스켓(선반) Grade') == 'Best'
    basic = features.get('바스켓(선반) Grade') == 'Basic'
    steel, wire, plastic = mats['steel'], mats['rack'], mats['grey']

    def delete(prefixes):
        for o in list(bpy.context.scene.objects):
            if any(o.name.startswith(p) for p in prefixes):
                bpy.data.objects.remove(o, do_unlink=True)

    def rounded(x0, x1, z0, z1, radius=12, steps=6):
        points=[]
        for cx,cz,start in [(x1-radius,z1-radius,0),(x0+radius,z1-radius,90),
                            (x0+radius,z0+radius,180),(x1-radius,z0+radius,270)]:
            for i in range(steps+1):
                a=math.radians(start+i*90/steps)
                points.append((cx+radius*math.cos(a),cz+radius*math.sin(a)))
        return points

    def formed(name, rings, ma, par, cap=True):
        # (xmin,xmax,zmin,zmax,corner radius, y). Connected rings form a pressed sheet.
        verts=[]
        for x0,x1,z0,z1,r,y in rings:
            verts += [(x*.001,y*.001,z*.001) for x,z in rounded(x0,x1,z0,z1,r)]
        n=len(verts)//len(rings);faces=[]
        for j in range(len(rings)-1):
            for i in range(n):
                faces.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i))
        if cap:faces.append(tuple(range((len(rings)-1)*n,len(rings)*n)))
        mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
        o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.data.materials.append(ma)
        for p in mesh.polygons:p.use_smooth=len(p.vertices)==4
        o['evidence']='visualization_estimate_from_official_gallery';parent(o,par)
        return o

    def cylinder(name, x,y,z,radius,depth,ma,par,axis='Z',vertices=24):
        rot=(math.pi/2,0,0) if axis=='Y' else ((0,math.pi/2,0) if axis=='X' else (0,0,0))
        bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=radius*.001,depth=depth*.001,
                                          location=(x*.001,y*.001,z*.001),rotation=rot)
        o=bpy.context.object;o.name=name;o.data.materials.append(ma)
        bevel=o.modifiers.new('Molded edge','BEVEL');bevel.width=.0006;bevel.segments=2
        o.modifiers.new('Normals','WEIGHTED_NORMAL');parent(o,par);return o

    def ring(name,x,y,z,r,ma,par,axis='Y',tube=1):
        points=[]
        for i in range(49):
            a=math.tau*i/48
            points.append((x+r*math.cos(a),y,z+r*math.sin(a)) if axis=='Y' else (x+r*math.cos(a),y+r*math.sin(a),z))
        return curve(name,points,tube,ma,par)

    # A continuous round mouth, layered sealing lip and broad stamped back panels.
    delete(['TubPressedPanel_', 'DoorRolledEdge','DoorPressedChannel','DetergentFlipLid',
            'DispenserGrip','SteamJet','CupShelf','LowerSprayArm','SpraySteelCover',
            'CutleryBasketRib','CutleryBasketVertical'])
    formed('TubMouthRolledLip',[(-288,288,166,803,27,-251),(-280,280,172,796,24,-260),
                               (-273,273,178,790,21,-251)],steel,body,False)
    mouth=rounded(-285,285,169,800,26)
    curve('TubMouthDarkGasket',[(x,-258,z) for x,z in mouth+[mouth[0]]],2.1,mats['black'],body)
    for x in [-144,144]:
        for z0,z1 in [(210,463),(480,767)]:
            formed('RearEmbossedSteel',[(x-123,x+123,z0,z1,15,263),
                                        (x-112,x+112,z0+11,z1-11,12,255),
                                        (x-108,x+108,z0+15,z1-15,10,254)],steel,body)
    for x in [-276,276]:
        for y in [-185,-75,60,185]:
            curve('TubSidePressRib',[(x,y,210),(x*.99,y,235),(x*.99,y,720),(x,y,755)],2.2,steel,body)
    cube('RearFeedTaper',[-18,244,236],[18,254,785],plastic,body,5)
    for z in [400,665]:
        cylinder('RearFeedOutlet',0,236,z,22,20,plastic,body,'Y')
        ring('RearFeedOutletCollar',0,224,z,15,plastic,body,tube=2)
    # The open door is a pressed basin, with a raised steam bridge near the hinge.
    formed('DoorStampedBasin',[(-279,279,196,789,16,-250),(-269,269,205,780,15,-235),
                               (-254,254,222,757,16,-235),(-238,238,240,742,17,-249)],steel,door)
    for x in [-270,270]:
        curve('DoorWheelRunningChannel',[(x,-237,207),(x,-237,757)],2.1,steel,door)
        curve('DoorRunningChannelShadow',[(x-4,-236,210),(x-4,-236,754)],.8,mats['grey'],door)
    formed('DoorHingeBridge',[(-251,251,218,302,12,-246),(-236,236,233,289,10,-227),
                              (-230,230,240,284,8,-226)],steel,door)
    if features.get('스팀')=='O':
        for x in [-135,-66,66,135]:
            cylinder('SteamEscutcheon',x,-221,263,19,6,steel,door,'Y',32)
            ring('SteamPolishedRim',x,-217,263,16.5,steel,door,tube=1.6)
            cylinder('SteamJetDarkRecess',x,-215,263,10,2,mats['black'],door,'Y')
            cylinder('SteamJetBrassInsert',x,-213,263,4.8,2,mats['brass'],door,'Y')
            cylinder('SteamJetOrifice',x,-211.7,263,2,1,mats['black'],door,'Y')
            for a in [0,90,180,270]:
                q=math.radians(a)
                curve('SteamJetSpoke',[(x+6*math.cos(q),-214,263+6*math.sin(q)),
                                       (x+14*math.cos(q),-214,263+14*math.sin(q))],1.1,steel,door)
        text('SteamBridgeMark','TrueSteam',8,[0,-225,265],mats['label'],door)
    # One central integrated detergent/rinse-aid module, hinged lid, latch, fill cap.
    cube('DetergentSlidingLid',[-71,-234,611],[28,-231,664],plastic,door,3)
    cube('DetergentLatch',[-28,-229,626],[3,-226,638],mats['black'],door,1)
    cube('DispenserLidPull',[-48,-227,650],[-10,-224,655],plastic,door,1)
    for x in [-58,17]:cylinder('DispenserHingePin',x,-231,669,3.5,15,plastic,door,'X')
    cylinder('RinseAidFillCap',53,-231,634,15,4,plastic,door,'Y')
    curve('RinseAidSlot',[(44,-228,634),(62,-228,634)],1,mats['black'],door)
    cube('DoorLatchSocket',[-22,-239,771],[22,-232,787],plastic,door,3)
    cube('DoorLatchRecess',[-10,-230,776],[10,-228,782],mats['black'],door,1)
    for x in [-276,276]:
        for z in [212,425,705,778]:
            cylinder('DoorLinerTorxScrew',x,-239,z,2.9,1.5,steel,door,'Y',12)
            curve('DoorLinerScrewSlot',[(x-1.3,-237.9,z),(x+1.3,-237.9,z)],.35,mats['black'],door)

    # Round wire baskets: shaped floor, sparse wall uprights, three rolled bands.
    for key,r in rec['racks'].items():
        par=nodes[key];x=r['width']/2;front=r['front'];back=front+r['depth'];b=r['bottom'];top=r['top']
        delete([f'Rack_{key}_Side_',f'Rack_{key}_Cross_',f'Rack_{key}_Upright_',f'Rack_{key}_Grip',
                f'{key}_wire',f'{key}_tine_',f'{key}_wheel'])
        if key=='cutlery':
            # Three recessed shallow channels rather than a third full-size cage.
            for xx in [-245,-80,85]:
                cube('CutleryTrayChannel',[xx,front+6,b],[xx+155,back-6,b+5],plastic,par,4)
                for yy in range(int(front+18),int(back-10),14):
                    curve('CutleryTraySlot',[(xx+8,yy,b+5),(xx+145,yy,b+5)],1.3,mats['black'],par)
                for px in [xx+2,xx+153]:
                    curve('CutleryTrayDivider',[(px,front+5,b+6),(px,back-6,b+6)],2.2,plastic,par)
            cube('CutleryTrayFront',[-249,front-3,b+5],[249,front+5,top],plastic,par,4)
            cube('CutleryTraySilverGrip',[-155,front-5,b+9],[155,front-3,top-3],mats['handle'],par,2)
            continue
        # Bottom is a formed corrugated cradle; front/back wall wires do not all
        # extend to the top, avoiding the old uniform rectangular crate pattern.
        def level(xx):
            if key=='lower':return b+max(0,abs(xx)-180)*.12
            return b+ (22 if abs(xx)>174 else (17 if abs(xx)<38 else 0))
        for i,xx in enumerate(range(int(-x+17),int(x-8),19)):
            z=level(xx)
            curve(f'{key}_LongitudinalFloorWire_{i}',[(xx,front+7,z+14),(xx,front+22,z),
                  (xx,back-22,z),(xx,back-7,z+14)],1.65,wire,par)
        for i,yy in enumerate(range(int(front+20),int(back-10),27)):
            points=[(-x+5,yy,b+31),(-x+18,yy,level(-x+18))]
            for xx in [-190,-172,-155,-45,-30,30,45,155,172,190]:points.append((xx,yy,level(xx)))
            points += [(x-18,yy,level(x-18)),(x-5,yy,b+31)]
            curve(f'{key}_ContouredCrossWire_{i}',points,1.7,wire,par)
        for z in [b+35,b+80,top]:
            rr=rounded(-x,x,front,back,17)
            curve(f'{key}_RolledBasketBand',[(xx,yy,z) for xx,yy in rr]+[(rr[0][0],rr[0][1],z)],2,wire,par)
        for xx in range(int(-x+26),int(x-12),56):
            for yy,sign in [(front,1),(back,-1)]:
                curve(f'{key}_SparseWallUpright',[(xx,yy+sign*19,level(xx)),(xx,yy,b+34),
                       (xx,yy,top)],1.65,wire,par)
        for yy in range(int(front+40),int(back-15),66):
            for sign in [-1,1]:
                curve(f'{key}_SideUpright',[(sign*(x-18),yy,b+2),(sign*x,yy,b+35),
                       (sign*x,yy,top)],1.65,wire,par)
        # Alternating angled plate tines, clipped foldable rows on Best baskets.
        for row,xx in enumerate([-174,-100,-18,66,153]):
            for yy in range(int(front+30),int(back-18),34):
                z=level(xx);lean=12 if row%2 else -12
                curve(f'{key}_PlateTine',[(xx,yy,z+2),(xx+lean*.3,yy-4,z+17),
                      (xx+lean,yy-13,z+82)],1.6,wire,par)
                if best and yy in range(int(front+30),int(front+90),34):
                    cylinder('FoldingTineClip',xx,yy,z+3,4,8,plastic,par,'X',12)
        for xx in [-x,x]:
            for yy in [front+49,back-49]:
                cube(f'{key}_WheelFork',[xx-3,yy-9,b-8],[xx+3,yy+9,b+14],plastic,par,2)
                cylinder(f'{key}_Wheel',xx,yy,b-8,11,9,plastic,par,'X')
                cylinder(f'{key}_WheelHub',xx+(5 if xx>0 else -5),yy,b-8,4,1.5,wire,par,'X')
        # Best baskets have the broad silver/grey fascia visible in official photos.
        if best:
            cube(f'{key}_MoldedFrontGrip',[-x-1,front-5,top-40],[x+1,front+7,top-15],plastic,par,7)
            cube(f'{key}_BrushedGripInsert',[-161,front-6,top-37],[161,front-4,top-17],mats['handle'],par,2)
        else:
            cube(f'{key}_CenterPullHousing',[-33,front-7,top-25],[33,front+7,top+9],plastic,par,5)
            curve(f'{key}_CenterPullLoop',[(-29,front-10,top+4),(-23,front-13,top+16),
                  (23,front-13,top+16),(29,front-10,top+4)],3,plastic,par)
            cube(f'{key}_PullRelease',[-10,front-10,top-12],[10,front-8,top-1],mats['black'],par,1)
        if key=='upper':
            for xx in [-258,246]:
                cube('UpperRackHeightAdjuster',[xx-5,front+35,b+30],[xx+5,front+97,b+95],plastic,par,5)
                cube('HeightAdjusterRelease',[xx-7,front+48,b+71],[xx+7,front+80,b+87],plastic,par,3)
            if not basic:
                for xx in [-250,187]:
                    for yy in range(int(front+24),int(back-25),11):
                        curve('CupShelfSlat',[(xx,yy,top-17),(xx+62,yy,top-17)],1.6,plastic,par)
                    for px in [xx,xx+62]:curve('CupShelfEdge',[(px,front+22,top-17),(px,back-21,top-17)],2.7,plastic,par)
            # Upper spray rotor travels with the upper rack, not the tub.
            cylinder('UpperSprayHub',0,5,b-17,23,18,plastic,par)
            curve('UpperWashRotor',[(-182,-31,b-25),(0,5,b-25),(182,40,b-25)],6.5,plastic,par)
            for xx in [-145,-75,75,145]:cylinder('UpperRotorNozzle',xx,5+xx*.2,b-18,2,2,mats['black'],par)

    # Slotted plastic cutlery basket on two-rack products, with open molded handle.
    if 'cutlery' not in rec['racks']:
        delete(['CutleryBasketHandle'])
        par=nodes['lower']
        for z in range(225,352,12):
            for yy in [-75,100]:curve('CutleryBasketMoldedGrid',[(132,yy,z),(240,yy,z)],1.5,plastic,par)
            for xx in [132,240]:curve('CutleryBasketMoldedGrid',[(xx,-75,z),(xx,100,z)],1.5,plastic,par)
        for xx in range(135,241,14):
            for yy in [-75,100]:curve('CutleryBasketMoldedVertical',[(xx,yy,217),(xx,yy,354)],1.4,plastic,par)
        for yy in range(-71,100,14):
            for xx in [132,240]:curve('CutleryBasketMoldedVertical',[(xx,yy,217),(xx,yy,354)],1.4,plastic,par)
        for yy in [-75,100]:cube('BasketRim',[130,yy-2,349],[242,yy+2,357],plastic,par,1)
        curve('BasketCarryHandle',[(145,10,354),(145,10,446),(154,10,458),
              (218,10,458),(227,10,446),(227,10,354)],5,plastic,par)
        for xx in [167,205]:cube('CutleryBasketDivider',[xx,-73,220],[xx+2,98,352],plastic,par,1)
        for yy in range(-68,97,12):curve('CutleryBasketTopGrid',[(134,yy,353),(238,yy,353)],1,plastic,par)

    # Four-arm wash rotor, filter grille and drain well visible below lower basket.
    delete(['SprayHub','Filter','SaltCap'])
    cylinder('DrainWell',105,92,177,47,9,steel,body)
    cylinder('FilterFineMesh',105,92,185,34,16,plastic,body)
    for rr in [12,19,26,32]:ring('FilterConcentricMesh',105,92,194,rr,steel,body,'Z',.6)
    for a in range(0,360,15):
        q=math.radians(a);curve('FilterMeshSpoke',[(105+8*math.cos(q),92+8*math.sin(q),194),
                 (105+33*math.cos(q),92+33*math.sin(q),194)],.55,steel,body)
    cylinder('LowerRotorHub',0,0,183,25,19,plastic,body)
    cover=steel if features.get('세척 노즐 - 스테인리스 커버')=='O' else plastic
    for a in [15,105,195,285]:
        q=math.radians(a);u=(math.cos(q),math.sin(q))
        curve('LowerFourArmRotor',[(u[0]*18,u[1]*18,190),(u[0]*115,u[1]*115,190),
                                  (u[0]*202,u[1]*202,184)],7,cover,body)
        for d in [65,112,159,193]:cylinder('LowerRotorJet',u[0]*d,u[1]*d,195,2.5,2,mats['black'],body)
    cylinder('SaltCap',-150,-130,180,27,10,plastic,body)
    for x in [-265,265]:
        # Wheel landing strip at the open door level; not an official rail dimension.
        cube('LowerRackLandingGuide',[x-4,-259,182],[x+4,225,188],steel,body,1)

