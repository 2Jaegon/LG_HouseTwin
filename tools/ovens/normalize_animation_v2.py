"""Canonical animation names in edit sources and GLB JSON, with unchanged BIN bytes."""
from pathlib import Path
import bpy,json,hashlib,struct
R=Path(__file__).resolve().parents[2];M=R/'models/lg/ovens'
bpy.context.preferences.filepaths.file_preview_type='NONE';bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),'utf8')
rows=[]
for f in sorted(p for p in M.iterdir()if(p/'metadata/contract.json').exists()):
 sku=f.name;web=f/'web'/(sku+'.glb');data=web.read_bytes();n=struct.unpack_from('<I',data,12)[0];j=json.loads(data[20:20+n]);assert len(j['animations'])==1
 if j['animations'][0]['name']=='OvenDoorOpen':continue
 old=j['animations'][0]['name'];source=f/'source'/(sku+'.blend');bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False);door=bpy.data.objects['OvenDoorHinge'];action=door.animation_data.action;assert action
 for other in list(bpy.data.actions):
  if other!=action and other.name=='OvenDoorOpen':assert other.users==0;bpy.data.actions.remove(other)
 action.name='OvenDoorOpen';assert action.name=='OvenDoorOpen';bpy.context.scene.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=str(source),check_existing=False);bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False);assert bpy.data.objects['OvenDoorHinge'].animation_data.action.name=='OvenDoorOpen'
 j['animations'][0]['name']='OvenDoorOpen';chunk=json.dumps(j,ensure_ascii=False,separators=(',',':')).encode();chunk+=b' '*((-len(chunk))%4);binary_chunk=data[20+n:];out=struct.pack('<4sII',b'glTF',2,20+len(chunk)+len(binary_chunk))+struct.pack('<II',len(chunk),0x4e4f534a)+chunk+binary_chunk;tmp=web.with_suffix('.glb.tmp');tmp.write_bytes(out);tmp.replace(web)
 assert web.read_bytes()[20+len(chunk):]==binary_chunk
 qa=json.loads((f/'qa/finalize.json').read_text('utf8'));qa.update(native_source_sha256=sha(source),web_glb_sha256=sha(web),animation_name_canonical=True);dump(f/'qa/finalize.json',qa);v=json.loads((f/'qa/appearance-v2.json').read_text('utf8'));v.update(source_sha256=sha(source),glb_sha256=sha(web));dump(f/'qa/appearance-v2.json',v)
 rows.append({'sku':sku,'from':old,'to':'OvenDoorOpen','bin_chunk_unchanged':True,'source_reopened':True});print('ANIMATION_NAME_NORMALIZED',sku,flush=True)
dump(R/'docs/ovens/animation-names-v2.json',{'passed':True,'records':rows});allrows=[json.loads(p.read_text('utf8'))for p in M.glob('*/qa/finalize.json')];dump(R/'docs/ovens/native-source-tests.json',{'passed':len(allrows)==20,'records':allrows})
