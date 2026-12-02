"""Exact-model developer files and provenance; no physical clearance approval."""
from pathlib import Path
import sys,json,shutil
sys.path.insert(0,str(Path(__file__).parent))
from selected_batch import R,QUEUE,read,write,sha
for x in QUEUE:
 sku=x['sku'];m=R/'models/lg/refrigerators'/sku;s=read(m/'metadata/parts-motion.json');e=read(m/'metadata/evidence-ledger.json');cad=read(m/'qa/cad-revision.json');model=s['model']
 for id,h in s['hinges'].items():h['range_status']=('official upper refrigerator '+str(h['max_deg']) if h['official_max_deg'] is not None else 'visualization temporary '+str(h['max_deg'])+'; exact official maximum unconfirmed')
 write(m/'metadata/parts-motion.json',s)
 e['visualization_estimate'].update(hinges={id:dict(axis_CAD_mm=h['pivot_mm'],closed_position_GLB_parent_local_m=h['closed_position_glb_m'],software_max_deg=h['max_deg'],official_max_deg=h['official_max_deg'],path=h.get('visualization_motion'),category='visualization_estimate except explicitly official upper limit',source='metadata/parts-motion.json#/hinges/'+id) for id,h in s['hinges'].items()},drawers={id:dict(software_travel_mm=d['travel_mm'],physical_travel_mm=None,software_open_guard_deg=d.get('minimum_door_open_deg'),guard_is_not_installation_rule=True,source='metadata/parts-motion.json#/drawers/'+id) for id,d in s['drawers'].items()},auxiliaries=s['auxiliaries'],internal_part_dimensions='Every unmeasured part bound/profile/radius in parts-motion.json is a photo reconstruction estimate',material_constants='RGB/roughness/transmission values in selected_parts.py are visual estimates, not measured material properties')
 write(m/'metadata/evidence-ledger.json',e)
 for name in ['selected-controller.mjs','selected-installation.mjs']:shutil.copyfile(R/'tools/modeling/viewer'/name,m/'integration'/name)
 cfg=s['configuration'];official=next((h['official_max_deg'] for id,h in s['hinges'].items() if h['official_max_deg'] is not None),None);lineage=read(m/'metadata/lineage.json');origin='자체 보존 원본에서 이어서 수정했다.' if not lineage.get('derived_from_model') else '별도 원본이 없어 T876MEE1H1.CKOR의 보존 원본에서 파생했다. 정확 모델별 공식 치수·구성·사진의 일치와 에센스화이트 색상 차이를 metadata/lineage.json에 기록했다. 제조사 CAD 동일성은 주장하지 않는다.'
 doors='\n'.join(f"| {id} | {h['max_deg']}° | {'공식 상부 냉장문' if h['official_max_deg'] is not None else '시각화 임시·공식 미확인'} |" for id,h in s['hinges'].items())
 drawers='\n'.join(f"| {id} | {d['travel_mm']}mm | 시각화 임시 |" for id,d in s['drawers'].items())
 (m/'README-KO.md').write_text(f'''# {sku} 전달본

2026-12-02. {origin}
입력 원본·이전 커밋을 보존했다. 수정 가능한 F3D·STEP·BLEND는 source/v2/,
실제 GLB와 애니메이션은 web/에 있다. 입력 baseline은 저장소에 보존하고 ZIP에는 중복하지 않는다.

공식 외형: {'×'.join(map(str,s['nominal_whd_mm']))}mm(폭×높이×깊이).
공식 상부 최대각: {str(official)+'°(냉장칸에만 적용)' if official else '미확인 — 소프트웨어 한계각과 구분'}.
외장: {cfg['color']} / {cfg['finish']}.
매직스페이스 구성 {cfg['magic_count']}개, 접이 선반 {'1단' if cfg['fold'] else '없음'}.
공식 제품: {cfg['product_url']}

사진·공용 설명서의 해당 구성만 사용했다. 문 안쪽·선반·속이 빈 라이너·바스켓·서랍·얼음틀을 포함한다.
부품 ID와 단위·계층·각도·이동량·근거는 metadata/parts-motion.json과 evidence-ledger.json을 읽는다.
상부 공식 최대각을 냉동문·외측 도어에 복사하지 않았다. 모든 축·중간 이동 경로, 내부 치수,
문 두께가 공식으로 확인되지 않은 구성, 서랍 거리와 수납 조건은 시각화용 추정이다.

Fusion에서 기존 {cad['retained_original_bodies']}바디·{cad['retained_original_history']}이력을 보존해
닫힌 솔리드를 수정·보완했다. Blender에서 재질·가동 계층·{s['clip_count']}개 액션을 만들고
실제 GLB {len(s['asset_kinds'])}종을 내보냈다. Fusion 제조 기구를 해석하거나 실제 복합 링크를 검증한 CAD는 아니다.
추가 상세는 전체 치수 변경에 모두 자동 대응하는 공장용 파라메트릭 설계가 아니다.
공통 CAD/BLEND/GLB 바디 경계를 비교하고, 원본을 실제 재열기·편집/원복했다.
실행 로그와 파일 해시는 qa/TOOL-USAGE-AUDIT-KO.md와 최종 metadata/delivery-manifest.json을 읽는다.

닫힘/열림 자료 재현 점수는 qa/reference-review.json에 별도 기록한다.
제작 전에 고정한32개 기준으로 평가하며 실물 정확도 백분율이 아니다.
qa/*-render-config.json은 실제 출력 GLB를 새로 가져온 비교 렌더의 출처 해시다.
qa/viewer-review.json은 실제 r160 화면 검수이며 Node 파일 검수와 구분했다.

실제 문·서랍과 옆장의 개폐 간섭은 **확인 필요**다. 임시 애니메이션이 통과하거나 충돌해도
실제 설치 적합·불가를 확정하지 않는다. 뒤/같은선/앞 옆장 위치와 닫힌 외곽 배치를 분리한다.
일반 설명서 이격·특수 가구장·키트 조건도 기준면과 적용 구성별로 보존한다.
운영 HouseTwin 설치 화면 연결·배포는 하지 않았다.

필요 자료: **{sku} 문 개폐 평면도 또는 실물 상면 영상, 본체 측면 기준 문·손잡이 최대 돌출량,
공식 미확인 문별 최대각, 내부 서랍 실제 이동량과 탈착 여유**.
''','utf8')
 (m/'integration/README-KO.md').write_text(f'''# {sku} — r160 개발자 연결

단위 m, Y-up, +Z 전면, 바닥 중앙 기준점, scale1이다.
{model}-interactive.glb와 metadata/parts-motion.json, selected-controller.mjs,
selected-installation.mjs, metadata/installation-policy.json, metadata/evidence-ledger.json을 함께 사용한다.
GLB 내부 SKU가 맞는지 제어기가 검사한다. 같은 루트에 제어기를 중복 연결하지 않는다.

```js
import {{createFridgeController}} from './selected-controller.mjs';
const rig = createFridgeController(gltf.scene, spec);
rig.openAll({{animate:true}}); // 본문을 연다. 외측 매직스페이스는 개별 제어한다.
rig.setDoor(Object.keys(spec.hinges)[0], 45);
rig.update(deltaSeconds); // 매 프레임
rig.closeAll({{animate:true}});
// 제품 제거 시 rig.dispose(); geometry/texture 수명은 호스트가 관리한다.
```

| 문 ID | 소프트웨어 범위 상한 | 근거 |
|---|---|---|
{doors}

| 서랍 ID | 소프트웨어 이동량 | 근거 |
|---|---|---|
{drawers}

문은0..상한의 절대각, 서랍은0..1로 제어한다. setDrawer(id,fraction),
setShelf(fraction)(해당 접이 선반이 있는 모델만)를 사용한다.
90° 문 조건과 자동 수납은 시각화 조작 가드이며 실물 인출·탈착 조건이 아니다.
문 닫기 전에 해당 내부 서랍을 수납한다. 루트 회전/위치와 개별 문 회전을 구분한다.
메시·패킹·바스켓·그립의 부모 계층과 안정적인 ID를 유지한다.
매직스페이스가 있는 모델은 외측 도어를 본문 아래 별도 노드로 두었다. 본문과 외측의 상한·근거는 위 표에서 각각 읽는다.
AnimationMixer와 제어기를 같은 노드에 동시에 적용하지 않는다. 독립 클립을 직접 쓰면
1회 재생·범위 제한·서랍 수납·보존막 연동·임시 라벨을 호스트가 처리해야 한다.

selected-installation.mjs의 assessInstallation(spec,policy,input)은 닫힌 외곽 배치와
개폐 간섭을 분리한다. 문/서랍 간섭은 항상 needs_verification/확인 필요다.
임시 메시 충돌이나 누락 데이터·임의 검증 플래그로 설치 적합/불가를 확정하지 않는다.
공식 일반 이격과 조건별 근거는 metadata/installation-policy.json의 rules를 별도로 표시한다.
0mm나 확정값으로 대체하지 않는다. 운영 설치 서비스 연결은 호스트 개발자가 수행한다.

로컬 검수: 압축을 푼 루트에서 python tools/modeling/serve_viewer.py --port 8769
주소: http://127.0.0.1:8769/tools/modeling/viewer/selected.html?sku={sku}
개별 ZIP은 해당 모델만 선택되며 통합 ZIP은16개 신규 모델을 선택할 수 있다.
Three.js0.160.0과 LICENSE를 포함한다. file:// 대신 로컬 서버로 실행한다.
''','utf8')
 print('HANDOFF_PREPARED',sku,flush=True)
