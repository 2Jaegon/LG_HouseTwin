"""Photo-specific cosmetic geometry. All dimensions below remain visualization estimates.

CAD: X right, -Y front, Z up, units m. Shared FX25 shape, separate dryer shape.
No actual installation/mechanical values are supplied by this module.
"""
import bpy,bmesh,math
from mathutils import Vector,Matrix
from pathlib import Path
TAU=math.tau
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def material(name,rgb,rough=.3,metal=0,spec=.4):
    m=bpy.data.materials.new(name);m.use_nodes=True;n=m.node_tree.nodes['Principled BSDF'];c=(*[linear(v) for v in rgb],1)
    n.inputs['Base Color'].default_value=c;n.inputs['Roughness'].default_value=rough;n.inputs['Metallic'].default_value=metal;n.inputs['Specular IOR Level'].default_value=spec;m.diffuse_color=c;return m
def attach(o,par,native=None):
    bpy.context.view_layer.update();world=o.matrix_world.copy();o.parent=par;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=par.matrix_world.inverted()@world
    o['appearance_revision']='r2';o['dimension_evidence']='photo_visualization_estimate';o['native_correspondence']=native or o.name;return o
def mesh(name,verts,faces,mat,par,native=None,uv=False,closed=False):
    me=bpy.data.meshes.new(name);me.from_pydata(verts,[],faces);me.update();o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);o.data.materials.append(mat)
    if closed:
        bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    for p in me.polygons:p.use_smooth=True
    if uv:
        layer=me.uv_layers.new(name='MillimetrePerforationUV')
        for loop in me.loops:
            co=me.vertices[loop.vertex_index].co;layer.data[loop.index].uv=(co.x/.064,co.z/.064)
    return attach(o,par,native)
def lathe(name,profile,mat,par,z=.55,segments=128,closed=True,x=0):
    verts=[(x+r*math.cos(i*TAU/segments),y,z+r*math.sin(i*TAU/segments)) for r,y in profile for i in range(segments)];faces=[];n=len(profile)
    for j in range(n if closed else n-1):
        for i in range(segments):faces.append((j*segments+i,((j+1)%n)*segments+i,((j+1)%n)*segments+(i+1)%segments,j*segments+(i+1)%segments))
    return mesh(name,verts,faces,mat,par,closed=closed)
def box(name,lo,hi,mat,par,bevel=.001):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(Vector(lo)+Vector(hi))/2);o=bpy.context.object;o.name=name;o.dimensions=Vector(hi)-Vector(lo);bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);o.data.materials.append(mat)
    if bevel:
        mod=o.modifiers.new('Photo rounded edge','BEVEL');mod.width=bevel;mod.segments=4;o.modifiers.new('Corner normals','WEIGHTED_NORMAL')
    return attach(o,par)
def line(name,points,radius,mat,par):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=1;c.bevel_depth=radius;c.bevel_resolution=3;s=c.splines.new('POLY');s.points.add(len(points)-1)
    for p,co in zip(s.points,points):p.co=(*co,1)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.data.materials.append(mat);return attach(o,par)
def arc(name,r,y,z,a,b,mat,par,tube=.0007,x=0):
    return line(name,[(x+r*math.cos(t),y,z+r*math.sin(t)) for t in [math.radians(a+(b-a)*i/64) for i in range(65)]],tube,mat,par)
def label(name,value,size,pos,mat,par,align='CENTER'):
    c=bpy.data.curves.new(name,'FONT');c.body=value;c.size=size;c.align_x=align;c.align_y='CENTER';c.space_line=1.1;c.resolution_u=4
    font=Path('C:/Windows/Fonts/malgun.ttf')
    if font.exists():c.font=bpy.data.fonts.load(str(font),check_existing=True)
    o=bpy.data.objects.new(name,c);bpy.context.collection.objects.link(o);o.location=pos;o.rotation_euler.x=math.pi/2;o.data.materials.append(mat);return attach(o,par)
def rounded_rect(name,cx,y,cz,w,h,r,mat,par,outline=False):
    points=[]
    for dx,dz,start in [(w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)]:
        for i in range(9):
            t=math.radians(start+i*90/8);points.append((cx+dx+r*math.cos(t),y,cz+dz+r*math.sin(t)))
    if outline:return line(name,points+[points[0]],.00045,mat,par)
    return mesh(name,[(cx,y,cz)]+points,[(0,i+1,(i+1)%len(points)+1) for i in range(len(points))],mat,par)
def perforated(m):
    size=256;color=bpy.data.images.new('R2 stamped-hole albedo',width=size,height=size);normal=bpy.data.images.new('R2 stamped-hole tangent normal',width=size,height=size);normal.colorspace_settings.name='Non-Color';cp=[];np=[]
    for y in range(size):
        for x in range(size):
            xx=(x+(16 if y//32%2 else 0))%32-16;yy=y%32-16;r=math.hypot(xx,yy);v=.12 if r<5.2 else .56 if r<7.5 else .66
            cp.extend([v]*3+[1]);strength=(math.sin((r-4.8)/3.4*math.pi)*.65 if 4.8<r<8.2 else 0);nx=xx/max(r,1)*strength;ny=yy/max(r,1)*strength;nz=math.sqrt(max(0,1-nx*nx-ny*ny));np.extend([nx*.5+.5,ny*.5+.5,nz*.5+.5,1])
    color.pixels=cp;normal.pixels=np;color.pack();normal.pack();nodes=m.node_tree.nodes;links=m.node_tree.links;al=nodes.new('ShaderNodeTexImage');al.image=color;nt=nodes.new('ShaderNodeTexImage');nt.image=normal;nm=nodes.new('ShaderNodeNormalMap');nm.inputs['Strength'].default_value=.6;links.new(al.outputs['Color'],nodes['Principled BSDF'].inputs['Base Color']);links.new(nt.outputs['Color'],nm.inputs['Color']);links.new(nm.outputs['Normal'],nodes['Principled BSDF'].inputs['Normal'])
def rear_surface(washer,mat,perf,par,z=.55):
    def yval(r,a):
        if washer:return .092-.044*math.exp(-((r-.12)/.15)**2)*(.6+.4*math.cos(3*(a-math.pi/6)))+.012*math.exp(-((r-.218)/.014)**2)
        return .092-.048*math.exp(-((r-.075)/.10)**2)+.009*math.sin(r*95)*math.exp(-((r-.13)/.12)**2)
    seg=144;rings=34;verts=[]
    for j in range(rings+1):
        r=.0005+(.226-.0005)*j/rings
        for i in range(seg):a=i*TAU/seg;verts.append((r*math.cos(a),yval(r,a),z+r*math.sin(a)))
    faces=[(j*seg+i,(j+1)*seg+i,(j+1)*seg+(i+1)%seg,j*seg+(i+1)%seg) for j in range(rings) for i in range(seg)];mesh('StampedRearDish',verts,faces,mat,par,'DrumBack')
    sectors=[90,210,330] if washer else [25,155,225,315]
    for idx,angle in enumerate(sectors):
        verts=[];nr,na=14,36;span=29 if washer else 30;inner=.148 if washer else .139
        for j in range(nr+1):
            q=j/nr;r=inner+(.222-inner)*q
            for i in range(na+1):
                u=i/na;a=math.radians(angle-span+2*span*u);edge=1-.08*abs(2*u-1)**8;r2=r-(.003*abs(2*u-1)**8 if q>.9 else 0);verts.append((r2*math.cos(a),yval(r2,a)-.0012,z+r2*math.sin(a)))
        faces=[(j*(na+1)+i,(j+1)*(na+1)+i,(j+1)*(na+1)+i+1,j*(na+1)+i+1) for j in range(nr) for i in range(na)];mesh('PerforatedRearSector_'+str(idx),verts,faces,perf,par,'DrumRearEmboss',uv=True)
        edge=[]
        for r,angles in [(.222,range(-29,30)),(inner,range(29,-30,-1))]:
            for a0 in angles:
                a=math.radians(angle+a0);edge.append((r*math.cos(a),yval(r,a)-.0025,z+r*math.sin(a)))
        line('PressedSectorLip_'+str(idx),edge+[edge[0]],.0012,mat,par)
    profile=[(.001,.036),(.026,.036),(.036,.041),(.047,.049),(.050,.058),(.044,.069),(.001,.070)] if washer else [(.001,.038),(.015,.038),(.050,.043),(.082,.052),(.102,.067),(.106,.077),(.001,.079)]
    lathe('RearPressedHub',profile,mat,par,z);return yval
def add_details(body,door,D,washer,mats):
    f=-D/2000+.050;df=-D/2000;z=.55;ro=.303 if washer else .300
    steel=material('Polished stamped stainless',(.74,.76,.78),.25,.90);soft=material('Satin stainless',(.60,.63,.64),.3,.85);black=material('Deep black door shell',(.028,.030,.034),.18,.12);rubber=material('Moulded matte door gasket',(.28,.29,.30),.53,0);inner=material('Inner door graphite moulding',(.105,.11,.12),.39,.05);chrome=material('Edge nickel',(.66,.68,.70),.18,.94)
    glass=material('Clear viewing glass approximation',(.85,.90,.92),.045,0,.45);g=glass.node_tree.nodes['Principled BSDF'];g.inputs['Transmission Weight'].default_value=1;g.inputs['IOR'].default_value=1.48
    screen=material('Low glare control glass',(.018,.020,.022),.44,0,.16)
    led=material('Warm white control ink',(.85,.88,.92),.5,0);ln=led.node_tree.nodes['Principled BSDF'];ln.inputs['Emission Color'].default_value=(.32,.36,.43,1);ln.inputs['Emission Strength'].default_value=.35
    ink=material('Subtle printed legends',(.53,.55,.55),.6,0);perf=material('Stamped steel perforation',(.65,.67,.69),.26,.88);perforated(perf)
    # Replace the coarse CAD envelopes with smooth photo-derived surfaces. Stable native IDs remain recorded.
    prefixes=('DrumRearEmboss','DrumRearSpoke','DrumCentralHub','DrumLifter','DoorGlassBowl')
    replace={'DrumBack','DoorOuterRim','DoorInnerLiner','DoorGlass','Gasket','PaintedApertureCollar','DrumWall','DoorHandleGrip','DoorLatchHook','LintFilterAccess','ControlDial','ControlDisplay','DrawerHandleRecess','LowerServiceHatch'}
    for o in list(bpy.data.objects):
        if o.type=='MESH' and (o.name in replace or o.name.startswith(prefixes)):bpy.data.objects.remove(o,do_unlink=True)
    lathe('PaintedApertureCollar',[(.237,f+.012),(.236,f-.001),(.239,f-.010),(.247,f-.014),(.259,f-.011),(.275,f-.003),(.292,f+.001),(.292,f+.006)],mats['finish'],body,z)
    lathe('Gasket',[(.219,f+.035),(.219,f+.005),(.225,f-.012),(.233,f-.016),(.239,f-.012),(.242,f+.008),(.238,f+.027)],rubber,body,z)
    lathe('RolledDrumNeck',[(.222,f+.023),(.225,f+.015),(.228,f+.019),(.229,f+.031),(.227,f+.038),(.223,f+.034)],steel,body,z)
    wall=lathe('DrumWall',[(.226,f+.030),(.229,f+.030),(.229,.090),(.226,.090)],perf,body,z)
    uv=wall.data.uv_layers.new(name='CylindricalPerforationUV')
    for loop in wall.data.loops:
        co=wall.data.vertices[loop.vertex_index].co;uv.data[loop.index].uv=((math.atan2(co.z-z,co.x)/TAU+.5)*26,co.y/.064)
    rear_surface(washer,steel,perf,body,z)
    for i,deg in enumerate([30,150,270]):
        a=math.radians(deg);points=[]
        for y,scale in [(f+.050,.65),(f+.095,1),(.035,1),(.07,.65)]:
            for x,r in [(-.018*scale,.225),(-.022*scale,.213),(-.014*scale,.201),(.014*scale,.201),(.022*scale,.213),(.018*scale,.225)]:points.append((x*math.cos(a)-r*math.sin(a),y,z+x*math.sin(a)+r*math.cos(a)))
        faces=[(j*6+k,(j+1)*6+k,(j+1)*6+(k+1)%6,j*6+(k+1)%6) for j in range(3) for k in range(6)]+[tuple(reversed(range(6))),tuple(range(18,24))];mesh('PressedLifter_'+str(i),points,faces,soft,body,'DrumLifter_'+str(i),closed=True)
    lathe('DoorOuterRim',[(ro,df+.030),(ro-.001,df+.015),(ro-.006,df+.005),(.280,df),(.247,df+.006),(.224,df+.015),(.220,df+.028),(.220,df+.035),(ro-.010,df+.044),(ro,df+.034)],black,door,z)
    lathe('DoorOuterHairline',[(ro-.0008,df+.020),(ro,df+.021),(ro,df+.022),(ro-.0008,df+.023)],chrome,door,z)
    lathe('DoorInnerLiner',[(.222,df+.035),(.222,df+.046),(.239,df+.047),(.255,df+.050),(ro-.012,df+.047),(ro-.009,df+.036)],inner,door,z)
    lathe('GlassSealingBead',[(.220,df+.026),(.225,df+.027),(.226,df+.033),(.224,df+.039),(.219,df+.036)],rubber,door,z)
    lathe('DoorGlass',[(.0001,df+.017),(.080,df+.016),(.160,df+.017),(.205,df+.020),(.221,df+.027)],glass,door,z,closed=False)
    lathe('DoorGlassBowl',[(.220,df+.034),(.217,df+.044),(.207,df+.063),(.194,df+.084),(.179,df+.098),(.145,df+.103),(.080,df+.103),(.0001,df+.102)],glass,door,z,closed=False)
    for t in [90,270]:
        a=math.radians(t);x=.274*math.cos(a);zz=z+.274*math.sin(a);lathe('DoorRubberStop_'+str(t),[(.0001,df+.047),(.010,df+.047),(.012,df+.054),(.010,df+.061),(.0001,df+.061)],inner,door,zz,x=x)
    # Actual visible latch and screws; all move with the door.
    box('LatchCarrier',[.248,df+.045,z-.019],[.273,df+.051,z+.019],inner,door,.003)
    box('DoorLatchHook',[.258,df+.049,z-.009],[.278,df+.068,z+.009],chrome,door,.002)
    box('LatchHookAperture',[.263,df+.0675,z-.004],[.274,df+.0682,z+.004],black,door,.0006)
    for zz in [z-.025,z+.025]:
        lathe('LatchScrew',[(.0001,df+.051),(.0025,df+.051),(.003,df+.0525),(.0001,df+.053)],chrome,door,zz,x=.258)
    rounded_rect('DoorLockFace',.2845,f-.0045,z,.017,.028,.0025,screen,body)
    rounded_rect('DoorLockKeySlot',.2845,f-.0048,z,.005,.015,.001,chrome,body)
    rounded_rect('DoorLockSlotInner',.2845,f-.005,z,.0025,.011,.0005,black,body)
    for idx,(a,b) in enumerate([(-20,20)] if washer else [(-53,-18),(18,53)]):
        # Raised lips surround a dark curved grip recess in the inner shell.
        arc('HandleRecess_'+str(idx),ro-.020,df+.049,z,a,b,black,door,.0065)
        arc('HandleLip_'+str(idx),ro-.012,df+.052,z,a,b,soft,door,.0013)
    # Drawer seam, recessed grip, rounded LCD and touch buttons from exact SKU detail photos.
    rounded_rect('DrawerSeam',-.2315,f-.0012,.897,.204,.114,.005,inner,body,True)
    rounded_rect('DrawerHandleRecess',-.2325,f+.016,.873,.145,.030,.005,mats['recess'],body)
    line('DrawerHandleTopLip',[(-.301,f-.003,.886),(-.164,f-.003,.886)],.0011,soft if washer else mats['finish'],body)
    rounded_rect('ControlDisplay',.2155,f-.002,.910,.171,.044,.003,screen,body)
    lathe('ControlDialBezel',[(.038,f-.002),(.0405,f-.004),(.0405,f-.007),(.039,f-.011),(.037,f-.013)],chrome if not washer else black,body,.910)
    lathe('ControlDialFace',[(.0001,f-.014),(.025,f-.014),(.037,f-.012),(.038,f-.010),(.037,f-.008),(.0001,f-.008)],screen,body,.910)
    label('DialStandard','표준',.010,(0,f-.0148,.914),led,body)
    label('DialSubtext','세탁온도 40°C' if washer else '건조정도 표준',.0037,(0,f-.0148,.901),led,body)
    for i in range(4):
        x=(i-1.5)*.011;arc('DialOptionGlyph_'+str(i),.0015,f-.0145,.935,0,350,ink,body,.00022,x=x)
    for x in [-.08,.08]:
        arc('TouchButtonOutline',.012,f-.002,.910,0,360,ink,body,.00035,x=x)
    arc('PowerGlyph',.005,f-.0023,.910,-48,228,led,body,.0006,x=-.08);line('PowerStem',[(-.08,f-.0023,.918),(-.08,f-.0023,.910)],.0006,led,body)
    mesh('StartTriangle',[(.076,f-.0025,.904),(.076,f-.0025,.916),(.084,f-.0025,.910)],[(0,2,1)],led,body);line('PauseStem',[(.086,f-.0025,.904),(.086,f-.0025,.916)],.00065,led,body)
    names=['세탁','헹굼','탈수','물온도','예약'] if washer else ['절약건조','집중건조','건조시간','다림질알림','예약']
    for i,name in enumerate(names):
        x=.144+i*.0315;label('TouchLegend_'+str(i),name,.0043 if washer else .0037,(x,f-.0027,.898),led if i<3 else ink,body)
        for j in range(3):
            rounded_rect('LED_'+str(i)+'_'+str(j),x,f-.0027,.911+j*.004,.0017,.0017,.0005,led if j==1 else ink,body)
    label('OptionLegend','터보샷  부가기능' if washer else '콘덴서케어  부가기능',.0036,(.257,f-.0028,.925),ink,body)
    # LG logotype is built from vector strokes/text, no photographic face decal.
    logo=material('Brand print grey',(.68,.69,.69) if washer else (.27,.28,.28),.6,0);mats['brand_photo']=logo
    arc('BrandLGCircle',.007,f-.0025,.939,0,360,logo,body,.0006,x=-.311)
    line('BrandL',[(-.311,f-.0027,.944),(-.311,f-.0027,.935),(-.306,f-.0027,.935)],.0005,logo,body)
    label('BrandLG','LG',.010,(-.292,f-.0026,.939),logo,body)
    if washer:
        rounded_rect('LowerServiceHatch',-.207,f-.001,.0895,.168,.111,.009,mats['finish'],body);rounded_rect('ServiceHatchSeam',-.207,f-.0015,.0895,.169,.112,.009,inner,body,True)
    else:
        # Curved lower lint filter follows the circular aperture, rather than floating below it.
        verts=[];faces=[]
        for j,r in enumerate([.212,.226]):
            for i in range(65):a=math.radians(230+i*80/64);verts.append((r*math.cos(a),f+.013,z+r*math.sin(a)))
        faces=[(i,65+i,66+i,i+1) for i in range(64)];mesh('CurvedLintFilter',verts,faces,mats['filter'],body,'LintFilterAccess')
        for i in range(28):
            a=math.radians(233+i*74/27);r=.219;line('FilterVent_'+str(i),[(r*math.cos(a),f+.011,z+r*math.sin(a)-.002),((r+.005)*math.cos(a),f+.011,z+(r+.005)*math.sin(a)+.002)],.0007,inner,body)
    for side in [-1,1]:
        for yy in [-.19,.18]:
            points=[]
            for i in range(65):a=i*TAU/64;points.append((side*.3498,yy+.030*math.cos(a),.330+.008*math.sin(a)))
            points=[(side*.3495,p[1],p[2]) for p in points];line('SidePressedGrip',points,.0005,soft,body)
    mats['steel_photo']=steel;mats['perforated_photo']=perf
    return {'washer':washer,'center_height_m':z,'door_radius_m':ro,'drum_rear_m':.092,'native_correspondence':'smooth cosmetic surfaces correspond to named CAD parts; photo estimates only','photographic_decals_used':False}
