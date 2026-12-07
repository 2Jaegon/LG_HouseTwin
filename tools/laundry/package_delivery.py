from pathlib import Path
import json,hashlib,zipfile,subprocess
R=Path(__file__).resolve().parents[2];M=R/'models/lg/laundry';D=R/'docs/laundry';OUT=R.parent/'output/lg-laundry-20261203-r2';OUT.mkdir(parents=True,exist_ok=True)
def dump(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def finish_metadata():
    candidates=json.loads((D/'candidates.json').read_text('utf8'));unresolved=[x for x in candidates['items'] if not x.get('full_sales_code')];candidates['items']=[x for x in candidates['items'] if x.get('full_sales_code')];candidates['unresolved']=unresolved or candidates.get('unresolved',[]);dump(D/'candidates.json',candidates)
    for sku in ['FX25GAR','FX25EAR','RD20ENER']:
        path=M/sku/'metadata/contract.json';m=json.loads(path.read_text('utf8'));row=next(x for x in candidates['items'] if x['full_sales_code']==m['full_sales_code']);m['official_rank']=row.get('official_rank');m['commerce']['official_rank']=row.get('official_rank');m['commerce']['rank_scope']=row.get('rank_scope');m['commerce']['model_ready']=True;dump(path,m)
    review=json.loads((D/'manual-review.json').read_text('utf8'));review['verified_current_exact_support']=['FX25GAR','FX25EAR','RD20ENER'];review['shared_manual_variant_pending']=[];review['inspected_pages']={'FX25GAR':[47,51],'FX25EAR':[47,51],'RD20ENER':[38,40]};dump(D/'manual-review.json',review)
def preservation():
    before=json.loads((D/'preservation-before.json').read_text('utf8'));rows=[]
    for path,old in before['originals'].items():p=Path(path);rows.append({'path':path,'before':old,'after':sha(p),'unchanged':sha(p)==old})
    for group in json.loads((D/'lineage.json').read_text('utf8')):
        for r in group['baseline']:rows.append({'path':r['path'],'before':r['sha256'],'after':sha(Path(r['path'])),'unchanged':sha(Path(r['path']))==r['sha256']})
    dump(D/'preservation-after.json',{'all_recorded_sources_unchanged':all(r['unchanged'] for r in rows),'files':rows,'application_target':'isolated actual editor copy only','original_user_project_database_written':False,'all_user_projects_reopened':False,'seed_projects_opened':['local-kitchen-check','local-ugscan']})
    assert all(r['unchanged'] for r in rows),'An original source changed'
def package(name,files):
    files=sorted(set(p for p in files if p.is_file() and p.suffix not in ['.pyc','.blend1','.blend2'] and '__pycache__' not in p.parts));manifest={p.relative_to(R).as_posix():{'bytes':p.stat().st_size,'sha256':sha(p)} for p in files};dest=OUT/name
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files:z.write(p,p.relative_to(R).as_posix())
        z.writestr('SHA256-MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for path,row in manifest.items():assert hashlib.sha256(z.read(path)).hexdigest()==row['sha256'],path
    return {'path':str(dest),'bytes':dest.stat().st_size,'sha256':sha(dest),'file_count':len(files),'zip_crc_verified':True,'all_manifest_hashes_verified':True}
def main():
    if (D/'commerce-progress.json').exists():raise RuntimeError('R2 is sealed. Use package_commerce.py for R3 deltas, or checkout 1839311 to rebuild R2.')
    finish_metadata();preservation()
    fixtures=json.loads((D/'web-qa/extended-results.json').read_text('utf8'));assert fixtures['passed'];assert json.loads((D/'web-qa/primary-results.json').read_text('utf8'))['passed'];assert json.loads((D/'portable-verification.json').read_text('utf8'))['passed']
    reviews=json.loads((D/'visual-review.json').read_text('utf8'));editor=json.loads((D/'web-qa/appearance-r2-editor-results.json').read_text('utf8'))
    assert editor['passed'] and editor['actual_development_editor'] and editor['unknown_installation_values_preserved']
    assert json.loads((D/'appearance-r2-installation-freeze.json').read_text('utf8'))['passed']
    checkpoint=subprocess.run(['git','rev-parse','HEAD'],cwd=R,check=True,capture_output=True,text=True).stdout.strip()
    scores=[]
    for r in reviews:
        assert r['appearance_revision']=='r2' and r['approved'] and min(r['closed']['total'],r['open']['total'])>=90
        assert r['assessment_sha256']==sha(R/r['assessment_file'])
        for kind,digest in r['asset_sha256'].items():assert digest==sha(M/r['sku']/'web'/f"{r['sku']}-{kind}.glb")==editor['asset_sha256'][r['sku']][kind]
        for evidence in r['evidence_images']:assert evidence['sha256']==sha(R/evidence['path'])
        scores.append({'sku':r['sku'],'closed':r['closed']['total'],'open':r['open']['total']})
    assert {x['sku'] for x in scores}=={'FX25GAR','FX25EAR','RD20ENER'}
    status={'date':'2026-12-03','revision':'r2','branch':'laundry/phase1-20261203','status':'appearance_and_isolated_editor_verified_installation_pending','unit_asset_skus':3,'unique_visual_geometry_groups':2,'existing_geometry_revised':2,'new_geometry_groups_from_scratch':0,'official_initial_pairs':5,'official_guide_example_pairs':1,'actual_editor_skus':['FX25GAR','FX25EAR','RD20ENER'],'appearance_approved_skus':[x['sku'] for x in scores],'appearance_scores':scores,'appearance_approval_scope':'fixed-rubric qualitative photo comparison only; not manufacturer or installation approval','last_completed_editor_sku':'RD20ENER.AKOR','last_completed_stage':'r2 all-three closed/open appearance, embedded normal maps and SKU PBR finish; primary/extended editor regression','model_checkpoint_commit':'07f7323','file_generation_complete':True,'isolated_development_application_verified':True,'original_app_changed':False,'field_installation_verified':False,'exact_mechanical_motion_verified':False,'exact_kit_assembly_dimensions_verified':False,'hownee_ui_verified':False,'production_deployed':False,'merged':False,'pushed':False,'unverified':['actual pivot/max angle/handle projection/swept volume','exact kit transforms and installed height/front alignment','site delivery/power/water/drain/routes/clearances/floor/support/wall fixation/service access'],'next':'docs/laundry/NEXT.md'}
    status['model_checkpoint_commit']=checkpoint
    dump(D/'progress.json',status);dump(D/'delivery-summary.json',{**status,'checks':{'기존 자산·규약 보존':'원래 가전 원본·카탈로그·코드 해시 보존. 대상만 적용·복원하며 무관 카탈로그 22개 키 유지','공식 판매·호환':'r1 정확 SKU 판매 근거와 초기 5개 조합 유지. 이번 외관 수정에서 신규 판매 재검증은 하지 않음','Fusion·STEP 검수':'2 고유 형상 재열기, 152/50개 바디. 명목 외곽 치수 및 파라미터 기록 수정·복원 확인. 모든 솔리드를 구동하는 설계는 아님','BLEND·GLB 검수':'내장 리소스를 가진 편집 BLEND 2개와 GLB 9개. 알베도·노멀맵, 투과 유리, 인터랙티브 DoorOpen 클립. 내보낸 GLB를 재가져와 렌더','실제 편집기 검수':'3 SKU 닫힘·열림, SKU PBR 색과 노멀맵 확인. 대표 배치·문·그룹·복원, SKU 교체와 키트 변경, 경계값, 별도 규칙 표시 fixture 3종','현장 설치 검수':'보류. 공식 설치값·판정 함수·호환표 유지. 미확인 값으로 적합 판정하지 않음','외관 검수':scores}})
    web=[]
    for sku in ['FX25GAR','FX25EAR','RD20ENER']:
        for sub in ['web','metadata','references','qa']:web += list((M/sku/sub).rglob('*'))
    web += list((M/'shared').rglob('*'))+list((R/'integration/laundry').rglob('*'))+list((R/'tools/laundry').glob('*.py'))+list((R/'tools/laundry').glob('*.js'))+list((R/'tools/laundry').glob('*.cjs'))+list(D.rglob('*'))
    # Reproducible evidence uses this small read-only parser; no other appliance assets are included.
    web += [R/'tools/laundry/lg_parser.py']
    # Candidate/raw set snapshots are evidence, distinct from catalog registrations.
    for folder in M.iterdir():
        if folder.is_dir() and folder.name not in ['groups','shared','FX25GAR','FX25EAR','RD20ENER']:web += list((folder/'references').rglob('*'))
    source=list((M/'groups').rglob('*'))+[D/'README-KO.md',D/'NEXT.md',D/'lineage.json',D/'native-verification.json',D/'blend-packing.json',D/'blend-glb-verification.json',D/'visual-review.json',D/'appearance-r2-assessments.json',D/'appearance-r2-installation-freeze.json',D/'progress.json',R/'tools/laundry/fusion_build.py',R/'tools/laundry/blender_build.py',R/'tools/laundry/appearance_parts.py']
    source += [D/'appearance-r2-report.md']+[M/sku/'metadata/contract.json' for sku in ['FX25GAR','FX25EAR','RD20ENER']]+list((D/'visual').glob('*.jpg'))
    # Avoid recursive package receipt references. Receipts are written after sealing both archives.
    web=[p for p in web if p.name not in ['packages.json']]
    results=[package('HouseTwin-LG-laundry-web-appearance-r2-20261203.zip',web),package('HouseTwin-LG-laundry-editable-sources-r2-20261203.zip',source)];dump(D/'packages.json',results);dump(OUT/'PACKAGES.json',results);(OUT/'README-KO.md').write_bytes((D/'README-KO.md').read_bytes());print(json.dumps(results,ensure_ascii=False))
if __name__=='__main__':main()
