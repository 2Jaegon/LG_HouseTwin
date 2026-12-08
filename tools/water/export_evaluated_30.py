"""Preserve existing source detail in GLB by exporting evaluated modifiers."""
import bpy,json,hashlib,shutil
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/water-purifiers';D=R/'docs/water/evaluated-30';D.mkdir(exist_ok=True);records=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def meshstats(evaluated=False):
 graph=bpy.context.evaluated_depsgraph_get();out={}
 for o in bpy.context.scene.objects:
  if o.type!='MESH':continue
  obj=o.evaluated_get(graph) if evaluated else o;mesh=obj.to_mesh() if evaluated else obj.data;mesh.calc_loop_triangles()
  points=[obj.matrix_world@v.co for v in mesh.vertices]
  out[o.name]=dict(triangles=len(mesh.loop_triangles),bounds=[[min(v[i] for v in points) for i in range(3)],[max(v[i] for v in points) for i in range(3)]])
  if evaluated:obj.to_mesh_clear()
 return out
for p in sorted(M.glob('*/metadata/contract.json')):
 c=json.loads(p.read_text('utf8'));s=c['sku'];F=M/s;S=F/'source';G=F/'web'/(s+'.glb');B=S/(s+'.blend');Q=D/s;Q.mkdir(exist_ok=True)
 backup=S/'before-evaluated-export'
 if backup.exists() and not (Q/'result.json').exists():shutil.copy2(backup/G.name,G)
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G));before=meshstats();old=sha(G);before_pivots={o.name:[[float(v) for v in row] for row in o.matrix_world] for o in bpy.context.scene.objects if o.type=='EMPTY'}
 bpy.ops.wm.open_mainfile(filepath=str(B));bpy.context.view_layer.update();expected=meshstats(True);raw=meshstats();mods={o.name:[m.type for m in o.modifiers if m.show_viewport] for o in bpy.context.scene.objects if o.type=='MESH' and o.modifiers};empties={o.name:list(o.matrix_world) for o in bpy.context.scene.objects if o.type=='EMPTY'}
 changed=any(name not in before or before[name]['triangles']!=v['triangles'] for name,v in expected.items())
 if changed:
  backup.mkdir(exist_ok=True)
  if not (backup/G.name).exists():shutil.copy2(G,backup/G.name)
  bpy.ops.export_scene.gltf(filepath=str(G),export_format='GLB',export_yup=True,export_extras=True,export_animations=True,export_apply=True)
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G));bpy.context.view_layer.update();after=meshstats();assert set(expected)==set(after),(s,'mesh names')
 assert all(v['triangles']==after[n]['triangles'] for n,v in expected.items()),(s,'evaluated triangle mismatch')
 delta=max(abs(a-b) for n,v in expected.items() for av,bv in zip(v['bounds'],after[n]['bounds']) for a,b in zip(av,bv));assert delta<1e-5,(s,delta)
 for name,matrix in before_pivots.items():
  o=bpy.data.objects[name];assert max(abs(matrix[i][j]-o.matrix_world[i][j]) for i in range(4) for j in range(4))<1e-5,(s,name,'pivot changed')
 r=dict(sku=s,glb_changed=changed,source_blend_sha256=sha(B),before_glb_sha256=old,glb_sha256=sha(G),modifiers=mods,before_triangles=sum(v['triangles'] for v in before.values()),evaluated_source_triangles=sum(v['triangles'] for v in expected.values()),final_triangles=sum(v['triangles'] for v in after.values()),max_bounds_error_mm=delta*1000,pivots_preserved=True,glb_reimported=True,appearance_pass=False,physical_installation_verified=False)
 (Q/'result.json').write_text(json.dumps(r,indent=2),'utf8');records.append(r);(D/'results.json').write_text(json.dumps(records,indent=2),'utf8');print('VERIFIED',s,changed,flush=True)
 scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=4;scene.cycles.use_denoising=True;scene.render.resolution_x=420;scene.render.resolution_y=420;scene.render.resolution_percentage=100
 if scene.world is None:scene.world=bpy.data.worlds.new('QAWorld')
 scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.75,.75,.75,1);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.8
 bpy.ops.object.light_add(type='AREA',location=(-2,-3,4));bpy.context.object.data.energy=500;bpy.context.object.data.size=3;bpy.ops.object.camera_add();cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO'
 lo=Vector([min(v['bounds'][0][i] for v in after.values()) for i in range(3)]);hi=Vector([max(v['bounds'][1][i] for v in after.values()) for i in range(3)]);center=(lo+hi)/2;scale=max(hi-lo)*1.25
 views=[('front',(0,-3,0),center,scale),('side',(3,0,0),center,scale),('threequarter',(2,-3,1),center,scale)]
 if c['placement']=='under_sink':views += [('upper',(1,-2,.7),Vector((0,-.06,.14)),.5),('lower',(1,-2,.7),Vector((0,.1,-.48)),.7)]
 for name,offset,target,z in views:
  cam.location=target+Vector(offset);cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=z;scene.render.filepath=str(Q/(name+'.png'));bpy.ops.render.render(write_still=True)
