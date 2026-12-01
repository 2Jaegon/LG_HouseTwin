"""Variant/source/motion checkpoint, before final reference review."""
from pathlib import Path
import json,hashlib
r=Path(__file__).resolve().parents[2];m=r/'models/lg/refrigerators/A202W.AKOR';s=r/'models/lg/refrigerators/A202S.AKOR'
def read(p):return json.loads(p.read_text('utf8'))
def dump(p,q):p.write_text(json.dumps(q,ensure_ascii=False,indent=2)+'\n','utf8')
for test in ['blend-reopen','fusion-reopen','clearance-review','motion-regression']:assert read(m/'qa'/f'{test}.json')['passed']
assert len(list((m/'web').glob('*.glb')))==4
txt=(s/'integration/README-KO.md').read_text('utf8').replace('A202S','A202W').replace('viewer/a202.html','viewer/a202w.html')
txt+='\nA202W는 공식 사진·규격·기능과 동일한 b77 원본을 확인한 공통 형상 색상 파생본입니다.\nA202S f5011d6에서 보완한 형상을 이어받았고, 화이트 에나멜/본체 PBR을 별도로 적용했습니다.\n형상 재사용과 원본 해시는 metadata/lineage.json에 기록했습니다. SDK 동작 계약은 공통입니다.\n화이트 외장은 비금속 재질이며 색·광택은 공식 사진 추정값입니다.\n'
txt=txt.replace('control.setDoor(125, {animate:true});','control.setDoor(125); // Initial individual pull: open door immediately first.')
(m/'integration/README-KO.md').write_text(txt,'utf8')
(m/'README-KO.md').write_text('''# A202W.AKOR — 슈퍼화이트

공식 사진/설명서/규격을 확인한200L 일반 냉동고입니다.600×1,383×629mm,
우측 힌지1문,투명 서랍6단+상단 얼음보관1단입니다.
인수인계의 A202S/W 공통 b77 원본4종을 source/baseline에 보존했습니다.
공식 모델별 사진·규격·기능과 동일 원본 해시를 확인한 뒤 A202S f5011d6의
보완된 공통 형상을 명시적으로 이어받고, W 화이트 외장 재질을 적용했습니다.
독립적으로 새 형상을 제작했다는 뜻이 아니며 계보는 metadata/lineage.json입니다.

source/v2의 F3D/STEP/BLEND와 web의 실제 GLB4종을 저장했습니다.
275 대응 솔리드,BLEND 편집 텍스트13개,GLB 메시288개와8개 동작 클립입니다.
개발자 제어 규약은 integration/README-KO.md입니다. 외부 폰트/이미지 없이 GLB를
로드하며 바닥 중앙,m,Y-up,+Z 정면,scale1을 유지하세요.

공식 최대각과 서랍 이동량은 미확인입니다. 문135도,사진자세125도,
서랍275/최하단245/얼음220mm,인출 허용100도는 임시 재현값입니다.
F1160/G1025는 설명서 개방 외곽 길이이며 숨은 축·최대각의 공식값이 아닙니다.
일반 독립형 모델에 빌트인/복합경첩 경로를 임의로 적용하지 않았습니다.

최종 검수는 qa/delivery-audit.json과 qa/checklist.json을 확인하세요.
점수는 고정32개 항목의 자료 재현 검수이며 실물 정확도 백분율이 아닙니다.
웹 배포와 개발자에게 메시지 발송은 수행하지 않았습니다.

<!-- delivery-status -->
형상·화이트 재질과 실제 파일/소스 검사를 저장했습니다. 최종 열린 상태 사진
대조는 진행 중입니다. 실제 브라우저 전체 조작 검수는 도구의 URL 확인 정책으로
중단되어 미완료입니다. HTTP/Node 검사를 UI 검수로 집계하지 않습니다.
<!-- /delivery-status -->
''','utf8')
dump(m/'qa/browser-blocker.json',dict(actual_full_browser_gate_passed=False,attempted='2026-12-01',viewer_url='http://127.0.0.1:8767/tools/modeling/viewer/a202w.html',CUA_error='computer-use request timed out: service_info',Windows_helper_recovered_inventory=True,Windows_browser_policy_block='Computer Use stopped because it could not determine the current browser URL on Windows with enough confidence to enforce policy',UI_inputs_stopped=True,actual_model_load_observed=False,actual_UI_controls_verified=False,pending=['Observe exact r160 actual GLB SHA in browser','Open/close/intermediate and all7 individual drawer pulls','Root yaw0/90/180/270/360 and camera drag','Switch all four actual GLB files and check browser console'],not_substituted_by_HTTP_or_Node=True))
p=read(r/'docs/modeling/progress.json');p['models']['A202W.AKOR'].update(status='white_variant_sources_and_bounded_motion_saved_final_review_WIP',last_completed_stage='Explicit verified geometry derivation, white source appearance/PBR, four actual GLBs;275 source bounds and r160 serialized motions passed',remaining=['Final own W open/drawer detail photo comparison and portable developer package','Actual r160 UI blocked by browser URL-confidence policy; do not retry UI in this turn','Manufacturer maximum angle/strokes remain unconfirmed'],next_resume='Finish independent actual-GLB reference review and package in current request; preserve explicit pending UI gate')
dump(r/'docs/modeling/progress.json',p)
(r/'docs/modeling/NEXT.md').write_text('''# Active A202W.AKOR — variant sources/motion saved, final review WIP

Official shared-geometry scope frozen in9534f5b. White CAD and BLEND appearance
saved,275 shared solids/13 text/288 GLB meshes. Source reopens/edit-revert/bounds,
selected panel/drawer clearances and actual serialized r160 motion checks pass.
Four actual GLBs and own SDK/viewer saved. Remaining W open/detail renders and
reference review/package must finish in this request. No score inherited from S.
CUA service_info failed; Windows helper then recovered inventory, but navigation
was stopped by URL-confidence policy. No further UI inputs this turn. Actual load,
all7 pulls, open/close, yaw/orbit/file switch and console gate remain pending.
135deg and all275/245/220mm strokes/100deg guard are temporary. No deployment.
Next untouched inventory candidate after W: B053S14.AKOR.
''','utf8')
print('A202W source/motion checkpoint saved, final review still WIP')
