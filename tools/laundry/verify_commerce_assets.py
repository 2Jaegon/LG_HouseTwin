"""Blender checks for the two demo components; preserve the three R2 approved assets."""
from pathlib import Path
import bpy,json,struct,hashlib,subprocess
from mathutils import Vector
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';rows=[]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for sku in ['FG24EN','RG20GN']:
 m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));gid=m['geometry_group'];p=M/'groups'/gid/'source'/(gid+'.blend');bpy.ops.wm.open_mainfile(filepath=str(p));assert bpy.data.objects.get('DoorHinge');assert all(i.packed_file for i in bpy.data.images if i.type!='RENDER_RESULT');assert all(f.packed_file for f in bpy.data.fonts if f.filepath!='<builtin>')
 row={'sku':sku,'group':gid,'blend_reopened':True,'resources_packed':True,'appearance_approved':False,'mechanical_motion_verified':False,'glb':{}}
 for kind in ['closed','interactive','open']:
  p=M/sku/'web'/f'{sku}-{kind}.glb';b=p.read_bytes();n=struct.unpack_from('<I',b,12)[0];g=json.loads(b[20:20+n]);assert any(x.get('name')=='DoorHinge' for x in g['nodes']);assert len(g['images'])>=2 and all('bufferView' in x for x in g['images']);assert bool(g.get('animations'))==(kind=='interactive');assert any(x.get('normalTexture') for x in g['materials']);assert any('KHR_materials_transmission' in x.get('extensions',{}) for x in g['materials']);row['glb'][kind]={'sha256':sha(p),'bytes':len(b),'textures_embedded':True,'independent_door_node':True,'clip':bool(g.get('animations'))}
 qa=M/sku/'qa/glb.json';q=json.loads(qa.read_text('utf8'));q.update(appearance_revision='r3-demo',appearance_approved=False,preview_pose_is_not_mechanical_maximum=True);qa.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8');row['reimported_closed_size_m']=q['bounds_m']['size'];row['pipeline_error_mm']=max(abs(a-b/1000)*1000 for a,b in zip(q['bounds_m']['size'],[700,m['outer_dimensions_mm']['depth'],990]));assert row['pipeline_error_mm']<1;rows.append(row)
preserved=[]
for sku in ['FX25GAR','FX25EAR','RD20ENER']:
 for kind in ['closed','interactive','open']:
  p=M/sku/'web'/f'{sku}-{kind}.glb';rel=p.relative_to(R).as_posix();before=subprocess.run(['git','show','1839311:'+rel],cwd=R,capture_output=True,check=True).stdout;assert hashlib.sha256(before).hexdigest()==sha(p);preserved.append(rel)
for item in json.loads((R/'docs/laundry/commerce-lineage.json').read_text('utf8')):
 for b in item['baseline']:assert sha(Path(b['path']))==b['sha256']
report={'passed':True,'component_skus':2,'derived_geometry_groups':2,'appearance_approved_component_skus':0,'r2_web_assets_preserved':preserved,'baseline_cad_unchanged':True,'pipeline_tolerance_mm':1,'manufacturer_tolerance':False,'rows':rows};(R/'docs/laundry/commerce-asset-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8');print(json.dumps({'passed':True,'component_skus':2,'r2_assets_preserved':len(preserved)}))
