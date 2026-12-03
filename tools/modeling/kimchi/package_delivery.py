"""Validate final evidence and package only selected, real latest binaries. Never deploy."""
from pathlib import Path
import json,hashlib,zipfile,sys
R=Path(__file__).resolve().parents[3];D=R/'docs/modeling/kimchi-20261203';OUT=R.parent/'output/lg-kimchi-refined-20261203/details-v2'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,q):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
selection=read(D/'selection.json');items=selection['models'];assert len(items)==20 and len({i['sku'] for i in items})==20
def real(p):assert p.is_file() and p.stat().st_size>0 and not p.read_bytes()[:100].startswith(b'version https://git-lfs.github.com/spec/'),p

def finalize():
 live=read(D/'r160-live-review.json');assert live['revision']=='160' and len(live['review'])==20
 live_by={x['sku']:x for x in live['review']};summary=[];originals=[]
 for c in items:
  m=R/'models/lg/kimchi-refrigerators'/c['sku'];cad=read(m/'qa/fusion-source.json');blend=read(m/'qa/blend-source.json');assets={'f3d':m/cad['saved'],'step':(m/cad['saved']).with_suffix('.step'),'blend':m/blend['saved']};assets.update({v:m/'web'/(c['model']+'-'+v+'.glb') for v in ['closed','open','interactive']})
  for p in assets.values():real(p)
  cad=read(m/'qa/fusion-source.json');blend=read(m/'qa/blend-source.json');mo=read(m/'metadata/parts-motion.json');reg=read(m/'qa/regression.json');render=read(m/'qa/render-review.json');visual=read(m/'qa/visual-review.json')
  assert cad['stage']=='interior_motion_revision' and cad['reopened_saved_archive'] and cad['direct_body_width_edit_revert'] and cad.get('native_detail_bounds_match_plan')
  assert cad['geometry_plan_sha256']==sha(m/'metadata/geometry-plan.json') and cad['source_sha256']==sha(assets['f3d']) and cad['STEP_sha256']==sha(assets['step'])
  assert blend['reopened'] and blend['vertex_edit_revert'] and blend['source_sha256']==sha(assets['blend'])
  h=sha(assets['interactive']);assert h==mo['asset_sha256']==reg['asset_sha256']==render['source_sha256']==live_by[c['sku']]['asset_sha256']==visual['asset_sha256']
  assert len(render['images'])==5 and all(sha(m/x['path'])==x['sha256'] for x in render['images'])
  details=read(m/'qa/details-v2.json');closeups=read(m/'qa/details-closeups.json')
  assert details['asset_sha256']==closeups['asset_sha256']==h and details['all_existing_animation_samples_bitwise_equal']
  assert all(sha(m/x['path'])==x['sha256'] for x in closeups['images'])
  assert all(visual['scores'][s]>=90 for s in ['closed','open']) and visual['physical_accuracy_percent'] is None
  shapes=read(m/'metadata/inspection-shapes.json');assert shapes['asset_sha256']==h;assert {p['id'] for p in mo['parts']}<={p['id'] for p in shapes['shapes']}
  mo.update(parts_coordinate_system=dict(units='mm',up='Z',front='-Y'),units_note='Authored parts and anchors use CAD mm/Z-up/-Y-front. Serialized GLB clips, inspection shapes and renderer use m/Y-up/+Z-front.');write(m/'metadata/parts-motion.json',mo)
  manifest=dict(sku=c['sku'],revision='kimchi-v2-details-20261203',delivery_status='local_visualization_handoff_reviewed',physical_installation='needs_verification',physical_accuracy_percent=None,official_product=c['official_url'],nominal_whd_mm=c['whd_mm'],installation_type=c['installation_type'],integrated_furniture_panel_builtin=False,assets={k:dict(path=v.relative_to(m).as_posix(),bytes=v.stat().st_size,sha256=sha(v)) for k,v in assets.items()},motion='metadata/parts-motion.json',inspection_shapes=dict(path='metadata/inspection-shapes.json',sha256=sha(m/'metadata/inspection-shapes.json')),installation_policy=dict(path='metadata/installation-policy.json',sha256=sha(m/'metadata/installation-policy.json')),controller=dict(path='tools/modeling/kimchi/viewer/kimchi-controller.mjs',sha256=sha(R/'tools/modeling/kimchi/viewer/kimchi-controller.mjs')),review=visual['scores'],production_connected=False,site_verified=False)
  write(m/'metadata/delivery-manifest.json',manifest)
  manifest['details_v2']=dict(small_count=details['small_count'],small_is_subset_of_total=True,surface_prints=details['actual_print_count'],binary_check='qa/details-v2.json',closeup_review='qa/details-closeups.json',print_dimensions='photo_estimate',unknown_limits_preserved=True);write(m/'metadata/delivery-manifest.json',manifest)
  upper=[n.get('official_max_deg') for n in mo['nodes'].values() if n.get('official_max_deg') is not None]
  (m/'README.md').write_text(f"# {c['sku']}\n\nLG 공식 {c['whd_mm']}mm, {c['official_installation_label']}. 공식 상부각: {sorted(set(upper)) or '미확인'}. 정확 제품: {c['official_url']}\n\n최종 연결은 metadata/delivery-manifest.json. manifest에 연결된 source/v1 또는 source/v2에 실제 편집 F3D·STEP·BLEND, web에 닫힘·열림·가동 GLB가 있다. 제작·저장·재열기 증거와 최종 GLB 검수는 qa에 기록했다.\n\n공식 스펙/계열 참고/시각화 추정은 metadata/evidence-ledger.json과 installation-policy.json을 따른다. 뚜껑각·서랍 이동량·경첩 경로 임시값을 실제 설치 판정에 쓰지 않는다. 미확인 사항과 다음 실측은 개발자 전달 문서를 따른다.\n\n사진 기반 내부 검수: 닫힘 {visual['scores']['closed']} / 열림 {visual['scores']['open']}, 고정 기준100점. 실물 정확도 백분율 아님.\n",'utf8')
  lineage=read(m/'metadata/lineage.json');originals.append(dict(sku=c['sku'],own_exact_SKU_baseline=lineage['own_exact_SKU_baseline'],lineage='models/lg/kimchi-refrigerators/'+c['sku']+'/metadata/lineage.json'))
  summary.append(dict(sku=c['sku'],status='visualization_handoff_complete_physical_unverified',scores=visual['scores'],asset_sha256=h,source_reopened=True,actual_r160_batch=True,physical_installation='needs_verification'))
 write(D/'original-intake.json',dict(models=originals,exact_SKU_prior_count=19,adapted_reconstruction_count=1,excluded_local_WIP='Z403MEEF53.AKOR'))
 write(D/'delivery-summary.json',dict(date='2026-12-03',model_count=20,fit_max=11,freestanding=9,models=summary,physical_accuracy_percent=None,production_deployed=False,site_verified=False))
 selection.update(status='visualization_handoff_complete_physical_unverified',final_model_count=20);write(D/'selection.json',selection)
 p=R/'docs/modeling/progress.json';state=read(p);state['kimchi_refrigerators'].update(status='visualization_handoff_complete_physical_unverified',models=summary,zip_manifest='docs/modeling/kimchi-20261203/aggregate-package.json',details_revision='v2',small_subset_count=32,surface_print_count=67);write(p,state)
 (D/'NEXT.md').write_text('# LG 김치냉장고20종 — 2026-12-03\n\n소형32개를 총 김치통 내 구성으로 교정하고 인쇄67곳을 공식 사진의 작은 영역으로 보완했다. v2는 기존 원본 수정·실제 F3D/STEP/BLEND 저장 재열기, 실제 GLB/r160 검수와 개발자 전달을 완료했다. 선택·수치·근거·검수·ZIP 경로는 selection.json / delivery-summary.json / aggregate-package.json을 따른다. 최신9종 다음 판매량순 보완11종이다. Fit & Max11/일반9이며 가구 패널 부착형으로 등록하지 않는다.\n\n제조사 CAD가 아닌 기존 재현 원본을 보존했다.19종은 정확 SKU 기존 메타데이터, Z490MPSF11만 Z495 수정용 원본이다. 제외된 Z403 초안은 최종20종/ZIP에 넣지 않았다. 다른27개 냉장고와 다른 가전 작업은 변경하지 않았다.\n\n남은 검증은 실물 경첩/뚜껑 전체 경로·미공개 각도, 서랍 이동/분리, 계열 도해의 정확 SKU/기준면 대응, 제품/집 공차 및 현장 실측·설치 구성/키트다. 실제 설치 개폐는 확인 필요. 운영 연결·배포·현장 승인은 하지 않았다.\n\n다음 자료: 정확 SKU의 문/뚜껑 개폐 평면도 또는 실물 상면·측면 영상, 본체 기준 최대 문/손잡이 돌출, 서랍 인출·분리 범위, 기준면과 출처가 연결된 집 실측. 제조사 인쇄 원화/벡터 또는 근접 사진이 없으므로 현재 사진에서 읽히지 않는 미세 문자는 원본 픽셀 해상도 한계로 남긴다. 새 자료가 오면 해당 SKU만 갱신 후 원본→GLB→r160→ZIP 검수를 반복한다.\n','utf8')

def payload(c):
 m=R/'models/lg/kimchi-refrigerators'/c['sku'];files=[]
 for sub in ['metadata','references','qa','web']:
  files.extend(p for p in (m/sub).rglob('*') if p.is_file() and p.suffix not in ['.pyc','.blend1','.blend2'])
 files.extend(m/x['path'] for k,x in read(m/'metadata/delivery-manifest.json')['assets'].items() if k in ['f3d','step','blend']);files.append(m/'README.md');return {p.relative_to(R).as_posix():p for p in files}
def common():
 files={p.relative_to(R).as_posix():p for p in (R/'tools/modeling/kimchi').rglob('*') if p.is_file() and '__pycache__' not in p.parts}
 files.update({p.relative_to(R).as_posix():p for p in D.rglob('*') if p.is_file() and p.name!='aggregate-package.json'})
 runtime=R/'tools/modeling/viewer/node_modules/three'
 for name in ['package.json','LICENSE','build/three.module.js','examples/jsm/loaders/GLTFLoader.js','examples/jsm/controls/OrbitControls.js','examples/jsm/utils/BufferGeometryUtils.js','examples/jsm/environments/RoomEnvironment.js']:files[(runtime/name).relative_to(R).as_posix()]=runtime/name
 files['tools/modeling/blender_fridge_parts.py']=R/'tools/modeling/blender_fridge_parts.py'
 for name in ['progress.json','NEXT.md']:files['docs/modeling/'+name]=R/'docs/modeling'/name
 return files
def makezip(p,files,override=None):
 p.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for name,f in sorted(files.items()):real(f);z.write(f,name)
  for name,b in (override or {}).items():assert name not in files;z.writestr(name,b)
 with zipfile.ZipFile(p) as z:assert z.testzip() is None
 return dict(path=str(p),bytes=p.stat().st_size,sha256=sha(p),crc_test=True,entries=len(files)+len(override or {}))
def package():
 OUT.mkdir(parents=True,exist_ok=True);shared=common();allfiles=dict(shared);individual=[]
 for c in items:
  single={**shared,**payload(c)};allfiles.update(payload(c));single.pop('docs/modeling/kimchi-20261203/selection.json');registry={**selection,'canonical_count':1,'models':[c],'package_scope':'single selected SKU; aggregate registry has20'}
  individual.append(dict(sku=c['sku'],**makezip(OUT/'individual'/(c['model']+'-handoff-20261203.zip'),single,{'docs/modeling/kimchi-20261203/selection.json':json.dumps(registry,ensure_ascii=False,indent=2)})))
 aggregate=makezip(OUT/'LG-kimchi-20-handoff-20261203.zip',allfiles)
 old=R.parent/'output/lg-fridge-refined-20261202/inspection-v1/LG-fridges-all-handoff-20261202.zip';assert sha(old)=='996126d1aacd98c4dfa1db7e56ca0bcd2a42d3109f2022c97462053a3162df4e'
 combined=OUT/'LG-fridges-and-kimchi-47-handoff-20261203.zip';old_hashes={}
 with zipfile.ZipFile(old) as src,zipfile.ZipFile(combined,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  old_skus={n.split('/')[3] for n in src.namelist() if n.startswith('models/lg/refrigerators/')};assert len(old_skus)==27
  for n in src.namelist():
   if n in allfiles:continue
   b=src.read(n);z.writestr(n,b)
   if n.startswith('models/lg/refrigerators/'):old_hashes[n]=hashlib.sha256(b).hexdigest()
  for n,f in sorted(allfiles.items()):z.write(f,n)
  z.writestr('START-HERE-47.txt','기존 냉장고27종+LG 김치냉장고20종, 총47종. 김치 전달 규약: docs/modeling/kimchi-20261203/DEVELOPER-HANDOFF.md. 기존 냉장고 파일은 이전 검수 ZIP 그대로 보존. 실행 전 각 모델의 공식값/임시값/확인 필요 상태를 확인. 운영 배포/실물 설치 승인은 아님.\n')
 with zipfile.ZipFile(combined) as z:
  assert z.testzip() is None
  for n,h in old_hashes.items():assert hashlib.sha256(z.read(n)).hexdigest()==h
  for c in items:
   pre='models/lg/kimchi-refrigerators/'+c['sku']
   for ending in ['closed','open','interactive']:assert z.read(pre+'/web/'+c['model']+'-'+ending+'.glb')[:4]==b'glTF'
  assert not any('Z403MEEF53' in n for n in z.namelist())
 manifest=dict(date='2026-12-03',kimchi_model_count=20,all_refrigerator_model_count=47,individual=individual,kimchi_aggregate=aggregate,combined_47=dict(path=str(combined),bytes=combined.stat().st_size,sha256=sha(combined),crc_test=True,previous_27_model_payload_hashes_preserved=True),zip_local_only=True,excluded=['input baseline binaries','excluded Z403 WIP','original full ZIP','caches','automatic backups','.git','credentials','dishwashers/ovens and other workers'])
 write(D/'aggregate-package.json',manifest);print(json.dumps({k:v for k,v in manifest.items() if k!='individual'},ensure_ascii=False,indent=2))
if __name__=='__main__':
 if '--finalize' in sys.argv:finalize()
 if '--package' in sys.argv:package()
