"""Apply target-only assets/index delta and small, checked HouseTwin integration edits.

No global catalogue replacement, no upstream checkout writes, no deployments.
Rollback restores only unchanged files owned by this application record.
"""
from research import *
import shutil,argparse

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--web-root',type=Path,default=WORK/'housetwin-redesign');parser.add_argument('--rollback',action='store_true');args=parser.parse_args()
    web=args.web_root.resolve();record=ROOT/'docs/dishwashers/local-apply.json';backup=ROOT/'tmp/dishwasher-web-backup';backup.mkdir(parents=True,exist_ok=True)
    if args.rollback:
        rec=json.loads(record.read_text('utf8'));assert str(web)==rec['web_root'];conflicts=[]
        for row in rec['files']:
            p=(web/row['path']).resolve();assert p.is_relative_to(web),row['path']
            if digest(p)!=row['after_sha256']:conflicts.append(row['path']);continue
            if row['before_sha256'] is None:p.unlink()
            else:p.write_bytes((backup/row['backup']).read_bytes())
        index=web/'dist/models/products/index.json';idx=json.loads(index.read_text('utf8'))
        for sku,old in rec['index_before'].items():
            if idx.get('models',{}).get(sku)!=rec['index_delta'][sku]:conflicts.append('index:'+sku);continue
            if old is None:idx['models'].pop(sku,None)
            else:idx['models'][sku]=old
        dump(index,idx);dump(record,{**rec,'rolled_back':not conflicts,'rollback_conflicts':conflicts});print(json.dumps({'rolled_back':True,'preserved_external_edits':conflicts}));return
    previous=json.loads(record.read_text('utf8')) if record.exists() else None
    if previous and previous.get('rolled_back'):previous=None
    rows={x['path']:x for x in previous['files']} if previous else {}
    def write(path,content):
        p=(web/path).resolve();assert p.is_relative_to(web),path;row=rows.get(path)
        if row and digest(p)!=row['after_sha256']:raise RuntimeError('Refusing to overwrite edits since last apply: '+path)
        if not row:
            row={'path':path,'before_sha256':digest(p),'backup':path.replace('/','__')}
            if p.exists():(backup/row['backup']).write_bytes(p.read_bytes())
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content if isinstance(content,bytes) else content.encode('utf8'));row['after_sha256']=digest(p);rows[path]=row
    def patch(path,old,new):
        p=web/path;s=p.read_text('utf8')
        if new in s:return
        if s.count(old)!=1:raise RuntimeError('Expected exactly one integration anchor: '+path+' / '+old[:60])
        write(path,s.replace(old,new,1))
    write('dist/js/dishwasher-controls.js',(ROOT/'tools/dishwashers/dishwasher-controls.js').read_bytes())
    write('tools/dishwasher_installation.py',(ROOT/'tools/dishwashers/installation.py').read_bytes())
    write('tools/dishwasher_toe.py',(ROOT/'tools/dishwashers/dishwasher_toe.py').read_bytes())
    for name in ['dishwasher_site_rules.py','dishwasher_rules.json']:write('tools/'+name,(ROOT/'tools/dishwashers'/name).read_bytes())
    write('dist/js/dishwasher-site-controls.js',(ROOT/'tools/dishwashers/dishwasher-site-controls.js').read_bytes())
    write('tools/dishwasher_service.py',(ROOT/'tools/dishwashers/dishwasher_service.py').read_bytes())
    patch('tools/serve_housetwin.py','from local_service import LocalService','from dishwasher_service import DishwasherService as LocalService')
    anchor="app.mount('/',StaticFiles(directory=ROOT/'dist',html=True),name='redesign')"
    additions='''class DishwasherUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    state:dict|None=None
    site:dict|None=None

@app.get('/api/projects/{pid}/placements/{plid}/dishwasher')
def dishwasher_data(pid:str,plid:str,s:LocalService=S):return s.dishwasher_data(pid,plid)

@app.put('/api/projects/{pid}/placements/{plid}/dishwasher')
def dishwasher_update(pid:str,plid:str,body:DishwasherUpdate,s:LocalService=S):return s.set_dishwasher(pid,plid,state=body.state,site=body.site)

'''+anchor
    patch('tools/serve_housetwin.py',anchor,additions)
    patch('tools/serve_housetwin.py',"'catalog_scope':['DUE6BGE']","'catalog_scope':[p.sku for p in local_service().catalog.products]")
    patch('dist/js/viewer.js','import { toast } from "./core.js";','import { toast } from "./core.js";\nimport { applyDishwasherPose, dishwasherDiagnostics } from "./dishwasher-controls.js";')
    patch('dist/js/viewer.js','templates.set(sku, g.scene); return true;','g.scene.userData.dishwasherMotion=entry.dishwasher_motion; templates.set(sku, g.scene); return true;')
    patch('dist/js/viewer.js','const productBox = (p, { selected = false, preview = false } = {}) => {','const dishwasherStates = new Map();\n  const productBox = (p, { selected = false, preview = false } = {}) => {')
    patch('dist/js/viewer.js','      g.add(m);','      applyDishwasherPose(m,dishwasherStates.get(p.placement_id)||p.dishwasher_state||{});\n      g.add(m);')
    anchor='    setPlacements(list, selectedId) {'
    additions='''    setDishwasherState(id,state) {
      dishwasherStates.set(id,structuredClone(state));
      const saved=last.list.find(p=>p.placement_id===id);if(saved)saved.dishwasher_state=structuredClone(state);
      const root=products.children.find(o=>o.userData.placementId===id);
      return root?applyDishwasherPose(root,state):false;
    },
    dishwasherDiagnostics(id) {
      const root=products.children.find(o=>o.userData.placementId===id);
      return root?dishwasherDiagnostics(root):null;
    },
'''+anchor
    patch('dist/js/viewer.js',anchor,additions)
    patch('dist/js/viewer.js','      last = { ...last, list, selectedId };','      for(const p of list)if(p.dishwasher_state)dishwasherStates.set(p.placement_id,structuredClone(p.dishwasher_state));\n      last = { ...last, list, selectedId };')
    patch('dist/js/remodel.js','import { cabinetPlan, mountCabinetControls } from "./cabinet-controls.js";','import { cabinetPlan, mountCabinetControls } from "./cabinet-controls.js";\nimport { DISHWASHER_SKUS, mountDishwasherControls } from "./dishwasher-controls.js";')
    old="      if(localMode && x.sku==='DUE6BGE') inspectorCleanup=mountCabinetControls({box,project,placement:x,pid,viewer,api,post,put,refresh});"
    new="""      if(localMode && DISHWASHER_SKUS.has(x.sku)) {
        const cabinetCleanup=mountCabinetControls({box,project,placement:x,pid,viewer,api,post,put,refresh});
        const dishwasherCleanup=mountDishwasherControls({box,placement:x,pid,viewer,api,put});
        inspectorCleanup=()=>{cabinetCleanup();dishwasherCleanup();};
      }"""
    patch('dist/js/remodel.js',old,new)
    patch('dist/js/remodel.js',"localMode?(x.verdict==='no_fit'?'외형 간섭 있음':'전체 설치 판정 불가'):LABEL[x.verdict]","localMode?(x.verdict==='no_fit'?'화면 배치: 외형 간섭 있음':'화면 배치: 외형 간섭 미발견'):LABEL[x.verdict]")
    patch('dist/js/remodel.js','  const load = async (force) => {\n    if (drag || drag3d) return;','  const load = async (force) => {\n    if (drag || drag3d) return;\n    if(!force && document.querySelector(\'.cabinet-controls form[data-dirty="true"],.dishwasher-controls form[data-dirty="true"]\'))return;')
    patch('dist/js/remodel.js','    if (seen !== editSeq) return; // 저장이 끝나면 다시 읽는다','    if (seen !== editSeq) return; // 저장이 끝나면 다시 읽는다\n    if(!force && document.querySelector(\'.cabinet-controls form[data-dirty="true"],.dishwasher-controls form[data-dirty="true"]\'))return;')
    old_guard='document.querySelector(\'.cabinet-controls form[data-dirty="true"],.dishwasher-controls form[data-dirty="true"]\')'
    new_guard='document.querySelector(\'.cabinet-controls form[data-dirty="true"],.dishwasher-controls form[data-dirty="true"],.dishwasher-controls[data-motion-busy="true"]\')'
    remodel=web/'dist/js/remodel.js';content=remodel.read_text('utf8')
    if new_guard not in content:
        assert content.count(old_guard)==2,'Expected both exact refresh guards'
        write('dist/js/remodel.js',content.replace(old_guard,new_guard))
    patch('dist/js/remodel.js','document.getElementById("libCount").textContent = `${items.length}개 모델`;','document.getElementById("libCount").textContent = localMode?`${items.length}개 미리보기 형상 · ${items.reduce((n,f)=>n+f.variants.length,0)}개 SKU`:`${items.length}개 모델`;')
    patch('dist/js/cabinet-controls.js',"${r.installation_verdict==='no_fit'?'개구 조건 불충족':'판정 불가'}","${({no_fit:'불가',unknown:'확인 필요',conditional:'조건부',fit:'검사한 항목 기준 적합'})[r.installation_verdict]||'확인 필요'}")
    patch('dist/js/cabinet-controls.js',"{pass:'조건 충족',no_fit:'조건 불충족',unknown:'미확인'}","{pass:'조건 충족',no_fit:'조건 불충족',unknown:'미확인',conditional:'조건부'}")
    patch('dist/js/cabinet-controls.js','남는 거리는 기하학적 차이입니다. 문 열림·걸레받이·조절발·급배수/전기는 미검사입니다.','남는 거리는 배치 기하값입니다. 아래 통합 결과에서 모델별 공식 기준·실측·확인 필요 항목을 확인하세요.')
    patch('dist/js/cabinet-controls.js','glb:d,selected_world:world','glb:d,motion:viewer.dishwasherDiagnostics(p.placement_id),selected_world:world')
    patch('dist/js/cabinet-controls.js','  const update=async body=>{viewer.cancelHold();','  panel.querySelectorAll(\'form\').forEach(form=>{form.addEventListener(\'input\',()=>{form.dataset.dirty=\'true\';});form.addEventListener(\'change\',()=>{form.dataset.dirty=\'true\';});});\n  const update=async body=>{viewer.cancelHold();')
    patch('dist/js/cabinet-controls.js',"body:JSON.stringify({...body,snap:false})});await refresh(true);","body:JSON.stringify({...body,snap:false})});panel.querySelector('#precisePose').dataset.dirty='false';await refresh(true);")
    patch('dist/js/cabinet-controls.js',"yaw_rad:v[2]*Math.PI/180});await refresh(true);","yaw_rad:v[2]*Math.PI/180});panel.querySelector('#cabinetForm').dataset.dirty='false';await refresh(true);")
    patch('dist/js/cabinet-controls.js','viewer.setCamera({pos:[c[0]+front[0]*1.65-right[0]*.5,.95,c[1]+front[1]*1.65-right[1]*.5],target:[c[0],.4075,c[1]]});','const reach=.715*Math.sin((viewer.dishwasherDiagnostics(p.placement_id)?.door_deg||0)*Math.PI/180);\n    viewer.setCamera({pos:[c[0]+front[0]*(1.65+reach*.8)-right[0]*.5,.95+reach*.5,c[1]+front[1]*(1.65+reach*.8)-right[1]*.5],target:[c[0]+front[0]*reach*.4,.4075-reach*.1,c[1]+front[1]*reach*.4]});')
    index=web/'dist/models/products/index.json';idx=json.loads(index.read_text('utf8'));idx.setdefault('models',{});delta={};before=previous['index_before'] if previous else {}
    for sku in ORDER:
        m=json.loads((OUT/sku/'metadata/contract.json').read_text('utf8'))
        for kind in ['closed','interactive','open']:
            src=OUT/sku/'web'/f'{sku}-{kind}.glb'
            if not src.exists():continue
            write('dist/models/products/lg-dishwashers/'+src.name,src.read_bytes())
        write('dist/catalog/lg/dishwashers/'+sku+'.json',json.dumps(m,ensure_ascii=False,indent=2)+'\n')
        if sku not in before:before[sku]=idx['models'].get(sku)
        delta[sku]={'file':f'lg-dishwashers/{sku}-interactive.glb','catalog':f'catalog/lg/dishwashers/{sku}.json','size_m':[.598,.815,.567],'origin':'floor_center','front':'+Z','geometry_group':m['geometry_group'],'dishwasher_motion':m['motion']['preview']}
        idx['models'][sku]=delta[sku]
    dump(index,idx)
    dump(ROOT/'integration/dishwashers/index-delta.json',{'merge_key':'models','models':delta})
    dump(record,{'web_root':str(web),'files':list(rows.values()),'index_before':before,'index_delta':delta,'unrelated_catalog_keys_preserved':True,'upstream_untouched':True})
    # Keep exact reviewable code diff and files in the work branch, not the entire app.
    for path in ['dist/js/viewer.js','dist/js/remodel.js','dist/js/cabinet-controls.js','tools/serve_housetwin.py']:
        p=web/path;row=rows.get(path)
        if not row:continue
        old=(backup/row['backup']).read_text('utf8');new=p.read_text('utf8')
        import difflib
        target=ROOT/'integration/dishwashers/patches'/(path.replace('/','__')+'.patch');target.parent.mkdir(parents=True,exist_ok=True);target.write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+path,tofile='b/'+path)),'utf8')
    print(json.dumps({'applied_skus':len(delta),'assets_present':sum((OUT/s/'web'/f'{s}-interactive.glb').exists() for s in ORDER),'code_files':len(rows),'web_root':str(web)}))

if __name__=='__main__':main()
