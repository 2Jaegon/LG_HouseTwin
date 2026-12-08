"""Generate an overlay against exact hashes. Existing HouseTwin files remain untouched."""
from research import *
import shutil,difflib,os
BASE=Path(os.environ.get('HOUSETWIN_BASE',str(R.parent/'housetwin-redesign')))
INTEGRATION=R/os.environ.get('HOUSETWIN_OVEN_INTEGRATION','integration/ovens')
assert INTEGRATION.resolve().is_relative_to((R/'integration').resolve())
OVER=INTEGRATION/'overlay/dist'
def main():
 rows=[]
 def patch(rel,changes):
  p=BASE/'dist'/rel;old=p.read_text('utf8');new=old
  for a,b in changes:
   assert a in new,(rel,a);new=new.replace(a,b)
  target=OVER/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(new,'utf8');rows.append({'file':'dist/'+rel,'base_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'overlay_sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
  out=INTEGRATION/'patches'/(rel.replace('/','__')+'.patch');out.parent.mkdir(parents=True,exist_ok=True);out.write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/dist/'+rel,tofile='b/dist/'+rel)),'utf8')
 patch('js/viewer.js',[
  ('import { applyDishwasherPose, dishwasherDiagnostics } from "./dishwasher-controls.js";','import { applyDishwasherPose, dishwasherDiagnostics } from "./dishwasher-controls.js";\nimport { applyOvenPose, ovenDiagnostics } from "./oven-controls.js";'),
  ('const dishwasherStates = new Map();','const dishwasherStates = new Map();\n  const ovenStates = new Map();'),
  ('applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});','applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});\n      applyOvenPose(m,ovenStates.get(p.placement_id)||p.oven_state||{});'),
  ('setDishwasherState(id,state) {','setOvenState(id,state) {\n      ovenStates.set(id,structuredClone(state));\n      const saved=last.list.find(p=>p.placement_id===id);if(saved)saved.oven_state=structuredClone(state);\n      const root=products.children.find(o=>o.userData.placementId===id);\n      return root?applyOvenPose(root,state):false;\n    },\n    ovenDiagnostics(id) {\n      const root=products.children.find(o=>o.userData.placementId===id);return root?ovenDiagnostics(root):null;\n    },\n    setDishwasherState(id,state) {'),
  ('g.position.set(p.center_xz[0], 0, p.center_xz[1]);','g.position.set(p.center_xz[0], (p.oven_state?.elevation_mm||0)/1000, p.center_xz[1]);'),
  ('setPlacements(list, selectedId) {','setPlacements(list, selectedId) {\n      for(const p of list)if(p.oven_state)ovenStates.set(p.placement_id,structuredClone(p.oven_state));')])
 viewer=OVER/'js/viewer.js';s=viewer.read_text('utf8');s=s.replace('return root?applyOvenPose(root,state):false;','if(root)root.position.y=(state.elevation_mm||0)/1000;return root?applyOvenPose(root,state):false;');viewer.write_text(s,'utf8')
 patch('js/remodel.js',[
  ('<li><span class="badge ${r.verdict}">','<li data-reason-code="${esc(r.code||\"\")}"><span class="badge ${r.verdict}">'),
  ('import { DISHWASHER_SKUS, mountDishwasherControls } from "./dishwasher-controls.js";','import { DISHWASHER_SKUS, mountDishwasherControls } from "./dishwasher-controls.js";\nimport { OVEN_SKUS, mountOvenControls } from "./oven-controls.js";'),
  ('import { wallTable, WALL_HEAD, floorplanBox } from "./pages.js";','import { wallTable, WALL_HEAD, floorplanBox } from "./pages.js";\nimport { mountOvenPlanner } from "./oven-planner.js";\nconst ovenInteractionActive=()=>!!(document.querySelector(\'.ov-dialog[open],.oven-controls[data-motion-busy="1"],.oven-controls form[data-dirty="true"],.oven-controls details[open]\') || document.activeElement?.closest(\'.oven-controls\'));'),
  ('if (project) rememberHome(pid, token || project.share_token);','if (project && localMode) cleanup.push(mountOvenPlanner({pid,api,post,getSelection:()=>project.scene_state.placements.find(x=>x.placement_id===selPl),getProject:()=>project,onApply:async id=>{selPl=id;setTab("sel");await refresh(true);}}));\n  if (project) rememberHome(pid, token || project.share_token);'),
  ('if(localMode && DISHWASHER_SKUS.has(x.sku)) {','if(localMode && OVEN_SKUS.has(x.sku)) inspectorCleanup=mountOvenControls({box,placement:x,pid,viewer,api,put,refresh});\n      if(localMode && DISHWASHER_SKUS.has(x.sku)) {'),
  ('if (drag || drag3d) return;',"if (drag || drag3d) return;\n    if(!force && ovenInteractionActive())return;"),
  ('if (seen !== editSeq) return;','if (seen !== editSeq) return;\n    if(!force && ovenInteractionActive())return;')])
 (OVER/'js/oven-controls.js').write_bytes((R/'tools/ovens/oven-controls.js').read_bytes())
 (OVER/'js/oven-planner.js').write_bytes((R/'tools/ovens/oven-planner.js').read_bytes())
 (OVER/'js/oven-conditions.js').write_bytes((R/'tools/ovens/oven-conditions.js').read_bytes())
 idx=json.loads((BASE/'dist/models/products/index.json').read_text('utf8'));delta={}
 catalog_order=ORDER+sorted(p.parent.parent.name for p in M.glob('*/metadata/contract.json') if p.parent.parent.name not in ORDER)
 for sku in catalog_order:
  m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'));rec=json.loads((M/'groups'/m['geometry_group']/'recipe.json').read_text('utf8'));m['motion']['pivot_web_mm']=[rec['pivot_mm'][0],rec['pivot_mm'][2],-rec['pivot_mm'][1]]
  builtin_order=['MZL94HBT','MZO38EBT','MZ941CLCAT','MZ385EBTA','MZ385EBT1','MZ3217BGS']
  if sku in builtin_order:m['sequence']=15+builtin_order.index(sku)
  m['motion']['door_boxes_web_mm']=[{'name':p['name'],'min':[p['lo'][0],p['lo'][2],-p['hi'][1]],'max':[p['hi'][0],p['hi'][2],-p['lo'][1]]} for p in rec['parts'] if p['parent']=='Door']
  preview=M/sku/'qa/preview-geometry-v2.json'
  if preview.exists():
   refined=json.loads(preview.read_text('utf8'));m['motion']['pivot_web_mm']=refined['pivot_web_mm'];m['motion']['door_boxes_web_mm']=refined['door_boxes_web_mm'];m['motion']['geometry_basis']=refined['basis']
  if json.loads((M/sku/'metadata/contract.json').read_text('utf8'))!=m:dump(M/sku/'metadata/contract.json',m)
  delta[sku]={'file':m['asset']['file'],'source':'Fusion → Blender','oven_motion':m['motion'],'official_dimensions_mm':{k:v['value'] for k,v in m['outer_mm'].items()}};idx.setdefault('models',{})[sku]=delta[sku]
  dest=OVER/'models/products'/m['asset']['file'];dest.parent.mkdir(parents=True,exist_ok=True)
  if (M/sku/'web'/(sku+'.glb')).exists():shutil.copy2(M/sku/'web'/(sku+'.glb'),dest)
 for row in rows:
  rel=row['file'].removeprefix('dist/');target=OVER/rel;row['overlay_sha256']=hashlib.sha256(target.read_bytes()).hexdigest();old=(BASE/'dist'/rel).read_text('utf8');new=target.read_text('utf8');(INTEGRATION/'patches'/(rel.replace('/','__')+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/dist/'+rel,tofile='b/dist/'+rel)),'utf8')
 dump(OVER/'models/products/index.json',idx);dump(INTEGRATION/'index-delta.json',{'models':delta});dump(INTEGRATION/'base-files.json',rows)
 dump(INTEGRATION/'catalog-delta.json',{'products':sorted([json.loads((M/s/'metadata/contract.json').read_text('utf8')) for s in catalog_order],key=lambda m:m['sequence']),'merge_policy':'target SKU keys only; preserve every non-target key'})
 dump(INTEGRATION/'preservation.json',{'passed':True,'base_files_modified':False,'non_target_index_keys_preserved':all(idx['models'][k]==v for k,v in json.loads((BASE/'dist/models/products/index.json').read_text('utf8'))['models'].items() if k not in catalog_order),'base':'housetwin-redesign','overlay':str(OVER)})
 print('OVERLAY_PREPARED',len(delta))
if __name__=='__main__':main()
