"""Read-only Blender QA of the existing actual GLB; no asset/source regeneration.

Dense sampling covers the requested interval for visualization QA only. It is
explicitly not a continuous collision proof or a manufacturer-path validation.
"""
from pathlib import Path
import bpy, json, hashlib, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

R=Path(__file__).resolve().parents[2]
M=R/'models/lg/refrigerators/T876MEE1H1.CKOR'
asset=M/'web/T876MEE1H1-interactive.glb'
digest=hashlib.sha256(asset.read_bytes()).hexdigest()
spec=json.loads((M/'metadata/parts-motion.json').read_text('utf8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(asset))
# Source actions are not replayed together with direct joint control.
for o in bpy.data.objects:
    if o.animation_data: o.animation_data_clear()
for id in [*spec['hinges'],spec['mullion']['node']]:
    # glTF imports quaternion-mode joints. Euler assignments alone do not move them.
    bpy.data.objects[id].rotation_mode='XYZ'

def pose(left,right):
    for id,h in spec['hinges'].items():
        bpy.data.objects[id].rotation_euler=(0,0,0)
    bpy.data.objects['door_upper_left'].rotation_euler.z=math.radians(-left)
    bpy.data.objects['door_upper_right'].rotation_euler.z=math.radians(right)
    bpy.data.objects[spec['mullion']['node']].rotation_euler.z=math.radians(min(left/25,1)*spec['mullion']['fold_deg'])
    bpy.context.view_layer.update()

pose(0,0)
fixed_ids=['BodyCaseReused','upper_left','upper_right','upper_floor','upper_ceiling','upper_back','upper_control_header']
fixed_ids += [p['id'] for p in spec['parts'] if p['id'].startswith('shelf_') and p['parent'] is None]
moving={}
for id in ['door_upper_left','door_upper_right']:
    h=spec['hinges'][id]
    names=h['baseline']+[p['id'] for p in spec['parts'] if p['parent']==id]
    if id=='door_upper_right':
        names+=spec['hinges']['door_magic_right']['baseline']+[p['id'] for p in spec['parts'] if p['parent']=='door_magic_right']
    moving[id]=[n for n in names if not n.endswith('Seal')]

geometry={}
for id in set(fixed_ids+moving['door_upper_left']+moving['door_upper_right']):
    o=bpy.data.objects[id]
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=e.to_mesh()
    geometry[id]=([v.co.copy() for v in mesh.vertices],[list(p.vertices) for p in mesh.polygons])
    e.to_mesh_clear()

def world_geometry(id):
    o=bpy.data.objects[id];vs,polys=geometry[id]
    verts=[o.matrix_world@v for v in vs]
    lo=Vector([min(v[i] for v in verts) for i in range(3)])
    hi=Vector([max(v[i] for v in verts) for i in range(3)])
    return verts,polys,lo,hi

fixed={}
for id in fixed_ids:
    vs,ps,lo,hi=world_geometry(id);fixed[id]=(BVHTree.FromPolygons(vs,ps),lo,hi)
issues=[];rows=[];step=.5
initial={id:bpy.data.objects[id].location.copy() for id in spec['hinges']}
max_step=0
for mode in ['left_only','right_only','both']:
    previous={};narrow=0;envelope_lo=Vector((1e9,1e9,1e9));envelope_hi=-envelope_lo
    for n in range(271):
        deg=n*step;pose(deg if mode!='right_only' else 0,deg if mode!='left_only' else 0)
        names=moving['door_upper_left'] if mode=='left_only' else moving['door_upper_right'] if mode=='right_only' else moving['door_upper_left']+moving['door_upper_right']
        for id in spec['hinges']:
            assert (bpy.data.objects[id].location-initial[id]).length<1e-9,'Pivot jumped'
        for id in names:
            vs,ps,lo,hi=world_geometry(id)
            envelope_lo=Vector([min(envelope_lo[i],lo[i]) for i in range(3)])
            envelope_hi=Vector([max(envelope_hi[i],hi[i]) for i in range(3)])
            if id in previous:
                max_step=max(max_step,max((a-b).length for a,b in zip(vs,previous[id])))
            previous[id]=vs
            candidates=[k for k,(_,a,b) in fixed.items() if all(hi[i]>a[i]+1e-7 and lo[i]<b[i]-1e-7 for i in range(3))]
            if candidates:
                t=BVHTree.FromPolygons(vs,ps)
                for k in candidates:
                    narrow+=1
                    if t.overlap(fixed[k][0]):issues.append(dict(mode=mode,deg=deg,moving=id,fixed=k))
        if n%90==0: print('T876_SWEEP',mode,deg,'issues',len(issues),flush=True)
    rows.append(dict(mode=mode,samples=271,step_deg=step,range_deg=[0,135],
        triangle_surface_tests=narrow,modeled_envelope_CAD_m=[list(envelope_lo),list(envelope_hi)]))

assert max_step>.001,'No actual mesh movement observed during sweep'
report=dict(sku=spec['sku'],passed=not issues,source_glb='web/'+asset.name,source_sha256=digest,
    application='Blender 5.3 actual GLB import',runs=rows,total_samples=813,
    maximum_observed_vertex_step_mm=max_step*1000,hinge_local_position_jumps=False,
    surface_crossings=issues,continuous_physical_sweep_certified=False,
    installation_approval=False,
    scope='Dense visualization samples across entire 0..135 interval; selected visible upper doors/storage versus fixed case/liner/shelf surfaces. Excludes seals, intended hinge contact, unsampled times, door-to-door contacts and site obstacles. No factory path evidence. Surface tests are not volumetric containment proof.')
(M/'qa/visual-sweep.json').write_text(json.dumps(report,indent=2)+'\n','utf8')

scene=bpy.context.scene;scene.render.engine='CYCLES';scene.cycles.samples=24
scene.cycles.use_denoising=True;scene.render.threads_mode='FIXED';scene.render.threads=2
scene.render.resolution_x=640;scene.render.resolution_y=640;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG';scene.world=bpy.data.worlds.new('QA neutral')
scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs[0].default_value=(1,1,1,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.7
scene.view_settings.view_transform='AgX'
for loc,power in [((-3,-3,5),650),((3,1,4),450)]:
    bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.size=4
    o.rotation_euler=(Vector((0,0,.9))-o.location).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.camera_add(location=(0,-.15,6));cam=bpy.context.object;cam.rotation_euler=(0,0,0)
cam.data.type='ORTHO';cam.data.ortho_scale=3;scene.camera=cam
for deg in [0,45,90,135]:
    pose(deg,deg);scene.render.filepath=str(M/'qa'/f'top-{deg:03d}.png');bpy.ops.render.render(write_still=True)
assert hashlib.sha256(asset.read_bytes()).hexdigest()==digest
(M/'qa/top-motion-review.json').write_text(json.dumps(dict(source_glb='web/'+asset.name,
    source_sha256=digest,source_unchanged=True,angles_deg=[0,45,90,135],same_orthographic_camera=True,
    camera_CAD_m=[0,-.15,6],ortho_scale_m=3,source_saved=False,glb_exported=False,
    hinge_path_category='visualization_estimate',not_installation_validation=True),indent=2)+'\n','utf8')
print('T876_EXISTING_GLB_TOP_REVIEW',json.dumps(dict(surface_issues=len(issues),renders=4,source_unchanged=True)),flush=True)
