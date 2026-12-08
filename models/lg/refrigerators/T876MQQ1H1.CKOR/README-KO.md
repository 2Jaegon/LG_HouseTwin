<!-- current-motion-v4 -->
# 현재 문·서랍 동작 전달본 v4

web/T876MQQ1H1-inspection-v4.glb + integration/motion-v4-controller.mjs + metadata/parts-motion.json을 함께 사용한다. 편집 원본은 source/v4/T876MQQ1H1-v4.blend이며 닫힌 CAD 고정 형상은 source/v3 F3D/STEP를 보존했다. 외형 규격·재질·서랍 치수·인출량은 유지하고 문 위치/회전 클립을 보완했다. 공식 사진·연결 영상에 따른 시각화 재구성이며 실제 축·복합 경첩 법칙·미확인 최대각·레일 인출량과 설치 적합은 확인 필요다. 임시 표시각은 제조사 최대각이 아니다. 상세 근거와 검수: docs/modeling/motion-self-collision-20261208/geometry-v4/DEVELOPER-HANDOFF.md. 전체 최신 요약은 geometry-v4를 따른다.

<!-- previous-motion-delivery -->
# T876MQQ1H1.CKOR 전달본

2026-12-02. 별도 원본이 없어 T876MEE1H1.CKOR의 보존 원본에서 파생했다. 정확 모델별 공식 치수·구성·사진의 일치와 에센스화이트 색상 차이를 metadata/lineage.json에 기록했다. 제조사 CAD 동일성은 주장하지 않는다.
입력 원본·이전 커밋을 보존했다. 수정 가능한 F3D·STEP·BLEND는 source/v2/,
실제 GLB와 애니메이션은 web/에 있다. 입력 baseline은 저장소에 보존하고 ZIP에는 중복하지 않는다.

공식 외형: 914×1787×918mm(폭×높이×깊이).
공식 상부 최대각: 135°(냉장칸에만 적용).
외장: 오브제컬렉션 에센스화이트 / 메탈.
매직스페이스 구성 1개, 접이 선반 1단.
공식 제품: https://www.lge.co.kr/product/refrigerators/t876mqq1h1

사진·공용 설명서의 해당 구성만 사용했다. 문 안쪽·선반·속이 빈 라이너·바스켓·서랍·얼음틀을 포함한다.
부품 ID와 단위·계층·각도·이동량·근거는 metadata/parts-motion.json과 evidence-ledger.json을 읽는다.
상부 공식 최대각을 냉동문·외측 도어에 복사하지 않았다. 모든 축·중간 이동 경로, 내부 치수,
문 두께가 공식으로 확인되지 않은 구성, 서랍 거리와 수납 조건은 시각화용 추정이다.

Fusion에서 기존 38바디·182이력을 보존해
닫힌 솔리드를 수정·보완했다. Blender에서 재질·가동 계층·15개 액션을 만들고
실제 GLB 6종을 내보냈다. Fusion 제조 기구를 해석하거나 실제 복합 링크를 검증한 CAD는 아니다.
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

필요 자료: **T876MQQ1H1.CKOR 문 개폐 평면도 또는 실물 상면 영상, 본체 측면 기준 문·손잡이 최대 돌출량,
공식 미확인 문별 최대각, 내부 서랍 실제 이동량과 탈착 여유**.

## 최신 추가 공간 검수 — inspection-v1

최신 원본은 source/v3, 최신 가동 파일과 설치/공간 검사 계약은 metadata/delivery-manifest.json 및 integration/INSPECTION-KO.md를 읽는다. 이전 버전은 보존했다. 이번 추가 검수와 실물 설치/운영 연결을 구분한다.
