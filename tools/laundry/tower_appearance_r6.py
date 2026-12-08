"""Exact-photo local W cosmetic details; all local dimensions are display estimates."""
import bpy,math
from appearance_parts import mesh,line,lathe,arc

def washer_rear(body,z,steel,perforated):
    # W2421 photo08: three broad triangular lobes, not a many-lobed wheel.
    def yy(r,a):
        blend=(.5+.5*math.cos(3*(a-math.pi/6)))**2
        return .092-.026*math.sin(math.pi*min(r/.226,1))*(.25+.75*blend)
    seg=180;rings=32;verts=[]
    for j in range(rings+1):
        r=.001+.225*j/rings
        for i in range(seg):
            a=math.tau*i/seg;verts.append((r*math.cos(a),yy(r,a),z+r*math.sin(a)))
    faces=[(j*seg+i,(j+1)*seg+i,(j+1)*seg+(i+1)%seg,j*seg+(i+1)%seg) for j in range(rings) for i in range(seg)]
    mesh('Washer_WThreeWingRear',verts,faces,steel,body,'Washer_DrumBack')
    for idx,deg in enumerate([90,210,330]):
        vertices=[];nr,na=14,40
        for j in range(nr+1):
            r=.148+.074*j/nr
            for i in range(na+1):
                a=math.radians(deg-31+62*i/na);vertices.append((r*math.cos(a),yy(r,a)-.0012,z+r*math.sin(a)))
        faces=[(j*(na+1)+i,(j+1)*(na+1)+i,(j+1)*(na+1)+i+1,j*(na+1)+i+1) for j in range(nr) for i in range(na)]
        mesh('Washer_WPerforatedSector_'+str(idx),vertices,faces,perforated,body,'Washer_DrumRearEmboss',uv=True)
    lathe('Washer_WCentreHub',[(.001,.038),(.021,.038),(.029,.043),(.033,.055),(.028,.068),(.001,.068)],steel,body,z)

def course_icon(name,index,x,y,z,ink,body):
    if index in [0,3,4]:
        pts=[(-.005,.004),(-.002,.006),(0,.004),(.002,.006),(.005,.004),(.007,.001),(.004,-.001),(.003,.001),(.003,-.005),(-.003,-.005),(-.003,.001),(-.004,-.001),(-.007,.001),(-.005,.004)]
        line(name,[(x+xx,y,z+zz) for xx,zz in pts],.00030,ink,body)
    elif index==1:
        arc(name,.0055,y,z,0,360,ink,body,.00030,x=x)
        line(name+'A',[(x-.002,y,z-.002),(x,y,z+.003),(x+.002,y,z-.002)],.00025,ink,body)
    elif index==2:
        line(name,[(x-.006,y,z-.004),(x-.005,y,z+.004),(x+.005,y,z+.004),(x+.006,y,z-.004),(x-.006,y,z-.004)],.00030,ink,body)
        for zz in [-.001,.002]:line(name+str(zz),[(x-.004,y,z+zz),(x+.004,y,z+zz)],.00025,ink,body)
    else:
        line(name,[(x-.005,y,z),(x-.005,y,z-.004),(x+.005,y,z-.004),(x+.005,y,z),(x+.003,y,z),(x+.003,y,z+.004),(x-.003,y,z+.004),(x-.003,y,z),(x-.005,y,z)],.00030,ink,body)

def cycles_backface_preview():
    # Cycles ignores raster back-face culling. Reproduce the delivered GLTF's
    # single-sided material in QA only; never export this shader substitution.
    for m in bpy.data.materials:
        if not m.use_nodes or not m.use_backface_culling:continue
        if 'Clear viewing glass approximation' not in m.name:continue
        nodes=m.node_tree.nodes;links=m.node_tree.links;surface=nodes.get('Material Output').inputs['Surface']
        original=surface.links[0].from_socket
        geometry=nodes.new('ShaderNodeNewGeometry');transparent=nodes.new('ShaderNodeBsdfTransparent');mix=nodes.new('ShaderNodeMixShader')
        links.new(geometry.outputs['Backfacing'],mix.inputs[0]);links.new(original,mix.inputs[1]);links.new(transparent.outputs['BSDF'],mix.inputs[2]);links.new(mix.outputs[0],surface)
