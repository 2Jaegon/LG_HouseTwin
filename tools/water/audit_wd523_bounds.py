import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
R=Path(__file__).resolve().parents[2];F=R/'models/lg/water-purifiers/WD523VCT';G=F/'web/WD523VCT.glb'
bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(G))
recipe=json.loads((F/'source/cad-recipe.json').read_text('utf8'));rows=[]
for p in recipe['parts']:
 o=bpy.data.objects.get(p['name'])
 if not o:continue
 pts=[o.matrix_world@Vector(v) for v in o.bound_box];size=[(max(v[i] for v in pts)-min(v[i] for v in pts))*1000 for i in range(3)]
 expected=p['size_xyz_mm'];error=max(abs(a-b) for a,b in zip(size,expected));rows.append(dict(part=p['name'],cad_xyz_mm=expected,glb_reimport_xyz_mm=size,max_error_mm=error,within_0_1mm=error<=.1))
assert all(x['within_0_1mm'] for x in rows),rows
out=dict(sku='WD523VCT',scope='CAD recipe mesh bounds only; photo-derived details not official dimensions',glb_sha256=hashlib.sha256(G.read_bytes()).hexdigest(),rows=rows)
(R/'docs/water/WD523VCT-review/dimension-audit.json').write_text(json.dumps(out,indent=2),'utf8')
