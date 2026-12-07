"""Match WD522MC's amended CAD: display/control marks are printed, not raised boxes."""
import bpy
from pathlib import Path
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD522MC'
bpy.ops.wm.open_mainfile(filepath=str(F/'source/WD522MC.blend'))
objects=[o for o in bpy.context.scene.objects if any(o.name.startswith(n) for n in ['DeskDisplay','DeskControlIcon','DeskControlSeam','DeskDispenseIcon'])]
assert len(objects)==8
for o in objects:bpy.data.objects.remove(o,do_unlink=True)
bpy.ops.wm.save_as_mainfile(filepath=str(F/'source/WD522MC.blend'))
bpy.ops.export_scene.gltf(filepath=str(F/'web/WD522MC.glb'),export_format='GLB',export_yup=True,export_extras=True,export_animations=True)
