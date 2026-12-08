"""Current v4 display revision and remaining physical evidence are separate states."""
from pathlib import Path
import json,hashlib,argparse
R=Path(__file__).resolve().parents[3];M=R/'docs/modeling/motion-self-collision-20261208';D=M/'geometry-v3';OLD=R/'docs/modeling/installation-20261204';read=lambda p:json.loads(p.read_text('utf-8-sig'));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,v):
 with p.open('w',encoding='utf8',newline='\n') as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def main(final=False):
 plan=read(D/'revision-plan.json');reg=read(OLD/'registry.json');report=read(D/'verification.json');checked=read(D/'source-runtime-regressions.json');blend=read(D/'blend-reopen.json');assert checked['passed'] and blend['passed'];blocked=[x['sku'] for x in report['models'] if x['configured_full_extension']=='blocked_by_rendered_contact'];assert len(blocked)==14
 if final:
  live=read(D/'r160-live-review.json');assert live['revision']=='160' and len(live['review'])==47 and live['review_summary']['configured_full_extension_blocked']==14
  for c in reg['models']:
   q=next(x for x in live['review'] if x['sku']==c['sku']);assert q['asset_sha256']==c['asset_sha256'] and q['contract_sha256']==c['contract_sha256'] and q['physical_installation']=='needs_verification'
 for c in reg['models']:
  m=R/c['model_path'];mf=read(m/'metadata/delivery-manifest.json');v=read(m/'metadata/motion-verification.json');assert v['asset_sha256']==c['asset_sha256'];mf['motion_verification']=dict(path='metadata/motion-verification.json',sha256=sha(m/'metadata/motion-verification.json'),configured_full_extension=v['configured_full_extension'],physical_kinematics='needs_verification',verification_complete=False)
  if c['sku'] in {p['sku'] for p in plan['models']}:
   mf['motion_revision']['QA']='source reopened, clip/runtime matched; actual r160 checked' if final else 'source reopened and clip/runtime matched; browser review WIP'
   p=m/'README.md';s=p.read_text('utf-8-sig').replace('GLB·Fusion·Blender 원본과 문 동작은 그대로 보존했다.','이전 GLB·CAD·BLEND는 보존했으며 현재 문 동작은 v4 보완을 따른다.');marker='\n## 문 동작 v4 — 2026-12-08\n';s=s.split(marker)[0]+marker+'\nsource/v4 BLEND와 web/*-v4.glb, integration/motion-v4-controller.mjs 및 metadata/parts-motion.json을 함께 사용한다. 닫힌 메시·재질·서랍 치수는 유지하고 문 위치/회전 애니메이션을 보완했다. 공식 사진을 따른 시각화 재구성으로, 실제 힌지 법칙·냉동문 최대각·서랍 전 인출량과 설치 적합은 확인 필요다. CAD 고정 형상은 v3를 보존한다. 검수 범위와 남은 문제는 docs/modeling/motion-self-collision-20261208/geometry-v3/DEVELOPER-HANDOFF.md.\n';p.write_text(s,'utf8')
   for name in ['README-KO.md','integration/INSPECTION-KO.md']:
    p=m/name;s=p.read_text('utf-8-sig');tag='<!-- current-motion-v4 -->';end='<!-- previous-motion-delivery -->'
    if tag in s:s=s.split(end,1)[-1].lstrip()
    p.write_text(tag+'\n# 현재 문 동작 전달본 v4\n\n최신 가동 파일은 '+c['asset']+', 제어기는 integration/motion-v4-controller.mjs, 동작 데이터는 metadata/parts-motion.json이다. 새 편집 원본은 source/v4 BLEND이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존한다. 공식 사진 기반 시각화 보완이며 실제 힌지 법칙·냉동문 최대각·전 인출량은 확인 필요다. 이전 원본과 아래 이전 전달 기록은 보존했다. 상세 범위는 docs/modeling/motion-self-collision-20261208/geometry-v3/DEVELOPER-HANDOFF.md.\n\n'+end+'\n'+s,'utf8')
  write(m/'metadata/delivery-manifest.json',mf)
 q=read(M/'handoff.json');q.update(status='six_source_motions_revised_factory_kinematics_unverified',verification_complete=False,configured_full_extension_blocked_models=blocked,physical_kinematics_verified_models=0,verification_report='docs/modeling/motion-self-collision-20261208/geometry-v3/verification.json',source_motion_modified_models=[p['sku'] for p in plan['models']],previous_original_CAD_BLEND_GLBs_preserved=True,canonical_GLBS_replaced_by_versioned_v4_assets=6,actual_r160_runtime_checked_models=47 if final else None,runtime_module_sha256={f:sha(R/'tools/modeling/installation'/f)for f in ['viewer.mjs','rig-adapter.mjs','self-collision.mjs','motion-verification.mjs','reconstruct_g646_pose.mjs']});q['scope']='Revised six photo-guided display poses/BLEND door clips; continuous linear drawer/door contact check at fixed door angles. One-degree door/body samples are not continuous rotational collision proof. Real hinge law and full manufacturer travel remain unknown.';write(M/'handoff.json',q)
 v=dict(revision='photo-guided-20261208-v4',verification_run_complete=final,verification_complete=False,source_motion_modified_models=[p['sku'] for p in plan['models']],source_geometry_modified=False,canonical_GLBs_modified=True,all_previous_source_and_GLBs_preserved=True,runtime_checked_models=47 if final else None,configured_full_extension_blocked_models=blocked,physical_kinematics_verified_models=0,official_freezer_maximum_deg=None,official_full_drawer_travel_mm=None,original_angle_and_drawer_limits_preserved=True,production_deployed=False,next_required_evidence=['Exact-SKU freezer door opening plan or fixed-camera top-view real video through the complete range, including maximum body-referenced protrusion','Exact-SKU drawer outer dimensions and rail full extension travel, and applicable removal procedure','G646GBB341 separate review: existing guide-endpoint reconstruction is not replaced by another model; remaining 13 different-family models are not assigned G646 kinematics'])
 write(D/'handoff.json',v)
 old=read(OLD/'handoff.json');old['current_revision_tool_use']={'Fusion':'Open-document list and API documentation read only. No CAD edits/export. Existing v3 closed CAD solids preserved.','Blender':'Actually opened six own v3 BLEND sources, changed only door translation/rotation actions, saved v4 BLEND and exported actual closed/open/animated GLBs. Reopened all six sources and GLBs, compared mesh bounds and edited/reverted one vertex without saving. Evidence geometry-v3/*-blend.json and blend-reopen.json.','Three.js':'Actual r160 GLB/source-clip/runtime comparison; continuous linear drawer contact guard; one-degree sampled door/BodyCase check. Browser runtime is separate from factory hinge and physical installation verification.'};old['motion_revision']='docs/modeling/motion-self-collision-20261208/geometry-v3/handoff.json';write(OLD/'handoff.json',old)
 progress=read(R/'docs/modeling/progress.json');progress['motion_geometry_verification']=v;progress['motion_self_collision'].update(status=q['status'],raw_affected_models=14,guarded_affected_models=0,report='docs/modeling/motion-self-collision-20261208/handoff.json');write(R/'docs/modeling/progress.json',progress)
 text='''# 원본 동작 보완 v4 — 2026-12-08

6종의 기존 source/v3 BLEND를 실제로 열어 source/v4 BLEND와 새 closed/open/inspection-v4 GLB를 저장했다. 대상은 G646MEE021, G646GBB031, G646GBB021, D646GBB041, D646MEE021, D646SLL041이다. 기존 CAD·BLEND·GLB와 네이티브 제어기는 보존했다. Fusion은 문서 조회만 했으며 CAD를 수정/내보내지 않았다. 닫힌 고정 형상은 그대로이므로 CAD v3를 계속 연결한다. Blender에서는 문 위치·회전 키프레임만 다시 만들었고, 메시 정점·재질·서랍 크기·기존 임시 이동량과 각도 상한은 바꾸지 않았다.

## 근거와 수정의 의미

각 모델의 공식 빈 내부 사진 03~06과 G646MEE021에 연결된 공식 ZEROHINGE_SWING / G646_071 수납 영상을 확인했다. 정확 URL/파일/해시는 revision-plan.json과 official-media.json에 있다. 설명서의 서랍 분리 절차와 냉장칸 110도는 기존 공식 범위다. 이 자료는 제조사 내부 링크 길이·정확한 축·냉동문 최대각·레일 전 인출량을 제공하지 않는다.

기존 단조 안쪽 이동 추정이 최대로 열린 문을 서랍 입구 안에 남기는 문제를 보완했다. 닫힌 문 바깥 이음선을 **가상 회전 기준**으로 삼고, 기존 시각화 중간 이동 진폭을 유지하면서 열린 끝 자세의 안쪽 편향을 제거하는 부드러운 경로를 만들었다. 사진에서 문틀과 서랍 입구가 분리된 관계를 반영한 **시각화 재구성**이다. 선택한 가상 기준/보간식이 실제 경첩 치수나 실제 중간 경로로 확인됐다는 뜻은 아니다. 가족/타입이 다른 제품에 이 경로를 복사하지 않았다. 135mm·442mm 도해 값으로 축을 역산하지 않았다. 그림 기준과 실물 기준이 다르거나 경로가 미확인이므로 설치 판정은 확인 필요다.

## 실제 검수

새 BLEND와 GLB를 다시 열어 동일 이름 메시의 닫힘 경계를 대조했고 정점 편집/원복을 수행했다. source-runtime-regressions.json은 실제 내보낸 문 클립과 웹 제어 위치를 61개 키 지점마다 비교한 파일 수치 검사다. 미세한 차이는 파일 수치 정밀도이며 실물 정확도가 아니다. 6종의 설정된 시각화 서랍 이동은 문이 최대로 열린 상태에서 연속 선형 삼각형 접촉 검사에 막히지 않았다. 이 값은 공식 전 인출량으로 승격하지 않았다.

sampled-door-body.json은 문과 BodyCase 사이 1도 간격 표본 검사이며 모든 회전 구간의 연속 충돌 인증이 아니다. r160-top-angle-review.json/이미지는 같은 카메라의 0·45·90·110도다. 실제 r160 47종 제어·개폐·회전 결과는 r160-live-review.json이다. 이 화면 검수와 실물 설치 검증을 구분한다.

전체 47종 중 설정된 최대 인출에 여전히 도달하지 못하는 모델은 14종이다. 이전20종 결과는 geometry-v2 및 audit-before-v4.json에 보존했다. 남은14종의 정확 모델 지원 연결 설명서 텍스트 검색 기록은 remaining-evidence-search.json이며, 수치 미확인을 다른 모델 값으로 채우지 않았다. 필요한 자료는 정확 SKU 냉동문 전체 경로의 평면도/고정 상면 실물 영상·본체 기준 돌출량·서랍 외곽 치수·레일 전 인출량이다. 직접 실측하지 않았고 운영 배포·현장 승인은 하지 않았다.

개발자는 registry.json의 새 asset/controller와 모델별 parts-motion.json을 함께 사용한다. 공통 rig-adapter.mjs의 접촉 보호를 유지한다. 새 GLB 이름만 바꾸고 구 제어기를 연결하면 v4 동작이 일치하지 않는다. clips와 제어기를 동시에 재생하지 않는다. 사진 보정의 가상 경로를 설치 적합/불가의 물리 근거로 사용하지 않는다.
'''
 (D/'DEVELOPER-HANDOFF.md').write_text(text,'utf8');note='# 원본 동작 v4 및 남은 근거 — 2026-12-08\n\n6종 BLEND/문 클립/GLB 보완. 닫힌 메시·재질·서랍 크기·각도/이동량 상한 유지. 사진 기반 가상 경로이며 공장 경첩 법칙은 미확인이다. 현재 설정 최대 인출 미통과14종, 실물 경로/최대 인출량 검증은47종 모두 확인 필요. geometry-v3/DEVELOPER-HANDOFF.md 및 handoff.json 참조. 운영 배포 없음.\n';(D/'NEXT.md').write_text(note,'utf8');(M/'NEXT.md').write_text(note,'utf8');p=R/'docs/modeling/NEXT.md';old=p.read_text('utf-8-sig');tag='<!-- motion-source-v4 -->';end='<!-- previous-motion-source-next -->'
 if tag in old:old=old.split(end,1)[-1].lstrip()
 p.write_text(tag+'\n'+note+'\n'+end+'\n'+old,'utf8');print('SOURCE_MOTION_FINAL',final,'revised',6,'remaining',len(blocked),'factory_verified',0)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--final',action='store_true');main(p.parse_args().final)
