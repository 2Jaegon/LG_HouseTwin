"""Full-width control-panel comparison, from each delivered GLB, not the BLEND source."""
from pathlib import Path
import bpy,json
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
def aim(o,target):o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler()
for sku in ['FX25GAR','FX25EAR','RD20ENER']:
    bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(M/sku/'web'/f'{sku}-interactive.glb'));scene=bpy.context.scene;door=bpy.data.objects['DoorHinge'];door.animation_data_clear();door.rotation_mode='XYZ';door.rotation_euler.z=0
    scene.world=bpy.data.worlds.new('Panel studio');scene.world.use_nodes=True;scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(.8,.8,.8,1);scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=.18
    scene.render.engine='CYCLES';scene.cycles.samples=48;scene.cycles.use_denoising=True;scene.render.resolution_x=1400;scene.render.resolution_y=300;scene.render.resolution_percentage=100;scene.render.film_transparent=True;scene.render.image_settings.color_mode='RGBA';scene.view_settings.view_transform='AgX'
    for loc,power,size in [((1.6,-2.4,2.4),180,2.3),((-1.9,-1.8,1.3),140,1.5),((0,.3,2.7),70,1.4)]:
        bpy.ops.object.light_add(type='AREA',location=loc);o=bpy.context.object;o.data.energy=power;o.data.shape='DISK';o.data.size=size;aim(o,(0,0,.5))
    bpy.ops.object.camera_add(location=(0,-3,.91));cam=bpy.context.object;scene.camera=cam;cam.data.type='ORTHO';cam.data.ortho_scale=.76;aim(cam,(0,-.365,.91));scene.render.filepath=str(M/sku/'qa/control-panel.png');bpy.ops.render.render(write_still=True)
    p=M/sku/'qa/glb.json';d=json.loads(p.read_text('utf8'));d['renders']=[v for v in d['renders'] if v['file']!='control-panel.png'];d['renders'].append({'file':'control-panel.png','preview_angle':0,'detail':True,'reimported_from_glb':True,'camera_position_m':[0,-3,.91],'ortho_scale_m':.76});p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n','utf8')
print('CONTROL_PANEL_REIMPORT_QA_COMPLETE')
