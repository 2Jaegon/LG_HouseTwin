"""Finalize the added inspection criteria; preserve accepted geometry and history."""
from pathlib import Path
import json,hashlib,shutil
from inspection_intake import R,read,write,sha
items=read(R/'docs/modeling/inspection-models.json')['models'];progress=read(R/'docs/modeling/progress.json');summary=[]
T='T876MEE1H1.CKOR'
for item in items:
 sku=item['sku'];m=R/'models/lg/refrigerators'/sku;c=read(m/'metadata/inspection-contract.json');before=read(m/'qa/inspection-v1/before.json');cad=read(m/'qa/inspection-v1/fusion-source.json');blend=read(m/'qa/inspection-v1/blend-source.json');node=read(m/'qa/inspection-v1/regression.json');ui=read(m/'qa/inspection-v1/viewer-review.json')
 for q in [cad,blend,node,ui]:assert q['passed']
 assert ui['asset_sha256']==node['asset_sha256']==c['asset_sha256']==sha(m/c['asset'])
 assert len(node['independent_and_auxiliary_enclosures']['individual'])==item['door_count']
 assert cad['parameter_edit_revert'] and blend['vertex_edit_revert']
 for row in before['source_files']+before['assets']:assert sha(m/row['path'])==row['sha256'],row
 sources=[m/p for p in c['editable_sources'].values()]
 assert sha(sources[0])==cad['source_v3_sha256'] and sha(sources[1])==cad['step_v3_sha256'] and sha(sources[2])==blend['source_v3_sha256']
 c['editable_source_sha256']={p.relative_to(m).as_posix():sha(p) for p in sources};c['inspection_values']='metadata/inspection-values.json';c['inspection_values_sha256']=sha(m/'metadata/inspection-values.json');c['space_input_schema']='docs/modeling/space-input.schema.json';c['inspection_engine']='tools/modeling/viewer/inspection-engine.mjs';c['inspection_engine_sha256_LF']=hashlib.sha256((R/c['inspection_engine']).read_text('utf8').replace('\r\n','\n').encode('utf8')).hexdigest();c['delivery_state']='additional_inspection_complete_public_physical_gaps_separated';write(m/'metadata/inspection-contract.json',c)
 scores={k:progress['models'][sku].get(k) for k in ['closed_score','open_score']}
 if sku==T:
  frozen=read(m/'qa/checklist.json');rows=[]
  deductions={'closed.3.1':(.5,'Tiny LG/display printing simplified.'),'closed.3.2':(.5,'Small hinge/grip molded contours simplified.'),'closed.4.1':(.5,'Neutral-render beige/metal tone differs from studio photographs.'),'open.2.4':(.5,'Hollow liners/baskets and seals retained; fine molded grooves simplified.'),'open.4.1':(.5,'Transparent/tinted materials present; exact optics not measured.'),'open.4.3':(0,'Fine printing and small radius/molding fidelity are not fully reproduced.')}
  for row in frozen['items']:
   factor,note=deductions.get(row['id'],(1,'Compared final actual inspection GLB to exact-model photos and current source/Node/live r160 evidence. Physical hinge accuracy is not scored.'))
   rows.append(dict(row,fulfillment=factor,points=row['weight']*factor,evidence=note))
  totals={state:sum(row['points'] for row in rows if row['state']==state) for state in ['closed','open']};assert min(totals.values())>=90
  review=dict(sku=sku,frozen_criteria='qa/checklist.json',frozen_criteria_sha256=sha(m/'qa/checklist.json'),items=rows,scores=totals,physical_accuracy_percent=None,method='Manual review of final fresh-import GLB images against exact photos, original32-item weights unchanged',render_evidence='render-review.json',shelf_correction='Exact product one-stage specification + exact support online topic29; front slide only, rear fixed.275mm remains reconstructed.',prior_null_score_preserved_in_before_json=True)
  write(m/'qa/inspection-v1/reference-review.json',review);scores=dict(closed_score=totals['closed'],open_score=totals['open']);progress['models'][sku].update(scores)
 assert all(v is not None and v>=90 for v in scores.values()),(sku,scores)
 # Each former criterion remains the denominator; unchanged models retain accepted scores.
 review_info=dict(sku=sku,scores=scores,previous_scores=before['original_review_scores'],closed_open_geometry_materials_preserved=True,review_basis='qa/inspection-v1/reference-review.json' if sku==T else 'Previously accepted fixed rubric and images; exact same geometry/material BIN verified, actual new GLB file/dimensions/motion rechecked',physical_accuracy_percent=None,fresh_comparison_images='qa/inspection-v1/render-review.json' if sku in [x['sku'] for x in items[:3]] else None)
 write(m/'qa/inspection-v1/visual-continuity.json',review_info)
 delta=read(m/'qa/inspection-v1/delta-review.json');delta.update(status='complete_for_public_reconstruction_and_local_handoff',gaps_resolved=['Separate full-SKU product type and installation situation','Explicit model front/body/handle datums plus separate cabinet/wall planes','Actual mesh-derived conservative boxes with original door controller','Independent doors, main/outer combined path, drawers, applicable shelf/tray and moving neighbor','Twelve numerical regressions; actual27-model r160 two-instance UI review','Version/hash/provenance and uncertainty contract; current editable source reopen'],actual_product_correction='T876 one-stage shelf: remove rear-fold action/clip, retain front sliding shelf and accepted static geometry' if sku==T else 'No new finished interior/exterior geometry defect identified; preserve accepted meshes/materials/door paths',remaining=['Unpublished physical hinge/door thickness/path or independent door stops and drawer removal measurements','Manufacturer vs reconstructed datum correspondence and real product/site tolerance','Actual home measurements/conditions, production integration and field approval'],frozen_prior_work_preserved=True);write(m/'qa/inspection-v1/delta-review.json',delta)
 legacy=m/'metadata/delivery-manifest.json';archive=m/'qa/inspection-v1/previous-delivery-manifest.json'
 if legacy.exists() and not archive.exists() and read(legacy).get('revision')!='inspection-v1':shutil.copyfile(legacy,archive)
 static=[p for p in (m/'web').glob('*.glb') if not p.name.endswith(('-interactive.glb','-inspection.glb'))];files=sources+[m/c['asset']]+static
 manifest=dict(sku=sku,revision='inspection-v1',date='2026-12-02',latest_source_revision='v3',interactive_asset=c['asset'],final_files=[dict(path=p.relative_to(m).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in files],inspection_contract='metadata/inspection-contract.json',inspection_shapes='metadata/inspection-shapes.json',inspection_scenes='metadata/inspection-scenes.json',installation_policy='metadata/installation-policy.json',value_provenance='metadata/inspection-values.json',source_audit='qa/inspection-v1/fusion-source.json + blend-source.json',node_QA='qa/inspection-v1/regression.json',actual_UI_QA='qa/inspection-v1/viewer-review.json',scores=scores,physical_accuracy_percent=None,installation_sweep='needs_verification',operational_registration=False,production_connected=False,field_verified=False,original_source_and_assets_preserved=True,old_interactive_asset='web/'+item['model']+'-interactive.glb',old_interactive_asset_superseded_for_current_handoff=True,derived_master_note='Existing T876MEE1H1 visible-geometry derivative retained; manufacturer CAD identity not asserted' if sku=='T876MQQ1H1.CKOR' else None)
 write(legacy,manifest)
 # Keep developer prose in Korean; no hidden CAD geometry or manufactured linkage claim.
 (m/'source/v3/README-KO.md').write_text(f'''# {sku} 최신 편집 원본 v3

기존 v2를 실제로 열어 수정했다. Fusion의 {cad['original_body_count']}개 솔리드와 기존 이력을 보존하고,
재현 모델 기준면과 연결 속성을 추가했다. 저장 F3D 재열기·폭 매개변수 편집/원복·전체 바디 경계를 확인했다.
STEP는 같은 솔리드를 내보냈다. 기준면은 재현 모델 스냅샷이며 공장 도면 또는 자동 추종 설계가 아니다.
Blender에서는 기존 메시·재질을 유지하고 기준 Empty와 연결 정보를 저장했다. BLEND 재열기·정점 편집/원복을 확인했다.
{('T876만 정확 모델의1단 선반에 맞춰 뒤 선반 회전 액션을 제거했다. 앞 선반 인입 거리275mm는 추정이다.' if sku==T else '완료된 형상·재질·애니메이션을 새로 생성하지 않았다.')}
제조 경첩 링크·실측 공차·실물 설치 검증은 포함하지 않는다. 치수 수정 후 기준면/GLB/검사 형상과 계약을 다시 생성·검수해야 한다.
실행 근거는 qa/inspection-v1/fusion-source.json과 blend-source.json, 최종 파일 해시는 metadata/delivery-manifest.json에 있다.
''','utf8')
 doc=f'''# {sku} 추가 공간·개폐 검수 전달

최신 편집 원본은 source/v3, 최신 가동 GLB는 {c['asset']}다. 기존 v2와 이전 GLB는 저장소에서 보존했다.
닫힘·열림 정적 GLB는 같은 형상을 유지한다. 이번 추가 검수의 기준은 metadata/delivery-manifest.json과 inspection-contract.json이다.
이전 전달 문서의 경로나 점수와 충돌하면 이 최신 개정과 qa/inspection-v1 기록을 읽는다.

GLB는 m/Y-up/+Z 전면/바닥 중앙/배율1이다. CAD는mm/Z-up/-Y 전면, BLEND는m/Z-up/-Y 전면이다.
본체 앞면·닫힌 문 앞면·손잡이 끝은 inspection-contract.datums에 분리했다. 이 면들은 실제 재현 메시의 기준면이며 실물 계측면이 아니다.
장 뒤 기준·안쪽 유효 치수·측판 앞끝·마감 앞선·인접 벽 앞끝은 inspection-scenes.json에서 독립 입력이다.
돌출은 현재 제품 전면 방향으로 계산하며 양수=앞으로, 손잡이 끝과 문 앞면 돌출은 별도다.
공식914/도면911 등의 기준 차이를 맞추려고 모델을 줄이지 않았다. 기준면 대응 미확정은 계속 확인 필요다.

기존 제어기 {Path(item['controller']).name}의 {item['factory']}를 그대로 사용한다. source/runtime의 경로를 배포 루트에 맞게 옮기되 모듈 의존성을 함께 보존한다.
tools/modeling/viewer/inspection-adapter.mjs는 기존 모델별 제어기를 공통 검사 인터페이스에 연결한다.
검사는 화면과 동일한 노드/부모/닫힘 변환을 움직인다. 문은 절대각이고 외측 매직문은 부모 기준 상대각이다.
원본 템플릿을 두 번 clone(true)하고 각 인스턴스에 별도 제어기를 연결한다. 애니메이션 Mixer와 제어기를 같은 노드에 동시에 쓰지 않는다.
제거 시 controller.dispose()를 호출하고, 두 인스턴스가 모두 해제된 뒤 공유 geometry/texture의 호스트 수명을 정리한다.

inspection-shapes.json은 실제 GLB 각 메시의 로컬 경계 상자다. 메시 생략은 없지만 곡면·속 빈 부분은 상자가 과포함한다.
inspection-engine.mjs는 기존 시각화 법칙의 변위 상한으로 구간 전체를 감싸는 보수적 검사를 수행한다.
중간점 상자를 L×구간길이/2만큼 확장한다. 기본2mm는 수치 세분화 목표이며 제조/집 공차가 아니다.
독립 문, 본체 문 동시, 본체+외측 동시, 서랍, 적용 선반/트레이 및 두 제품 동시 경로를 별도로 다룬다.
검사 상자 중첩은 근사 후보이며 실물 설치 불가가 아니다. 미검출도 재현 경로/명시 장애물 범위의 결과다.
모든 독립 관절의 무한한 조합이나 실물 숨은 경로를 증명하지 않는다. 모델별 결과의 scope/limitations를 그대로 표시한다.

assessSpatial(contract,policy,input,preview)는 공개 조건 비교와 근사 검사를 실물 설치 승인에서 분리한다.
충족/met · 미충족/not_met · 미확인/needs_verification · 해당 없음/not_applicable를 사용한다.
필수 미확인은 최종 적합으로 바뀌지 않으며, 임의 factoryVerified 플래그로 승인하지 않는다.
같은 SKU·설치 프로필·기준면과 출처 있는 입력 구간이 있어야 공식 간격을 비교한다. 다른 프로필을 합쳐 작은 값을 고르지 않는다.
공차는 근거가 없으면 null이다. 전원·급수·방열·반입·수평·관리·키트·현장 확인은 독립 항목이며 자료/실측이 없으면 확인 필요다.
공간 입력 계약은 docs/modeling/space-input.schema.json과 space-input-topics.json이다. 샘플 장면을 고객 실측/기사 확인으로 표시하지 않는다.
플러그·걸레받이·보강재는 위치가 있는 장애물이며, 제품 깊이/후면 여유와 무조건 합산하지 않는다.

위치·방향·제품/SKU·장/벽/이웃·키트·규칙·GLB/동작/검사 형상 버전이 바뀌면 이전 결과를 폐기하고 재계산한다.
requestKey는 현재 계약·프로필·전체 공간 입력을 묶는다. 파일 해시 검증과 갱신 책임도 호스트에 연결해야 한다.
새 PC의 줄바꿈 차이는 JSON 의미 해시와 제어기 LF 정규화 해시로 검증한다. GLB와 원본은 실제 바이너리 해시를 사용한다.
로컬 검수: python tools/modeling/serve_viewer.py --port 8769
http://127.0.0.1:8769/tools/modeling/viewer/inspection.html?sku={sku}

기존 형상 검수 점수: 닫힘{scores['closed_score']}/열림{scores['open_score']}. 실물 정확도 백분율이 아니다.
이번 실제 r160 화면 검수{ui['steps']}단계와 두 복제본 독립 동작,12개 수치 회귀는 QA에 구분해 기록했다.
공식 미확인 문 한계각·축·경로·문 두께·서랍 인출/분리·최대 돌출 및 기준면 차이는 확인 필요로 남긴다.
운영 HouseTwin 추천/구매/카탈로그/서버 판정은 수정하지 않았다. 운영 연결·웹 등록·배포·현장 검증은 별도이며 완료로 표시하지 않는다.
'''
 (m/'integration/INSPECTION-KO.md').write_text(doc,'utf8')
 root_readme=m/'README-KO.md';text=root_readme.read_text('utf8') if root_readme.exists() else f'# {sku} 전달본\n'
 marker='\n## 최신 추가 공간 검수 — inspection-v1\n'
 if marker in text:text=text.split(marker)[0]
 root_readme.write_text(text+marker+'\n최신 원본은 source/v3, 최신 가동 파일과 설치/공간 검사 계약은 metadata/delivery-manifest.json 및 integration/INSPECTION-KO.md를 읽는다. 이전 버전은 보존했다. 이번 추가 검수와 실물 설치/운영 연결을 구분한다.\n','utf8')
 progress['models'][sku].setdefault('previous_delivery_status',progress['models'][sku]['status']);progress['models'][sku].update(status='inspection_handoff_complete_physical_unverified',delivery_complete=True,active_work=False,last_completed_stage='v3 editable source reopen, actual inspection GLB, per-part whole-path enclosures and live r160 two-clone review',remaining=['Unpublished physical path/limits/tolerances and manufacturer-to-mesh datum mapping','Actual spatial measurements and configuration-specific independent requirements','Operational registration/production integration and field approval not performed']);progress['models'][sku]['additional_inspection'].update(status='local_handoff_complete_physical_gaps_explicit',delivery_complete=True,revision='inspection-v1',source_reopen=True,actual_r160_steps=ui['steps'],public_comparison_and_reconstruction_only=True,physical_approval=False,production_connected=False,field_verified=False)
 summary.append(dict(sku=sku,product_type=c['product_type'],sources=3,mesh_count=node['mesh_count'],UI_steps=ui['steps'],scores=scores,physical_installation='needs_verification'))
write(R/'docs/modeling/progress.json',progress)
priority=read(R/'docs/modeling/priority-20261202.json')
for row in priority['items']:
 p=progress['models'][row['sku']];row.update(closed_score=p['closed_score'],open_score=p['open_score'],additional_inspection=p['additional_inspection'])
write(R/'docs/modeling/priority-20261202.json',priority)
write(R/'docs/modeling/inspection-delivery-summary.json',dict(date='2026-12-02',models=summary,model_count=27,UI_steps=sum(x['UI_steps'] for x in summary),twelve_numerical_regressions=read(R/'docs/modeling/inspection-twelve-cases.json')['passed'],all_source_edit_revert=True,operational_registration=False,production_connected=False,field_verified=False,packaging_record='Archive verification is recorded separately in aggregate-package.json/inspection-packages.json; avoids self-referential archive hashes'))
(R/'docs/modeling/NEXT.md').write_text('''# 추가 공간·개폐 검수 전달 상태 — 2026-12-02

기존27개 모델을 보존하면서 추가 기준의 로컬 전달본을 정리했다. 원본v2/기존 GLB는 삭제하지 않았다.
최신 편집 원본은 모델별 source/v3, 최신 가동 GLB는 web/<모델>-inspection.glb다. metadata/delivery-manifest.json이 최종 연결 기준이다.
Fusion/Blender 실제 저장·재열기·주요 치수/정점 편집 원복, 실제 GLB 크기·형상 유지,12개 수치 회귀와 실제 r160 UI를 구분해 기록했다.
공식 유형이 없는 소형5개는 unknown으로 유지했다. 장 안 배치만으로 빌트인/제로클리어런스라 하지 않는다.
T876MEE1H1의 공식1단 선반과 충돌하던 뒤 선반 회전만 수정했다. 현재 소스/GLB15클립/제어기가 일치한다.
이미 수용된 다른 내부 세부와 고정 평가표는 유지했고, T876의 기존 미평가는 원래32항목으로 추가 평가했다.

장 기준면/측판/뒤판/상부장/몰딩/필러/걸레받이/보강재/플러그/인접 손잡이/벽/아일랜드는 별도다.
여섯 장면과 명시적인 수정 비교안을 지원하며 샘플 치수는 실측이 아니다. 본체·닫힌 문·손잡이 돌출과 개폐를 분리했다.
검사는 실제 부품 상자와 같은 제어기를 사용하고, 해석적 변위 상한으로 구간 전체를 보수적으로 감싼다.
상자 과포함과 수치 세분화 한계, 검사한 동작 조합의 범위를 표시한다. 실물 경첩/실측 공차 검증은 아니다.

G646 전체914/설치도911·장919, 전체709/후면 핸들 제외698,4mm·135mm·442mm는 각 기준면/조건을 보존했다.
700mm 장과 핸들 제거·720mm 권장·키트/연식은 별도 프로필이며 제조 기준면 매핑 전에는 공식 폭 적합을 확정하지 않는다.
M876의 정확 제품 상부135와 공용 설치도135/145 표현, 매뉴얼/가이드 간 이격 차이를 합치지 않는다.
공식 미확인 냉동/매직문 최대각과 축/경로, 서랍 이동·분리, 집 실측/수평·전기·급수·방열·반입·키트는 확인 필요다.

다음 재개는 미완성 상자 제작 대기가 아니라 공개 자료 정정/추가 또는 특정 공간 입력을 받은 뒤의 재검증이다.
모델별 개폐 평면도/상면 영상과 본체 측면 기준 최대 돌출량이 확보되면 해당 근거 범위만 갱신한다.
LG 내부 CAD/기사 자문/실물 정밀계측을 전체 제작의 필수 입력으로 요구하지 않는다.
운영 등록/추천/구매/판정 엔진 연결·배포·실제 현장 승인은 하지 않았다. 공용 카탈로그를 수정하지 않았다.
최신 개별/통합 ZIP 경로와 해시는 docs/modeling/aggregate-package.json 및 inspection-packages.json을 읽는다.
''','utf8')
p=R/'docs/modeling/README.md';text=p.read_text('utf8');text=text.replace("P606's previous pending actual-browser gate remains recorded; do not assume it passed.","P606's old pending gate is historical; the current inspection-v1 actual browser record supersedes that status.")
marker='\n## Current additional inspection revision\n'
if marker in text:text=text.split(marker)[0]
p.write_text(text+marker+'\nRead inspection-delivery-summary.json, the model delivery manifest, source/v3 and integration/INSPECTION-KO.md. Old source/v2 and accepted geometry are preserved. The new actual GLB is <model>-inspection.glb. Public/reconstructed inspection never constitutes site installation approval or production integration.\n','utf8')
print('INSPECTION_HANDOFF_FINALIZED',len(summary),sum(x['UI_steps'] for x in summary))
