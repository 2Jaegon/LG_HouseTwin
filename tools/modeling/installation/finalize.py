"""Publish installation-only handoff metadata; preserve all authored model binaries."""
from pathlib import Path
import json,hashlib,argparse
R=Path(__file__).resolve().parents[3]; D=R/'docs/modeling/installation-20261204'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def text(p,s):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(s)
def finalize(final=False):
 registry=read(D/'registry.json');reg=read(D/'regressions.json');assert reg['model_count']==47
 counts={k:sum(c['type']['category']==k for c in registry['models']) for k in ['freestanding','kitchen_fit','fully_integrated','unknown']}
 files=['layout-engine.mjs','rig-adapter.mjs','self-collision.mjs','motion-verification.mjs','reconstruct_g646_pose.mjs','reference-pose.mjs','viewer.mjs','index.html','verify.mjs','verify_self_collision.mjs','audit_self_collision.mjs','verify_motion_evidence.mjs','review_motion_evidence.mjs','site-assessment.mjs','site-ui.mjs','verify_site.mjs']
 runtime={f:sha(R/'tools/modeling/installation'/f) for f in files}
 live=read(D/'r160-live-review.json') if final else None
 if final:
  assert live['revision']=='160' and len(live['review'])==47
  by={x['sku']:x for x in live['review']}
 for c in registry['models']:
  m=R/c['model_path'];p=m/'metadata/delivery-manifest.json';v=read(p)
  v['installation_layout']={
   'revision':'site-assessment-20261204-v2','contract':{'path':'metadata/installation-layout.json','sha256':c['contract_sha256']},
   'site_requirements':{'path':'metadata/site-requirements.json','sha256':sha(m/'metadata/site-requirements.json')},
   'assessment':'tools/modeling/installation/site-assessment.mjs',
   'normalized_type':c['type']['category'],'default_profile':c['default_profile'],
   'registry':'docs/modeling/installation-20261204/registry.json',
   'viewer':'tools/modeling/installation/index.html?sku='+c['sku'],
   'engine':'tools/modeling/installation/layout-engine.mjs','rig_adapter':'tools/modeling/installation/rig-adapter.mjs',
   'legacy_policy_scope':'Historical sweep/scene evidence only. Current rear clearance and automatic cabinet planning MUST use installation-layout.json; do not merge profiles.',
   'qa':'qa/installation-layout.json','physical_installation':'needs_verification','ventilation_performance':'needs_verification',
   'source_and_GLB_geometry_unchanged':True,'production_deployed':False}
  write(p,v)
  rp=m/'README.md';s=rp.read_text('utf-8-sig') if rp.exists() else '# '+c['sku']+'\n';marker='\n## 방열·가구장 연동 전달본 — 2026-12-04\n'
  s=s.split(marker)[0]+marker+'\n현재 설치 배치 기준은 `metadata/installation-layout.json`이며, 사용법은 `docs/modeling/installation-20261204/DEVELOPER-HANDOFF.md`를 따른다. 통합 뷰어는 `tools/modeling/installation/index.html?sku='+c['sku']+'`. 기존 installation-policy/검사 장면은 이전 검수 근거로 보존했으며 새 후면 배치 규칙과 합산하지 않는다. GLB·Fusion·Blender 원본과 문 동작은 그대로 보존했다. 수치가 확인된 설계 간격과 실물 설치 승인·통풍 성능·문 간섭은 분리하며 후자는 확인 필요다.\n'
  text(rp,s)
  if final:
   q=read(m/'qa/installation-layout.json');assert by[c['sku']]['asset_sha256']==q['asset_sha256']==c['asset_sha256']
   assert by[c['sku']]['contract_sha256']==c['contract_sha256']
   q['actual_browser_review']={'path':'docs/modeling/installation-20261204/r160-live-review.json','revision':'160','passed':True,'individual_controls':by[c['sku']]['individual_controls_tested']};write(m/'qa/installation-layout.json',q)
 # Existing viewers remain historical demonstrations, with an explicit route to current planning.
 for path,href in [('tools/modeling/viewer/inspection.html','../installation/index.html'),('tools/modeling/kimchi/viewer/index.html','../../installation/index.html')]:
  p=R/path;s=p.read_text('utf-8-sig');tag='<!-- installation-layout-20261204 -->'
  if tag not in s:
   notice=tag+'<p style="padding:10px;background:#fff2d7"><a href="'+href+'">47종 후면 방열·가구장 자동 연동 뷰어</a><br>이 화면의 고정 장면은 이전 개폐 검수용입니다. 현재 방열·가구장 설계는 위 전달본을 사용하세요.</p>'
   s=s.replace('<aside>','<aside>'+notice,1);text(p,s)
 handoff={'date':'2026-12-04','scope':'47 selected refrigerator and kimchi models only','model_count':47,'type_counts':counts,
  'viewer':'tools/modeling/installation/index.html','runtime_sha256':runtime,'registry_sha256':sha(D/'registry.json'),
  'node_regression':{'path':'docs/modeling/installation-20261204/regressions.json','cases':reg['cases'],'passed_models':47},
  'actual_browser':{'path':'docs/modeling/installation-20261204/r160-live-review.json','passed_models':47 if final else None,'revision':'160'},
  'current_revision_tool_use':{'Fusion':'not used; previous F3D/STEP preserved, hashes verified','Blender':'G646MEE021 v3 BLEND and inspection GLB actually opened in Blender 5.3 at frame 0; 268 named mesh world bounds compared. Read-only verification, no source save or GLB export. Evidence: docs/modeling/motion-self-collision-20261208/geometry-v2/blender-source-verification.json and .log. Other models not opened in Blender during this verification.','Three.js':'actual r160 browser GLB decoding/rendering, original controllers, independent clones, placement and rotation; runtime success separated from blocked full extraction and unverified physical kinematics'},
  'site_assessment':{'version':'site-assessment-20261204-v2','rule_files':'model metadata/site-requirements.json','tests':'docs/modeling/installation-20261204/site-assessment-v2/regressions.json','checks':read(D/'site-assessment-v2/regressions.json')['checks'],'outcomes':['space_satisfied','additional_work_required','not_feasible_current_conditions','needs_verification'],'actual_site_approval':False,'appearance_accuracy_validation':False},
  'remaining_implementation_WIP':[] if final else ['final browser UI edge cases and aggregate ZIP'],
  'physical_installation':'needs_verification','production_deployed':False}
 write(D/'handoff.json',handoff)
 progress=read(R/'docs/modeling/progress.json');progress['installation_layout']={
  'revision':'2026-12-04-v2','model_count':47,'status':'handoff_complete_physical_unverified' if final else 'engine_complete_browser_and_package_finalization_WIP',
  'type_counts':counts,'registry':'docs/modeling/installation-20261204/registry.json','handoff':'docs/modeling/installation-20261204/handoff.json',
  'geometry_preserved':True,'node_cases':reg['cases'],'actual_r160_passed':47 if final else None,
  'remaining_implementation_WIP':handoff['remaining_implementation_WIP'],'site_assessment':handoff['site_assessment'],'physical_installation':'needs_verification','production_deployed':False,
  'zip_manifest':'docs/modeling/installation-20261204/aggregate-package.json'};write(R/'docs/modeling/progress.json',progress)
 note='# 47종 설치 항목별 판정 v2 — 2026-12-04\n\n'+('실제 r160 47종 재검수와 판정 구현을 완료했다. 구현 WIP 없음. 통합 ZIP은 aggregate-package.json 기준.\n' if final else '공식 47종 계약·배치 엔진·원본 보존 및 항목별 판정 회귀 완료. 최종 r160·통합 ZIP은 WIP.\n')+f'\n일반{counts["freestanding"]} / 키친핏 계열{counts["kitchen_fit"]} / 설치 타입 미확인{counts["unknown"]} / 가구도어 결합형 완전 빌트인 확인{counts["fully_integrated"]}. 기존 미확인5종은 공식 필터 적용 후 정확 SKU가 남는 것을 실제 웹에서 확인했다. 상세 스펙 필드 누락과 분류 근거는 별도 기록했다.\n'+'\n후면 이격·환기 경로·급수·단차/다리·조절 후 장 높이·벽 몰딩/하부장 걸레받이·전체 문/서랍/김치통/뚜껑 경로·반입·서비스 인출·전기를 각각 반환한다. 결과는 공간 충족/추가 작업 필요/현재 조건 불가/확인 필요로 분리하며 비교값, 사유, 실측 지점, 선행 작업, 입력 출처와 공사 허용을 기록한다. 허용만으로 통과하지 않고 제품 이동·상승 후 이전 경로는 무효화한다.\n\n미공개 환기 유효면적, 호스 길이/굽힘 한계, 조절다리 인출 범위, 실물 경첩 전체 경로, 서비스 인출량과 현장 설비는 확인 필요다. 다음 자료: 정확 SKU 흡배기 도면/호스·다리 사양, 실제 분기점~급수구 경로/수압, 네 지지점 높이와 조절 후 최고점, 몰딩/걸레받이 좌표, 전체 개폐·김치통 인출 영상, 포장/검증된 분해 외형으로 전 반입 경로 및 콘센트/서비스 접근 실측. 운영 배포·현장 설치 승인·외관 정확도 재검증은 하지 않았다.\n'
 text(D/'NEXT.md',note)
 text(D/'site-assessment-v2/NEXT.md',note)
 p=R/'docs/modeling/NEXT.md';old=p.read_text('utf-8-sig');marker='<!-- installation-layout-20261204 -->'
 if marker in old:old=old.split('<!-- previous-modeling-next -->',1)[-1].lstrip()
 text(p,marker+'\n'+note+'\n<!-- previous-modeling-next -->\n'+old)
 print('FINALIZED',len(registry['models']),counts,'final',final)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--final',action='store_true');args=parser.parse_args();finalize(args.final)
