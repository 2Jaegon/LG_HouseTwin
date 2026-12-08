"""Correct only proven sRGB/linear mapping errors; never infer product geometry."""
import bpy,json,hashlib,shutil,math
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water/completion-30';records=[]
def linear(v):return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def bounds():
 bpy.context.view_layer.update()
 return {o.name: [[min((o.matrix_world@Vector(v))[i] for v in o.bound_box) for i in range(3)],[max((o.matrix_world@Vector(v))[i] for v in o.bound_box) for i in range(3)]] for o in bpy.context.scene.objects if o.type=='MESH'}
def import_glb(path):
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(path));return bounds()
for p in sorted(M.glob('*/metadata/contract.json')):
 c=json.loads(p.read_text('utf8'));s=c['sku'];F=M/s;S=F/'source';G=F/'web'/(s+'.glb');B=S/(s+'.blend');Q=F/'qa/completion-30';Q.mkdir(exist_ok=True)
 before=import_glb(G);old=hashlib.sha256(G.read_bytes()).hexdigest();bpy.ops.wm.open_mainfile(filepath=str(B));edits=[]
 h=c['finish']['hex_approx'].lstrip('#');raw=[int(h[i:i+2],16)/255 for i in (0,2,4)];correct=[linear(v) for v in raw]
 for mat in bpy.data.materials:
  if mat.name!='SKU_'+s or not mat.users or not mat.use_nodes:continue
  node=mat.node_tree.nodes.get('Principled BSDF')
  if node and not node.inputs['Base Color'].is_linked and all(abs(a-b)<1e-5 for a,b in zip(node.inputs['Base Color'].default_value,raw)):
   edits.append(dict(material=mat.name,before=list(node.inputs['Base Color'].default_value),after=correct+[1],reason='Stored sRGB channel values were used directly as linear shader inputs'))
   node.inputs['Base Color'].default_value=(*correct,1);mat.diffuse_color=(*correct,1)
 if edits:
  backup=S/'before-completion30';backup.mkdir(exist_ok=False);shutil.copy2(B,backup/B.name);shutil.copy2(G,backup/G.name)
  bpy.ops.wm.save_as_mainfile(filepath=str(B));bpy.ops.export_scene.gltf(filepath=str(G),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
 bpy.ops.wm.open_mainfile(filepath=str(B));blend_nodes=sorted(o.name for o in bpy.context.scene.objects if o.type=='EMPTY')
 after=import_glb(G);assert set(before)==set(after),(s,'mesh names changed')
 delta=max(abs(a-b) for name in before for veca,vecb in zip(before[name],after[name]) for a,b in zip(veca,vecb));assert delta<1e-6,(s,delta)
 nodes=sorted(o.name for o in bpy.context.scene.objects if o.type=='EMPTY');assert set(blend_nodes)<=set(nodes),(s,'missing nodes')
 scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.resolution_x=420;scene.render.resolution_y=420;scene.render.resolution_percentage=100;scene.render.film_transparent=False
 if scene.world is None:scene.world=bpy.data.worlds.new('QAWorld')
 scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.75,.75,.75,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
 bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=500;bpy.context.object.data.size=3
 bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO'
 lo=Vector([min(v[0][i] for v in after.values()) for i in range(3)]);hi=Vector([max(v[1][i] for v in after.values()) for i in range(3)]);center=(lo+hi)/2;scale=max(hi-lo)*1.25
 views=[('front',Vector((0,-3,0)),center,scale),('side',Vector((3,0,0)),center,scale),('threequarter',Vector((2,-3,1)),center,scale)]
 if c['placement']=='under_sink':views += [('upper',Vector((1,-2,.7)),Vector((0,-.06,.14)),.5),('lower',Vector((1,-2,.7)),Vector((0,.1,-.48)),.7)]
 for name,offset,target,z in views:
  cam.location=target+offset;cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=z;scene.render.filepath=str(Q/(name+'.png'));bpy.ops.render.render(write_still=True)
 result=dict(sku=s,material_edits=edits,geometry_unchanged=True,max_bounds_delta_mm=delta*1000,source_reopened=True,glb_reimported=True,empty_nodes_preserved=True,old_glb_sha256=old,glb_sha256=hashlib.sha256(G.read_bytes()).hexdigest(),colorimetry_verified=False,appearance_score=None,appearance_pass=False,editor_pass=False)
 (Q/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8');records.append(result);(D/'material-results.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),'utf8');print('FINISH',s,len(edits),flush=True)
