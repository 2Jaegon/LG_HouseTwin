"""Target-only assets + hash checked code edits, with conflict-preserving rollback."""
from pathlib import Path
import argparse,json,hashlib,difflib
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8')
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--web-root',required=True,type=Path);ap.add_argument('--rollback',action='store_true');ap.add_argument('--include-review-assets',action='store_true');a=ap.parse_args();web=a.web_root.resolve();key=hashlib.sha256(str(web).encode()).hexdigest()[:12];recpath=R/'docs/laundry/applications'/(key+'.json');backup=R/'tmp/laundry-backup'/key
    if a.rollback:
        rec=json.loads(recpath.read_text('utf8'));conflicts=[]
        for row in rec['files']:
            p=(web/row['path']).resolve();assert p.is_relative_to(web)
            if digest(p)!=row['after']:conflicts.append(row['path']);continue
            if row['before'] is None:p.unlink()
            else:p.write_bytes((backup/row['backup']).read_bytes())
        idxpath=web/'dist/models/products/index.json';idx=json.loads(idxpath.read_text('utf8'))
        for sku,old in rec['index_before'].items():
            if idx['models'].get(sku)!=rec['index_delta'][sku]:conflicts.append('index:'+sku);continue
            if old is None:idx['models'].pop(sku,None)
            else:idx['models'][sku]=old
        dump(idxpath,idx);dump(recpath,{**rec,'rolled_back':not conflicts,'conflicts':conflicts});print(json.dumps({'rolled_back':not conflicts,'conflicts':conflicts}));return
    previous=json.loads(recpath.read_text('utf8')) if recpath.exists() else None
    if previous and not previous.get('rolled_back'):
        for row in previous['files']:
            if digest(web/row['path'])!=row['after']:raise RuntimeError('외부 변경 충돌: '+row['path'])
    registry_path=M/'shared/asset-registry-r6.json'
    registry=json.loads(registry_path.read_text('utf8')) if registry_path.exists() else {'legacy_skus':['FX25GAR','RD20ENER','FX25EAR','FG24EN','RG20GN'],'release_approved':[],'review_skus':[]}
    for required in registry.get('required_existing_skus',[]):
        contract=web/'dist/catalog/lg/laundry'/(required+'.json')
        if not contract.is_file() or not all((web/'dist/models/products/lg-laundry'/(required+'-'+kind+'.glb')).is_file() for kind in ['closed','interactive','open']):
            raise RuntimeError('선행 전달본의 모델이 필요합니다: '+required)
    if a.include_review_assets and not web.is_relative_to(R/'tmp'):
        raise RuntimeError('Review assets are restricted to this laundry worktree tmp editor copy.')
    skus=list(dict.fromkeys(registry['legacy_skus']+registry['release_approved']+(registry['review_skus'] if a.include_review_assets else [])))
    planned={};rows={x['path']:x for x in previous['files']} if previous and not previous.get('rolled_back') else {}
    def write(path,body):planned[path]=body.encode('utf8') if isinstance(body,str) else body
    def patch(path,old,new):
        content=planned.get(path,(web/path).read_bytes()).decode('utf8')
        if new in content:return
        if content.count(old)!=1:raise RuntimeError('Integration anchor changed: '+path+' / '+old[:70])
        write(path,content.replace(old,new,1))
    controls=(R/'tools/laundry/laundry-controls.js').read_text('utf8')
    import re
    controls,n=re.subn(r'export const LAUNDRY_SKUS=new Set\(\[[^\]]*\]\);','export const LAUNDRY_SKUS=new Set('+json.dumps(skus)+');',controls,count=1)
    if n!=1:raise RuntimeError('Laundry SKU registry integration anchor changed')
    write('dist/js/laundry-controls.js',controls);write('tools/laundry_service.py',(R/'tools/laundry/laundry_service.py').read_bytes());write('tools/laundry_installation.py',(R/'tools/laundry/installation.py').read_bytes())
    write('dist/js/laundry-commerce.js',(R/'tools/laundry/laundry-commerce.js').read_bytes());write('tools/laundry_commerce.py',(R/'tools/laundry/commerce.py').read_bytes())
    write('tools/laundry_field_installation.py',(R/'tools/laundry/field_installation.py').read_bytes())
    write('dist/js/laundry-field-survey.js',(R/'tools/laundry/laundry-field-survey.js').read_bytes())
    write('dist/js/laundry-hownee.js',(R/'tools/laundry/laundry-hownee.js').read_bytes())
    write('tools/laundry_stacking.py',(R/'tools/laundry/stacking.py').read_bytes())
    write('dist/js/laundry-stacking.js',(R/'tools/laundry/laundry-stacking.js').read_bytes())
    patch('tools/serve_housetwin.py','from dishwasher_service import DishwasherService as LocalService','from laundry_service import LaundryService as LocalService')
    anchor="app.mount('/',StaticFiles(directory=ROOT/'dist',html=True),name='redesign')"
    additions='''class LaundryUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    state:dict|None=None
    mode:str|None=None
    partner_id:str|None=None
    kit:str|None=None
    site:dict|None=None

@app.get('/api/projects/{pid}/placements/{plid}/laundry')
def laundry_data(pid:str,plid:str,s:LocalService=S):return s.laundry_data(pid,plid)

@app.put('/api/projects/{pid}/placements/{plid}/laundry')
def laundry_update(pid:str,plid:str,body:LaundryUpdate,s:LocalService=S):return s.set_laundry(pid,plid,body.model_dump(exclude_unset=True))

'''+anchor
    server_text=planned.get('tools/serve_housetwin.py',(web/'tools/serve_housetwin.py').read_bytes()).decode('utf8')
    if 'class LaundryUpdate(BaseModel):' not in server_text:patch('tools/serve_housetwin.py',anchor,additions)
    advice_anchor="@app.put('/api/projects/{pid}/placements/{plid}/laundry')"
    advice_routes="""@app.get('/api/projects/{pid}/placements/{plid}/laundry/hownee')
def laundry_hownee(pid:str,plid:str,s:LocalService=S):return s.laundry_hownee_context(pid,plid)

@app.get('/api/projects/{pid}/placements/{plid}/laundry/purchase')
def laundry_purchase(pid:str,plid:str,s:LocalService=S):return s.laundry_purchase_context(pid,plid)

"""+advice_anchor
    patch('tools/serve_housetwin.py',advice_anchor,advice_routes)
    patch('tools/serve_housetwin.py','    partner_id:str|None=None\n','    partner_id:str|None=None\n    offer_sku:str|None=None\n')
    patch('dist/js/viewer.js','import { dressRoom, furnish, shadowShell }','import { applyLaundryPose, laundryDiagnostics } from "./laundry-controls.js";\nimport { dressRoom, furnish, shadowShell }')
    patch('dist/js/viewer.js','g.scene.userData.dishwasherMotion=entry.dishwasher_motion;','g.scene.userData.laundryMotion=entry.laundry_motion; g.scene.userData.dishwasherMotion=entry.dishwasher_motion;')
    patch('dist/js/viewer.js','  const dishwasherStates = new Map();','  const laundryStates = new Map();\n  const dishwasherStates = new Map();')
    patch('dist/js/viewer.js','      applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});','      if(m.userData.laundryMotion) applyLaundryPose(m,laundryStates.get(p.placement_id)||p.laundry_state||{});\n      else applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});')
    patch('dist/js/viewer.js','          if (isFinish && p.hex) o.material.color.set(p.hex);','          if (isFinish && p.hex && !m.userData.laundryMotion) o.material.color.set(p.hex); // Laundry uses its SKU GLB calibrated PBR finish.')
    patch('dist/js/viewer.js','    g.position.set(p.center_xz[0], 0, p.center_xz[1]);','    if(p.laundry_kit_visual){const k=p.laundry_kit_visual;const kit=new THREE.Mesh(new THREE.BoxGeometry(k.width_m,k.thickness_m,k.depth_m),new THREE.MeshBasicMaterial({color:0xb98f49,wireframe:true}));kit.name="KitPreview_Unverified";kit.position.y=.99+k.thickness_m/2;g.add(kit);}\n    g.position.set(p.center_xz[0], p.elevation_m||0, p.center_xz[1]);')
    patch('dist/js/viewer.js','    g.userData = { placementId: p.placement_id };','    g.userData = { placementId: p.placement_id, laundryGroup:p.laundry_group_id, laundryMode:p.laundry_mode };')
    anchor='    setPlacements(list, selectedId) {'
    patch('dist/js/viewer.js',anchor,'''    setLaundryState(id,state) {
      laundryStates.set(id,structuredClone(state));const saved=last.list.find(p=>p.placement_id===id);if(saved)saved.laundry_state=structuredClone(state);
      const root=products.children.find(o=>o.userData.placementId===id);const model=root?.children.find(c=>c.userData.laundryMotion);return model?applyLaundryPose(model,state):false;
    },
    laundryDiagnostics(id){const root=products.children.find(o=>o.userData.placementId===id);const model=root?.children.find(c=>c.userData.laundryMotion);return model?{...laundryDiagnostics(model),position_m:root.position.toArray(),group:root.userData.laundryGroup}:null;},
'''+anchor)
    patch('dist/js/viewer.js','      for(const p of list)if(p.dishwasher_state)','      for(const p of list)if(p.laundry_state)laundryStates.set(p.placement_id,structuredClone(p.laundry_state));\n      for(const p of list)if(p.dishwasher_state)')
    patch('dist/js/viewer.js','    if (item.kind === "placement") return products.children.filter((c) => c.userData.placementId === item.id);','    if (item.kind === "placement") {const anchor=products.children.find(c=>c.userData.placementId===item.id);return products.children.filter(c=>c.userData.placementId===item.id||(anchor?.userData.laundryGroup&&anchor.userData.laundryMode!=="standalone"&&c.userData.laundryGroup===anchor.userData.laundryGroup));}')
    patch('dist/js/viewer.js','      held = { ...item, nodes:','      held = { ...item, startYaw:item.yaw, startXZ:[...item.xz], nodes:')
    patch('dist/js/viewer.js','    for (const { node, baseY } of held.nodes) {\n      node.position.set(held.xz[0], baseY + held.lift, held.xz[1]);','    for (const { node, baseY, orig } of held.nodes) {\n      const a=held.yaw-held.startYaw, dx=orig.x-held.startXZ[0], dz=orig.z-held.startXZ[1];\n      node.position.set(held.xz[0]+dx*Math.cos(a)-dz*Math.sin(a), baseY + held.lift, held.xz[1]+dx*Math.sin(a)+dz*Math.cos(a));')
    patch('dist/js/viewer.js','dragging = { id: hit.id, start:','dragging = { nodes:heldNodes({kind:"placement",id:hit.id}).map(n=>({node:n,orig:n.position.clone()})), id: hit.id, start:')
    patch('dist/js/viewer.js','        dragging.group?.position.set(c[0], 0, c[1]);','        for(const {node,orig} of dragging.nodes)node.position.set(orig.x+c[0]-dragging.orig[0],orig.y,orig.z+c[1]-dragging.orig[1]);')
    patch('dist/js/remodel.js','import { wallTable, WALL_HEAD, floorplanBox }','import { LAUNDRY_SKUS, mountLaundryControls } from "./laundry-controls.js";\nimport { wallTable, WALL_HEAD, floorplanBox }')
    patch('dist/js/remodel.js','      if(localMode && DISHWASHER_SKUS.has(x.sku)) {','      if(localMode && LAUNDRY_SKUS.has(x.sku)) inspectorCleanup=mountLaundryControls({box,project,placement:x,pid,viewer,api,put,refresh});\n      if(localMode && DISHWASHER_SKUS.has(x.sku)) {')
    patch('dist/js/remodel.js','          ${f.demo_only ?', '          ${v.stacking ? `<small class="badge" data-stack-catalog="${esc(sku)}">${esc(v.stacking.label)}</small>` : ""}\n          ${f.demo_only ?')
    patch('dist/js/remodel.js','      if (x) { x.center_xz = [...it.xz]; x.yaw_rad = it.yaw; }','''      if (x) {
        const group=x.laundry_group_id,old=[...x.center_xz],a=it.yaw-x.yaw_rad;
        for(const m of project.scene_state.placements.filter(m=>m===x||(group&&m.laundry_group_id===group&&x.laundry_mode!=="standalone"))){const dx=m.center_xz[0]-old[0],dz=m.center_xz[1]-old[1];m.center_xz=[it.xz[0]+dx*Math.cos(a)-dz*Math.sin(a),it.xz[1]+dx*Math.sin(a)+dz*Math.cos(a)];m.yaw_rad+=a;}
      }''')
    # Keep slow refresh from replacing dirty forms or active independent door input.
    p='dist/js/remodel.js';s=planned.get(p,(web/p).read_bytes()).decode('utf8');s=s.replace(".dishwasher-controls[data-motion-busy=\"true\"]'",".dishwasher-controls[data-motion-busy=\"true\"],.laundry-controls[data-motion-busy=\"true\"],.laundry-controls form[data-dirty=\"true\"]'")
    s=s.replace("${LABEL[x.verdict]}</span></li>","${x.laundry_result?x.laundry_result.site.label:LABEL[x.verdict]}</span></li>")
    s=s.replace('.laundry-controls form[data-dirty="true"]\'', '.laundry-controls form[data-dirty="true"],.laundry-controls input[type="range"]:focus\'')
    if 'data-stacking-dirty' not in s:s=s.replace('.laundry-controls input[type="range"]:focus', '.laundry-controls[data-stacking-dirty="true"],.laundry-controls input[type="range"]:focus')
    if '.laundry-controls [data-field-survey] > details[open]' not in s:s=s.replace('.laundry-controls form[data-dirty="true"]', '.laundry-controls form[data-dirty="true"],.laundry-controls [data-field-survey] > details[open]')
    s=s.replace("${localMode?(x.verdict==='no_fit'?", "${x.laundry_result?x.laundry_result.site.label:localMode?(x.verdict==='no_fit'?")
    if 'data-laundry-sku-label' not in s:
        s=s.replace('${esc(finishLabel(v))}</button>', '${esc(finishLabel(v))}${LAUNDRY_SKUS.has(v.sku)?`<small data-laundry-sku-label>${esc(v.sku)}</small>`:""}</button>')
    write(p,s)
    patch('dist/js/core.js','washer: "세탁기",','washer: "세탁기", dryer:"건조기",')
    patch('dist/js/core.js','dryer:"건조기",','dryer:"건조기", wash_tower:"워시타워",')
    indexpath=web/'dist/models/products/index.json';index=json.loads(indexpath.read_text('utf8'));before=previous['index_before'] if previous and not previous.get('rolled_back') else {};delta={}
    for sku in skus:
        if not (M/sku/'web'/f'{sku}-interactive.glb').exists():
            if sku in registry['release_approved']:raise RuntimeError('Released model asset missing: '+sku)
            continue
        if sku in registry['release_approved'] and not all((M/sku/'web'/f'{sku}-{kind}.glb').is_file() for kind in ['closed','interactive','open']):
            raise RuntimeError('Released model states missing: '+sku)
        m=json.loads((M/sku/'metadata/contract.json').read_text('utf8'))
        if sku in registry['release_approved'] and not (m.get('qa',{}).get('editor_verified') and m.get('qa',{}).get('appearance_closed_score',0)>=90 and m.get('qa',{}).get('appearance_open_score',0)>=90):
            raise RuntimeError('Unverified model cannot enter released catalog: '+sku)
        if a.include_review_assets and sku in registry['review_skus']:
            m['commerce']['purchase_catalog_visible']=True
        for src in (M/sku/'web').glob('*.glb'):write('dist/models/products/lg-laundry/'+src.name,src.read_bytes())
        write('dist/catalog/lg/laundry/'+sku+'.json',json.dumps(m,ensure_ascii=False,indent=2)+'\n')
        if sku not in before:before[sku]=index['models'].get(sku)
        delta[sku]={'file':m['asset']['file'],'size_m':[m['outer_dimensions_mm'][a]/1000 for a in ['width','height','depth']],'origin':'floor_center','front':'+Z','geometry_group':m['geometry_group'],'laundry_motion':m['motion']['preview']};index['models'][sku]=delta[sku]
    write('dist/catalog/lg/laundry/compatibility.json',(M/'shared/compatibility.json').read_bytes())
    write('dist/catalog/lg/laundry/commerce.json',(M/'shared/commerce.json').read_bytes())
    write('dist/catalog/lg/laundry/site-installation-rules.json',(M/'shared/site-installation-rules.json').read_bytes())
    # All anchors preflighted before any mutation; original content recorded once.
    backup.mkdir(parents=True,exist_ok=True)
    for path,body in planned.items():
        p=(web/path).resolve();assert p.is_relative_to(web)
        if path not in rows:
            name=path.replace('/','__');old=digest(p)
            if p.exists():(backup/name).write_bytes(p.read_bytes())
            rows[path]={'path':path,'before':old,'backup':name}
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(body);rows[path]['after']=digest(p)
    dump(indexpath,index);dump(recpath,{'web_root':str(web),'files':list(rows.values()),'index_before':before,'index_delta':delta,'rolled_back':False,'unrelated_catalog_keys_preserved':True})
    dump(R/'integration/laundry/index-delta.json',{'merge_key':'models','models':delta})
    for path,row in rows.items():
        if row['before'] is not None and Path(path).suffix in ['.py','.js']:
            old=(backup/row['backup']).read_text('utf8');new=(web/path).read_text('utf8');dest=R/'integration/laundry/patches'/(path.replace('/','__')+'.patch');dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+path,tofile='b/'+path)),'utf8')
    print(json.dumps({'web_root':str(web),'skus':list(delta),'code_asset_files':len(rows)}))
if __name__=='__main__':main()
