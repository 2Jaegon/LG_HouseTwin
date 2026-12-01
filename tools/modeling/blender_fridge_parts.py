"""Shared mesh construction only; no implicit scene/file operations on import."""
import bpy,bmesh
from mathutils import Vector,Matrix
def material(name,v):
 color,rough,metal,trans,alpha=v;mat=bpy.data.materials.new(name);mat.use_nodes=True;n=mat.node_tree.nodes['Principled BSDF'];n.inputs['Base Color'].default_value=(*color,1)
 for key,val in [('Roughness',rough),('Metallic',metal),('Transmission Weight',trans),('Alpha',alpha)]:n.inputs[key].default_value=val
 if alpha<1:mat.surface_render_method='BLENDED'
 mat.diffuse_color=(*color,alpha);return mat
def box(id,a,b):
 a,b=Vector(a)*.001,Vector(b)*.001;bpy.ops.mesh.primitive_cube_add(size=1,location=(a+b)*.5);o=bpy.context.object;o.name=id;o.dimensions=b-a;bpy.ops.object.transform_apply(location=False,rotation=False,scale=True);return o
def prism(id,pts,lo,hi,axis):
 vertices=[]
 for bound in [lo,hi]:
  for a,b in pts:vertices.append(tuple(v*.001 for v in ([a,bound[1],b] if axis==1 else [bound[0],a,b] if axis==0 else [a,b,bound[2]])))
 n=len(pts);faces=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)];mesh=bpy.data.meshes.new(id);mesh.from_pydata(vertices,[],faces);mesh.update();bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(mesh);bm.free();o=bpy.data.objects.new(id,mesh);bpy.context.collection.objects.link(o);return o
def subtract(o,tool):
 bpy.context.view_layer.objects.active=o;mod=o.modifiers.new('Reference hollow/profile','BOOLEAN');mod.operation='DIFFERENCE';mod.solver='EXACT';mod.object=tool;bpy.ops.object.modifier_apply(modifier=mod.name);bpy.data.objects.remove(tool,do_unlink=True)
def parent_keep(o,parent):
 bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=parent;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=parent.matrix_world.inverted()@w
def detail(p):
 shape=p.get('shape');axis=1 if shape=='profile_xz' else 0 if shape=='profile_yz' else 2;a,b=p['lo'],p['hi'];o=prism(p['id'],p['profile_mm'],a,b,axis) if shape else box(p['id'],a,b)
 for pts in p.get('holes',[]):
  lo=a.copy();hi=b.copy();lo[axis]-=1;hi[axis]+=1;subtract(o,prism('TEMP_HOLE',pts,lo,hi,axis))
 if p.get('bevel_mm'):mod=o.modifiers.new('Estimated molded radius','BEVEL');mod.width=p['bevel_mm']*.001;mod.segments=3;o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 return o
def fit_existing(o,lo,hi):
 w=o.matrix_world.copy();iw=w.inverted();vs=[w@v.co for v in o.data.vertices];a=[min(v[i] for v in vs)*1000 for i in range(3)];b=[max(v[i] for v in vs)*1000 for i in range(3)]
 for v in o.data.vertices:
  x=w@v.co;v.co=iw@Vector([(lo[i]+(x[i]*1000-a[i])*(hi[i]-lo[i])/(b[i]-a[i]))*.001 for i in range(3)])
