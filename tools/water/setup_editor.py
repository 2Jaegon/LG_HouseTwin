from pathlib import Path
import json,shutil,hashlib,difflib,os
R=Path(__file__).resolve().parents[2];BASE=Path(os.environ.get('HOUSETWIN_BASE',R.parent/'housetwin-redesign'));OUT=R/'integration/water';OVER=OUT/'overlay/dist';records=[]
SKUS=sorted(p.parent.parent.name for p in (R/'models/lg/water-purifiers').glob('*/metadata/contract.json'))
def patch(rel,pairs):
 p=BASE/'dist'/rel;old=p.read_text('utf8');new=old
 for a,b in pairs:
  assert a in new,(rel,a);new=new.replace(a,b)
 dest=OVER/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(new,'utf8');records.append(dict(path=rel,base_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),overlay_sha256=hashlib.sha256(dest.read_bytes()).hexdigest()))
 pp=OUT/'patches'/(rel.replace('/','__')+'.patch');pp.parent.mkdir(parents=True,exist_ok=True);pp.write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+rel,tofile='b/'+rel)),'utf8')
patch('js/viewer.js',[
 ('const products = new THREE.Group();','const waterUtilities=new THREE.Group();scene.add(waterUtilities);\n const products = new THREE.Group();'),
 ('import { toast } from "./core.js";','import { toast } from "./core.js";\n import {updateWaterUtilities} from "./water-utilities.js";'),
 ('setObjects(objects) {','setWaterUtilities(site,visible){updateWaterUtilities(waterUtilities,site,visible);},\n setObjects(objects) {'),
 ('import { applyDishwasherPose, dishwasherDiagnostics } from "./dishwasher-controls.js";','import { applyDishwasherPose, dishwasherDiagnostics } from "./dishwasher-controls.js";\nimport { applyWaterPose, waterDiagnostics } from "./water-controls.js";\nimport {WATER_SKUS,WATER_HEIGHTS} from "./water-catalog.js";'),
 ('const dishwasherStates = new Map();','const dishwasherStates = new Map();\n const waterStates=new Map();'),
 ('applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});','applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});\n applyWaterPose(m,waterStates.get(p.placement_id)||p.water_state||{});'),
 ('g.position.set(p.center_xz[0], 0, p.center_xz[1]);','g.position.set(p.center_xz[0], WATER_SKUS.has(p.sku)?(p.water_state?.elevation_mm??WATER_HEIGHTS[p.sku])/1000:0, p.center_xz[1]);'),
 ('setDishwasherState(id,state) {','setWaterState(id,state) {\n waterStates.set(id,structuredClone(state));const saved=last.list.find(p=>p.placement_id===id);if(saved)saved.water_state=structuredClone(state);const root=products.children.find(o=>o.userData.placementId===id);if(root)root.position.y=state.elevation_mm/1000;return root?applyWaterPose(root,state):false;\n },\n waterDiagnostics(id){const root=products.children.find(o=>o.userData.placementId===id);return root?waterDiagnostics(root):null;},\n setDishwasherState(id,state) {'),
 ('setPlacements(list, selectedId) {','setPlacements(list, selectedId) {\n for(const p of list)if(p.water_state)waterStates.set(p.placement_id,structuredClone(p.water_state));')])
patch('js/remodel.js',[
 ('import { DISHWASHER_SKUS, mountDishwasherControls } from "./dishwasher-controls.js";','import { DISHWASHER_SKUS, mountDishwasherControls } from "./dishwasher-controls.js";\nimport { WATER_SKUS, mountWaterControls } from "./water-controls.js";'),
 ('if(localMode && DISHWASHER_SKUS.has(x.sku)) {','if(localMode && WATER_SKUS.has(x.sku)) inspectorCleanup=mountWaterControls({box,placement:x,pid,viewer,api,put});\n if(localMode && DISHWASHER_SKUS.has(x.sku)) {'),
 ('if (drag || drag3d) return;','if (drag || drag3d) return;\n if(!force && document.querySelector(".water-controls[data-busy=\\\"1\\\"],.water-controls:focus-within"))return;')])
shutil.copy2(R/'tools/water/water-catalog.js',OVER/'js/water-catalog.js')
shutil.copy2(R/'tools/water/water-surface-controls.js',OVER/'js/water-surface-controls.js')
shutil.copy2(R/'tools/water/water-controls.js',OVER/'js/water-controls.js')
shutil.copy2(R/'tools/water/water-site-controls.js',OVER/'js/water-site-controls.js')
shutil.copy2(R/'tools/water/water-geometry-controls.js',OVER/'js/water-geometry-controls.js')
shutil.copy2(R/'tools/water/water-review-controls.js',OVER/'js/water-review-controls.js')
idx=json.loads((BASE/'dist/models/products/index.json').read_text('utf8'));original=json.loads(json.dumps(idx));delta={}
for sku in SKUS:
 path=R/'models/lg/water-purifiers'/sku/'web'/(sku+'.glb');rel='water-purifiers/'+sku+'.glb';dest=OVER/'models/products'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():shutil.copy2(path,dest)
 delta[sku]=dict(file=rel,source=json.loads((R/'models/lg/water-purifiers'/sku/'metadata/contract.json').read_text('utf8'))['asset']['source_pipeline'],appearance_verified=False);idx['models'][sku]=delta[sku]
(OVER/'models/products/index.json').write_text(json.dumps(idx,ensure_ascii=False),'utf8')
for name,obj in [('index-delta.json',dict(models=delta)),('base-files.json',records),('preservation.json',dict(non_target_keys_unchanged=all(idx['models'][k]==v for k,v in original['models'].items() if k not in delta),base_modified=False))]:(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
print('water editor overlay ready')

shutil.copy2(R/'tools/water/water-utilities.js',OVER/'js/water-utilities.js')
