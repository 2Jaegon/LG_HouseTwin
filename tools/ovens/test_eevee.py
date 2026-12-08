from pathlib import Path
import bpy
R=Path(__file__).resolve().parents[2]
bpy.ops.wm.open_mainfile(filepath=str(R/'models/lg/ovens/MLJ39HW/source/MLJ39HW.blend'))
s=bpy.context.scene;s.render.engine='BLENDER_EEVEE';s.render.resolution_x=400;s.render.resolution_y=320;s.render.resolution_percentage=100
cam=bpy.data.cameras.new('Test');o=bpy.data.objects.new('Test',cam);s.collection.objects.link(o);o.location=(1,-1.8,.6)
from mathutils import Vector
o.rotation_euler=(Vector((0,0,.16))-o.location).to_track_quat('-Z','Y').to_euler();s.camera=o;cam.type='ORTHO';cam.ortho_scale=1.1;s.render.filepath=str(R/'tmp/eevee-test.png');bpy.ops.render.render(write_still=True)
