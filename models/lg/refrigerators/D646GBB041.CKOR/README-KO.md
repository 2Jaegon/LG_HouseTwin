<!-- current-motion-v4 -->
# 현재 문·서랍 동작 전달본 v4

web/D646GBB041-inspection-v4.glb + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 source/v4/D646GBB041-v4.blend이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/geometry-v3/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.

<!-- previous-motion-delivery -->
# D646GBB041.CKOR 전달본

기존 D646 F3D/STEP/BLEND/GLB에서 이어서 수정했다. 입력 사본 `source/baseline`은 보존했다.
현재 원본은 `source/v2`, 실제 웹 파일4종은 `web`, 개발자 연결 규약은 `integration/README-KO.md`이다.

공식914×1860×709mm(후면 손잡이 포함),제외 깊이698mm,상부 냉장문 최대110°.
상부2개 회전문과 중칸/하칸 슬라이딩 서랍이다. 매직스페이스·노크온은 없다.
복합 경첩의 수치 이동 경로와 모든 레일 이동량은 **시각화 추정**으로 구분했다.
자료별 수치·기준선·적용 조건은 `metadata/evidence-ledger.json`을 확인한다.

공식 자료와의 수동 비교 검수 점수는 닫힘93.125/100,열림93.125/100이다.
제작 전 고정한32항목을 유지했으며,색상/미세 성형/하칸 용기 세부의 차이를 부분 충족으로 기록했다.
이는 실물 동일성이나 계측 정확도 백분율이 아니다. `qa/final-review.json`에 항목별 근거가 있다.

Fusion/Blender 저장 원본225개 공통 솔리드와4개 Blender 글자,229개 GLB 메시를 확인했다.
11개 클립과 실제 r160 화면27단계,상면0/45/90/110°,각 서랍·선반·제품 회전·수납을 검수했다.
`qa/TOOL-USAGE-AUDIT-KO.md`, `qa/source-web-parity.json`, `qa/viewer-review.json`이 증거다.

설치 게이트는 옆장이 뒤/같은 선/앞인 경우 모두 문·서랍 간섭을 **확인 필요**로 반환한다.
일반 설명서와 Fit & Max 단독 가이드의 기준선을 중복 가산하지 않는다.
모형의 겹침 유무나966개 샘플은 연속 실물 스윕·현장 설치 승인 근거가 아니다.
운영 HouseTwin 연결·배포는 하지 않았다.

추가 실물 검증에는 해당 모델 복합 경첩 개폐 평면도 또는 실물 상면 영상,
본체 측면 기준 문·손잡이 최대 돌출량,중칸·하칸 레일 실측 이동량과 기준선이 필요하다.

로컬 확인: `python tools/modeling/serve_viewer.py --port 8769` 후
`http://127.0.0.1:8769/tools/modeling/viewer/d646.html`.

## 최신 추가 공간 검수 — inspection-v1

최신 원본은 source/v3, 최신 가동 파일과 설치/공간 검사 계약은 metadata/delivery-manifest.json 및 integration/INSPECTION-KO.md를 읽는다. 이전 버전은 보존했다. 이번 추가 검수와 실물 설치/운영 연결을 구분한다.
